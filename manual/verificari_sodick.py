"""Verificari fara ecran: postprocesorul Sodick ALC600G (taiere cu fir).
Programele model sunt INVENTATE aici (conditii fictive) - programele firmei nu intra in depozit. Daca exista copia
locala a programelor masinii (Desktop\\Sodick_programe\\H_DISK), se reface si un program real din geometria lui.
Rulare: python manual/verificari_sodick.py  (fereastra programului e transparenta, nu ocupa ecranul)."""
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


TITLE = dm.SODICK_TITLE + ";"
# poanson cu punte: 1ST REMAIN + 2ND RECIPROCATE (2 treceri) + CUT OFF (conditii fictive)
MODEL_PUNCH = TITLE + """
C0000   =   0001 001 0001 000 001 +001.0 1.0 0001 0 000 0000 025 100 001 001 000000 000000 100000;
C0001   =   0002 002 0002 000 002 +002.0 2.0 0002 0 000 0000 025 100 002 002 000000 000000 200000;
C0002   =   0003 003 0003 000 003 +003.0 3.0 0003 0 000 0000 025 100 003 003 000000 000000 300000;
C0003   =   0004 004 0004 000 004 +004.0 4.0 0004 0 000 0000 025 100 004 004 000000 000000 400000;
H0000   = +000000.010000;
H0001   = +000000.200000;
H0002   = +000000.150000;
H0003   = +000000.130000;
G90;
G54 G00 X0. Y0.;
G92 X0. Y0.;
G29;
TP 30.;
TN 0.;
T94;
T84;
( FIG-1 1ST REMAIN );
CUTVEL(1.0,1.0,2.0,3.0);
CSP 02500002011;
TT 20.00;
TB 0.00;
T91;
C0000;
G41 H0000;
G01 X1. Y0.;
C0001;
X2. Y0.;
CRT( IQ: FIG-1 PUNCH TP LEFT MAX BEG );
H0001;
X3. Y0.;
CRT( IQ: FIG-1 PUNCH TP LEFT MAX END );
G40 H0000;
X0. Y0.;
T85;
( FIG-1 2ND RECIPROCATE );
CUTVEL(1.0,1.0,2.0,3.0);
G149G249G348G448G548G648G748;
C0002;
G42 H0000;
G01 X2. Y0.;
H0002;
X3. Y0.;
G40 H0000;
X0. Y0.;
C0003;
G41 H0000;
G01 X2. Y0.;
H0003;
X3. Y0.;
G40 H0000;
X0. Y0.;
T84;
( FIG-1 CUT OFF );
CUTVEL(1.0,1.0,2.0,3.0);
CSP 02500002011;
TT 20.00;
TB 0.00;
M00;
C0000;
G41 H0000;
G01 X2. Y0.;
C0001;
H0001;
X3. Y0.;
M00;
G40 H0000;
X0. Y0.;
T85;
M02;
"""
# matrita conica intr-o trecere, M00 inainte de ultimul mm (conditii fictive)
MODEL_DIE = TITLE + """
C0000   =   0005 005 0005 000 005 +005.0 5.0 0005 0 000 0000 025 100 005 005 000000 000000 100000;
C0001   =   0006 006 0006 000 006 +006.0 6.0 0006 0 000 0000 025 100 006 006 000000 000000 200000;
H0000   = +000000.010000;
H0001   = +000000.160000;
G90;
G54 G00 X0. Y0.;
G92 X0. Y0.;
G29;
TP 7.;
TN 21.;
T94;
T84;
( FIG-1 1ST ALL );
CUTVEL(5.0,5.0);
CSP 02500001532;
TT 15.00;
TB 0.00;
T91;
C0000;
G51 A0.;
G42 H0000;
G01 X1. Y0.;
C0001;
X2. Y0.;
CRT( IQ: FIG-1 DIE ALL RIGHT BOTH BEG );
H0001;
A0.6;
X3. Y0.;
M00;
X4. Y0.;
M00;
CRT( IQ: FIG-1 DIE ALL RIGHT BOTH END );
G50 A0.;
G40 H0000;
G01 X0. Y0.;
T85;
M02;
"""


def parse_moves(lines, x=None, y=None):
    """Traseul programat (fara offset) dupa fiecare H de taiere: lista de (bloc, x, y, cod, i, j)."""
    mode = "G01"
    out = []
    for l in lines:
        l = l.rstrip(";")
        m = re.findall(r"([GXYIJ])(-?[\d.]+)", l)
        if not m or l.startswith("("):
            continue
        d = {}
        for k, v in m:
            if k == "G":
                if v in ("00", "01", "02", "03"):
                    mode = "G" + v
            else:
                d[k] = float(v)
        if "X" in d or "Y" in d:
            x, y = d.get("X", x), d.get("Y", y)
            out.append((l, x, y, mode, d.get("I"), d.get("J")))
    return out


def on_rect(p, w, h, tol=1e-3):
    x, y = p
    return (abs(x) <= tol or abs(x - w) <= tol or abs(y) <= tol or abs(y - h) <= tol) and \
        -tol <= x <= w + tol and -tol <= y <= h + tol


# ---- 1. citirea programelor model
tp = dm.sodick_parse(MODEL_PUNCH, "MODEL_P")
td = dm.sodick_parse(MODEL_DIE, "MODEL_M")
chk("Model poanson: o tehnologie, poanson cu punte", len(tp) == 1 and tp[0]["kind"] == "punch"
    and tp[0]["mode"] == "remain", [(t["kind"], t["mode"]) for t in tp])
t = tp[0]
chk("Model poanson: treceri 1 + 2 + taierea puntii", [len(b["subs"]) for b in t["blocks"]] == [1, 2]
    and t["cutoff"] is not None, [len(b["subs"]) for b in t["blocks"]])
chk("Model poanson: conditii / offseturi copiate", sorted(t["cond"]) == [0, 1, 2, 3] and sorted(t["hv"]) == [0, 1, 2, 3]
    and t["hv"][1] == "+000000.200000;".rstrip(";"), t["hv"])
chk("Model poanson: sub-treceri (C apropiere, C taiere, G, H)",
    [(s["cA"], s["cC"], s["g"], s["h"]) for b in t["blocks"] for s in b["subs"]] ==
    [(0, 1, "G41", 1), (2, 2, "G42", 2), (3, 3, "G41", 3)], t["blocks"])
chk("Model poanson: fir 0,25, TT 20, TP 30", t["wire"] == 0.25 and t["tt"] == 20 and t["tp"] == 30, (t["wire"], t["tt"]))
d = td[0]
chk("Model matrita: conic 0,6 cu G51, TP 7 / TN 21, M00", d["kind"] == "die" and d["taper"] == 0.6
    and d["blocks"][0]["subs"][0]["tcode"] == "G51" and (d["tp"], d["tn"]) == (7, 21)
    and d["blocks"][0]["subs"][0]["m00"] == "M00", (d["taper"], d["tp"], d["tn"]))

# ---- 2. poanson dreptunghi 40 x 20 cu punte 3 mm, pornire din stanga
rect = [{"k": "L", "s": (0, 0), "e": (40, 0)}, {"k": "L", "s": (40, 0), "e": (40, 20)},
        {"k": "L", "s": (40, 20), "e": (0, 20)}, {"k": "L", "s": (0, 20), "e": (0, 0)}]
op = dict(kind="wire", tech=t, kind_w="punch", segs=rect, S=(-5.0, 10.0), P=(0.0, 10.0), tab=3.0, tt=20.0,
          tp=30.0, tn=0.0, A=0.0, o=(0.0, 0.0))
L = [l.rstrip(";") for l in dm.sodick_program([op], {"name": "TEST"})]
txt = "\n".join(L)
chk("Poanson: antet cu C0000..C0003 si H0000..H0003", all(f"C000{i}   =" in txt and f"H000{i}   =" in txt
                                                         for i in range(4)))
chk("Poanson: G92 in gaura de pornire, M02 la sfarsit", "G92 X-5. Y10." in L and L[-1] == "M02", L[-1])
names = [l for l in L if re.match(r"^\( FIG-1 ", l)]
chk("Poanson: ordinea 1ST REMAIN / 2ND RECIPROCATE / CUT OFF",
    names == ["( FIG-1 1ST REMAIN )", "( FIG-1 2ND RECIPROCATE )", "( FIG-1 CUT OFF )"], names)
g4 = [l for l in L if re.match(r"^G4[12] ", l)]
chk("Poanson: partile alterneaza (G41 / G42 la intoarcere / G41) + puntea G41",
    g4 == ["G41 H0000", "G42 H0000", "G41 H0000", "G41 H0000"], g4)
chk("Poanson: CRT MAX / MIN / CP", "CRT( IQ: FIG-1 PUNCH TP LEFT MAX BEG )" in L
    and "CRT( IQ: FIG-1 PUNCH TP LEFT MIN END )" in L and "CRT( IQ: FIG-1 PUNCH CP LEFT BOTH BEG )" in L)
# conturul: sensul primei treceri = CW (firul la stanga = in exterior) si lungimea taiata = perimetru - punte
mv = parse_moves(L)
i1 = L.index("H0001")
first = []
for l in L[i1 + 1:]:
    if l.startswith("CRT(") or l.startswith("G40"):
        break
    first.append(l)
start = (0.0, 10.0)
pts = [(m[1], m[2]) for m in parse_moves(first, *start)]
seq = [start] + pts
cut = sum(math.dist(a, b) for a, b in zip(seq, seq[1:]))
chk("Poanson: prima trecere pe contur, lungimea = 120 - 3", all(on_rect(p, 40, 20) for p in pts)
    and abs(cut - 117) < 1e-6, (cut, pts))
chk("Poanson: sensul CW (sus pe latura din stanga)", pts[0] == (0.0, 20.0), pts[:2])
ib = L.index("( FIG-1 CUT OFF )")
tail = L[ib:]
chk("Poanson: puntea - M00 inainte si dupa", tail.count("M00") == 2 and tail.index("M00") < tail.index("G41 H0000"),
    tail)
pb = parse_moves(tail)
chk("Poanson: puntea se termina in punctul de intrare, iesirea in gaura", any(abs(m[1]) < 1e-9 and abs(m[2] - 10) < 1e-9
                                                                            for m in pb) and pb[-1][1:3] == (-5.0, 10.0),
    pb)
# a doua trecere porneste de la capatul puntii si merge invers
i2 = L.index("H0002")
p2 = parse_moves(L[i2 + 1:i2 + 2], 0.0, 7.0)[0]
chk("Poanson: trecerea 2 merge invers (din capatul puntii)", L[i2 - 1] == "G01 X0. Y7." and p2[1:3] == (0.0, 0.0),
    L[i2 - 2:i2 + 2])

# ---- 3. matrita cerc R10 conica, pornire din centru
circ = dm.circle_segs((50.0, 50.0), 10.0)
op2 = dict(kind="wire", tech=d, kind_w="die", segs=circ, S=(50.0, 50.0), P=(60.0, 50.0), tab=0.0, tt=15.0,
           tp=7.0, tn=21.0, A=0.6, tup=True, o=(50.0, 50.0))
L2 = [l.rstrip(";") for l in dm.sodick_program([op2], {"name": "M"})]
chk("Matrita: originea mutata (G92 X0. Y0.)", "G92 X0. Y0." in L2)
chk("Matrita: conicitate G51 A0. / A0.6 / G50 A0.", "G51 A0." in L2 and "A0.6" in L2 and "G50 A0." in L2
    and L2.index("G51 A0.") < L2.index("G42 H0000") < L2.index("A0.6") < L2.index("G50 A0.") < L2.index("G40 H0000"),
    L2)
arcs = [l for l in L2 if l.startswith("G02") or (l.startswith("X") and " I" in l)]
chk("Matrita: cerc CW cu I J relative, M00 inainte de ultimul mm", L2.count("M00") == 2 and arcs
    and all(" I" in a and " J" in a for a in arcs), arcs)
op2b = dict(op2, tup=False)
L2b = [l.rstrip(";") for l in dm.sodick_program([op2b], {"name": "M"})]
chk("Matrita: mai mare JOS -> G52", "G52 A0." in L2b)
# poanson + matrita in acelasi program: conditiile nu se suprapun, firul se taie intre figuri
L3 = [l.rstrip(";") for l in dm.sodick_program([op, op2], {"name": "PM"})]
cs = [l.split()[0] for l in L3 if re.match(r"^C\d{4}\s+=", l)]
chk("Doua figuri: numere C unice (a doua mutata cu +10)", len(cs) == len(set(cs)) and "C0010" in cs, cs)
chk("Doua figuri: T90 + G00 + G92 la figura 2", "T90" in L3 and "G00 X0. Y0." in L3, L3[:5])

# ---- 4. fereastra Taiere cu fir pe un desen
app = dm.App()
app.confirm_discard = lambda *a, **k: True
app.attributes("-alpha", 0.0)
_wd_init = dm.WireDialog.__init__


def _wd_hidden(self, app_):
    _wd_init(self, app_)
    self.attributes("-alpha", 0.0)


dm.WireDialog.__init__ = _wd_hidden
app.update()
app.modified = False
app.new_drawing()
msp = app.doc.modelspace()
msp.add_lwpolyline([(0, 0), (40, 0), (40, 20), (0, 20)], close=True)
msp.add_circle((70, 10), 6)
app.render()
app.ax.set_xlim(-20, 100)
app.ax.set_ylim(-30, 50)
app.canvas.draw()
app.update()
dm.sodick_lib_load = lambda: tp + td                    # biblioteca de test (fara fisierul local)
app.open_wire()
app.update()
w = app.wire_dialog
chk("Fereastra: deschisa, masina Sodick in panou", w is not None and app.post_tab.machine_key() == "sodick")
w.kind.set("punch")
w.picked_at(20, 0)
w.set_S((-5.0, 10.0))
w.set_P((0.0, 12.0))
w.tech.set(dm.sodick_tech_text(tp[0]))
w.on_tech()
w.v["tab"].set("2")
ops = w.apply()
op = ops and ops[0]
chk("Fereastra: operatia adaugata", op and len(app.post_ops) == 1 and op["tab"] == 2, app.post_ops)
lines = app.post_tab.lines
chk("Panou: programul Sodick generat (cu ';')", lines and lines[-1] == "M02;" and "( FIG-1 CUT OFF );" in lines,
    lines[-3:])
w.kind.set("die")
w.picked_at(76, 10)
w.set_S((70.0, 10.0))
w.set_P(None)
w.tech.set(dm.sodick_tech_text(td[0]))
w.on_tech()
chk("Fereastra: conicitatea din model (G51, G42, matrita) = mai mare sus", w.tup.get() is True)
ops = w.apply()
op = ops and ops[0]
chk("Fereastra: matrita pe cerc, pornire din centru", op and len(app.post_ops) == 2
    and op["P"][0] > 75.9, op and op["P"])
# punctul de start scris de mana, fata de originea G54
w.origin.set(dm.HOLE_ORIGINS[3])
w.set_picked(10.0, 5.0)
w.sx.set("60")
w.sy.set("5")
w.typed_S()
chk("Start scris de mana (fata de G54 = 10;5) -> desen 70;10", w.S == (70.0, 10.0), w.S)
w.px.set("66")
w.py.set("4")
w.typed_P()
chk("Intrare scrisa -> proiectata pe cerc", abs(math.dist(w.entry_point(), (70, 10)) - 6) < 1e-9 and
    w.entry_point()[0] > 75.9, w.entry_point())
# macroul placii active: partea dreapta spre masa / degajarea spre masa
w.tech.set(dm.sodick_tech_text(tp[0]))                  # tehnologia partii drepte (oricare, testul)
w.on_tech()
w.v["tt"].set("20")
w.pv["h"].set("4")
w.pv["alfa"].set("0.75")
w.rtech.set(dm.sodick_tech_text(td[0]))
n0 = len(app.post_ops)
w.plate.set("jos")
ops = w.apply()
chk("Placa activa (dreapta jos): 2 operatii, degajarea A0,75 TP 4 TN 20 mai mare sus",
    ops and len(ops) == 2 and ops[0]["A"] == 0.75 and (ops[0]["tp"], ops[0]["tn"], ops[0]["tup"]) == (4, 20, True)
    and ops[1]["A"] == 0 and ops[1]["tab"] == 0 and ops[0]["S"] == ops[1]["S"], ops and [(o["tp"], o["tn"]) for o in ops])
Lj = [l.rstrip(";") for l in dm.sodick_program(ops, {"name": "P"})]
chk("Placa activa (dreapta jos): G51 (matrita G42, mai mare sus), aceeasi gaura fara T90",
    "G51 A0." in Lj and "A0.75" in Lj and "T90" not in Lj and Lj.index("( FIG-1 1ST ALL )") < Lj.index("( FIG-2 1ST REMAIN )"),
    [l for l in Lj if l.startswith("( FIG") or l[:3] in ("G51", "G52", "TP ", "TN ")])
w.plate.set("sus")
ops = w.apply()
chk("Placa activa (degajare jos): TP 16 TN 0 mai mare jos", ops and (ops[0]["tp"], ops[0]["tn"], ops[0]["tup"]) ==
    (16, 0, False), ops and [(o["tp"], o["tn"], o.get("tup")) for o in ops])
Ls = [l.rstrip(";") for l in dm.sodick_program(ops, {"name": "P"})]
chk("Placa activa (degajare jos): G52", "G52 A0." in Ls and "G51 A0." not in Ls)
w.pv["h"].set("25")
chk("Placa activa: h >= grosime refuzat", w.apply() is None)
w.plate.set("none")
w.kind.set("die")
w.origin.set(dm.HOLE_ORIGINS[0])
w.on_origin(ask=False)
w.tech.set(dm.sodick_tech_text(td[0]))
w.on_tech()
w.set_S((70.0, 10.0))
w.set_P(None)
del app.post_ops[2:]
app.post_tab.refresh()
w.set_S((100.0, 10.0))
chk("Fereastra: matrita cu pornirea in afara = refuzata", w.apply() is None and len(app.post_ops) == 2, len(app.post_ops))
saved = os.path.join(dm.OUT, "verificare_sodick.NC")
dm.filedialog.asksaveasfilename = lambda **k: saved
app.post_tab.save()
with open(saved, "rb") as f:
    raw = f.read()
chk("Salvare: .NC cu CRLF si ';'", raw.count(b"\r\n") == len(app.post_tab.lines) and raw.endswith(b"M02;\r\n"))
app.post_tab.set_machine("fidia")
chk("Fidia aleasa: operatiile de fir nu intra in program", not app.post_tab.lines)
w.close()

# ---- 5. program real (doar daca exista copia locala a programelor masinii)
real = os.path.join(dm.SODICK_MODELS, "GAURA_POANSON.NC")
if os.path.isfile(real):
    with open(real, encoding="latin-1") as f:
        orig = [l.strip().rstrip(";").strip() for l in f.read().split("\n") if l.strip()]
    tr = dm.sodick_parse("\n".join(orig), "GAURA_POANSON")[0]
    gen = [l.rstrip(";") for l in dm.sodick_program([dict(
        kind="wire", tech=tr, kind_w="die", segs=dm.circle_segs((-7.0, 0.0), 2.505), S=(5.0, 0.0), P=(-4.495, 0.0),
        tab=0.0, tt=tr["tt"], tp=tr["tp"], tn=tr["tn"], A=0.0, o=(0.0, 0.0))], {"name": "X"})]
    gen = [l for l in gen if not (l.startswith("( ") and ("DXF MANAGER" in l or ":" in l[:12]))]
    diff = [(a, b) for a, b in zip(orig, gen) if a != b]
    chk("Program real GAURA_POANSON refacut (difera doar punctul de apropiere)", len(orig) == len(gen)
        and len(diff) == 1 and diff[0][0].startswith("G01 X2.5"), diff)

app.destroy()
bad = [r for r in res if not r[0]]
for ok, name, info in res:
    print(("OK   " if ok else "GRESIT ") + name + ("" if ok else f"  -> {info}"))
print(f"\n{len(res) - len(bad)}/{len(res)} corecte")
sys.exit(1 if bad else 0)
