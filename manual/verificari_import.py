"""Verificari: importul mai multor fisiere DXF / PLD pe desenul curent (asezare, blocuri cu acelasi nume, cote, unitati,
R12, constrangeri, Ctrl+Z, salvare si recitire, cuplare cu Coincidenta).
Rulare invizibila: python manual/verificari_import.py"""
import sys, os, tempfile, uuid
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ezdxf
import dxf_manager as dm
from ezdxf import bbox
MSG = []
for n in ("askyesno", "askyesnocancel", "askokcancel", "showinfo", "showwarning", "showerror"):
    setattr(dm.messagebox, n, lambda *a, **k: MSG.append(a) or True)
a = dm.App(); a.confirm_discard = lambda *x, **k: True; a.attributes("-alpha", 0.0); a.update()
ok = [0, 0]
T = tempfile.mkdtemp()
PLD = os.path.join(dm.BASE, dm.PLD_EXAMPLE)


def chk(name, cond, info=""):
    ok[0 if cond else 1] += 1; print(("OK  " if cond else "FAIL"), name, info)


def ext(ents):
    b = bbox.extents(ents); return tuple(round(v, 4) for v in (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y))


def types():
    return sorted(e.dxftype() for e in a.doc.modelspace())


def make(name, fn, ver="R2010", units=4):
    d = ezdxf.new(ver, setup=True); d.units = units; fn(d, d.modelspace()); p = os.path.join(T, name); d.saveas(p); return p


def rect(msp, x, y, w, h):
    msp.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], close=True)


def f_a(d, m):
    rect(m, 5, 5, 40, 30); b = d.blocks.new("PIESA"); b.add_circle((0, 0), 3); m.add_blockref("PIESA", (25, 20))
    x = m.add_linear_dim(base=(5, 45), p1=(5, 35), p2=(45, 35), dimstyle="EZDXF", override=dm.dim_override()); x.render()


def f_b(d, m):
    rect(m, -10, -20, 60, 20); b = d.blocks.new("PIESA"); b.add_circle((0, 0), 7); m.add_blockref("PIESA", (20, -10))
    d.layers.add("GRAVURA", color=3, linetype="DASHED"); m.add_line((0, -5), (30, -5), dxfattribs={"layer": "GRAVURA"})
    m.add_line((-99, 0), (99, 0), dxfattribs={"layer": "AXE"})


A, B = make("a.dxf", f_a), make("b.dxf", f_b)


def new():
    a.modified = False; a.new_drawing(); a.modified = False


def doc(p):
    return os.path.basename(p), dm.read_dxf(p)


# 1) unul langa altul, DXF + DXF + PLD
new(); rect(a.doc.modelspace(), 0, 0, 100, 60); a.collect_geometry(); a.render()
n0 = len(a.doc.modelspace())
r = a.import_docs([doc(A), doc(B), doc(PLD)], "langa", 20)
a.update()
L = [e for e in a.doc.modelspace() if e.dxftype() == "LWPOLYLINE"]
E = [ext([e]) for e in L]
chk("3 fisiere importate", [x[0] for x in r["ok"]] == ["a.dxf", "b.dxf", dm.PLD_EXAMPLE] and not r["err"], r)
chk("placa curenta neschimbata", E[0] == (0, 0, 100, 60), E[0])
chk("marimile pieselor pastrate", [(round(e[2] - e[0], 4), round(e[3] - e[1], 4)) for e in E[1:]] == [(40, 30), (60, 20)], E)
chk("piesele nu se suprapun", E[1][0] >= 120 - 1e-6 and E[2][0] >= E[1][2] + 20 - 1e-6, E)
lin = [e for e in a.doc.modelspace() if e.dxftype() in ("LINE", "ARC") and e.dxf.layer == "0"]
chk("PLD dupa b.dxf, la dreapta", ext(lin)[0] >= E[2][2] + 20 - 1e-6, ext(lin))
rad = sorted(round(v.dxf.radius, 6) for i in a.doc.modelspace() if i.dxftype() == "INSERT" for v in i.virtual_entities())
chk("blocuri cu acelasi nume, continut diferit: R3 si R7", rad == [3, 7], rad)
chk("strat GRAVURA adus cu culoarea lui; axele nu", a.doc.layers.get("GRAVURA").color == 3
    and not a.axes_ents() and any("axele" in n for n in r["note"]), r["note"])
D = [e for e in a.doc.modelspace() if e.dxftype() == "DIMENSION"]
db = [v for v in D[0].virtual_entities()] if D else []
chk("cota vine cu piesa (valoare 40, desen la locul ei)", len(D) == 1 and abs(D[0].get_measurement() - 40) < 1e-6
    and abs(D[0].dxf.defpoint2.x - E[1][0]) < 1e-6 and db and ext(db)[0] >= 115, (D and D[0].dxf.defpoint2, db and ext(db)))
p = os.path.join(T, "tot.dxf"); n1 = len(a.doc.modelspace()); a.doc.saveas(p)
q = ezdxf.readfile(p); aud = q.audit()
chk("salvat si recitit: acelasi continut, fara erori", len(q.modelspace()) == n1 and not aud.errors, (len(q.modelspace()), n1, aud.errors[:3]))
a.undo_dim(); a.update()
chk("un singur Ctrl+Z scoate tot importul", len(a.doc.modelspace()) == n0, types())

# 2) la coordonatele din fisier
new(); rect(a.doc.modelspace(), 0, 0, 100, 60)
a.import_docs([doc(A), doc(PLD)], "origine")
E = [ext([e]) for e in a.doc.modelspace() if e.dxftype() == "LWPOLYLINE"]
lin = [e for e in a.doc.modelspace() if e.dxftype() in ("LINE", "ARC") and e.dxf.layer == "0"]
src = [e for e in dm.pld_doc(PLD)[0].modelspace() if e.dxftype() in ("LINE", "ARC") and e.dxf.layer == "0"]
chk("la coordonatele din fisier: neschimbate (DXF si PLD)", E[1] == (5, 5, 45, 35) and ext(lin) == ext(src), (E, ext(lin)))

# 3) niciun desen deschis
a.doc = None; r = a.import_docs([doc(A)], "langa", 20); a.update()
chk("fara desen deschis: se face unul nou", len(r["ok"]) == 1 and ext([e for e in a.doc.modelspace()
    if e.dxftype() == "LWPOLYLINE"]) == (5, 5, 45, 35) and a.doc_path is None and a.modified, r)

# 4) unitati
C = make("inch.dxf", lambda d, m: (rect(m, 0, 0, 2, 1), m.add_linear_dim(base=(0, 2), p1=(0, 1), p2=(2, 1), dimstyle="EZDXF",
         override=dm.dim_override(0.1)).render()), units=1)
new(); r = a.import_docs([doc(C)], "langa", 20)
E = ext([e for e in a.doc.modelspace() if e.dxftype() == "LWPOLYLINE"])
D = [e for e in a.doc.modelspace() if e.dxftype() == "DIMENSION"][0]
tx = [v.dxf.text if v.dxftype() == "TEXT" else v.text for v in D.virtual_entities() if v.dxftype() in ("TEXT", "MTEXT")]
chk("fisier in inch -> mm (2 x 1 = 50,8 x 25,4), si textul cotei", E == (0, 0, 50.8, 25.4) and any("50,8" in t for t in tx), (E, tx))
new(); a.import_docs([doc(C)], "langa", 20, conv=False)
chk("fara conversie: 2 x 1", ext([e for e in a.doc.modelspace() if e.dxftype() == "LWPOLYLINE"]) == (0, 0, 2, 1))

# 5) desen curent R12: nimic pierdut la salvare
S = make("nou.dxf", lambda d, m: (m.add_lwpolyline([(0, 0), (30, 0, 0, 0, 0.5), (30, 20)], close=True),
                                 m.add_spline([(0, 30), (10, 40), (20, 30)])), ver="R2018")
R = make("r12.dxf", lambda d, m: m.add_line((0, 0), (50, 0)), ver="R12")
a.load_file(R); r = a.import_docs([doc(S), doc(PLD)], "langa", 20); a.update()
n1 = len(a.doc.modelspace()); p = os.path.join(T, "r12_tot.dxf"); a.doc.saveas(p); q = ezdxf.readfile(p)
P = [e for e in q.modelspace() if e.dxftype() == "POLYLINE" and e.is_2d_polyline]
chk("in R12: polilinia noua devine POLYLINE cu arcul pastrat, tot ramane la salvare", q.dxfversion == "AC1009"
    and len(q.modelspace()) == n1 and len(P) == 1 and any(abs(v.dxf.get("bulge", 0) - 0.5) < 1e-9 for v in P[0].vertices)
    and "LWPOLYLINE" not in types() and "SPLINE" not in types(), (types(), r["note"]))

# 6) acelasi fisier de doua ori: constrangerile raman pe copia lor
def f_c(d, m):
    l1, l2 = m.add_line((0, 0), (40, 0)), m.add_line((0, 10), (40, 10)); u = dm.cstr_uid(l2)
    dm.cstr_uid(l1); dm.cstr_write(l1, [dict(t="par", b=u, sa=0, sb=0, ax=None, sx=0, sg=1)])


K = make("cstr.dxf", f_c); new(); a.import_docs([doc(K), doc(K)], "langa", 20); a.update()
C2 = dm.cstr_all(a.doc)
uids = [dm.cstr_uid(e, False) for e in a.doc.modelspace()]
chk("acelasi fisier de 2 ori: 4 identificatori diferiti, 2 constrangeri, fiecare pe copia ei", len(set(uids)) == 4 and len(C2) == 2
    and all(abs(c["a"][0].dxf.start.x - c["b"][0].dxf.start.x) < 1e-6 for c in C2), uids)

# 7) puncte fixe: importul nu se anuleaza, piesa se poate muta
def f_fix(d, m):
    rect(m, 0, 0, 10, 10); e = m.add_point((0, 0), dxfattribs={"layer": dm.FIX_LAYER}); d.appids.new(dm.FIX_APPID)
    e.set_xdata(dm.FIX_APPID, [(1000, "FIX")])


F = make("fix.dxf", f_fix); new(); r = a.import_docs([doc(F)], "langa", 20); a.update(); a.update_idletasks()
chk("fisier cu puncte fixe: piesa ramane, punctele fixe nu vin", types() == ["LWPOLYLINE"], (types(), r["note"]))

# 8) fereastra: lista, fisier stricat, scoate, importa
BAD = os.path.join(T, "stricat.dxf"); open(BAD, "w").write("nu e dxf")
G = os.path.join(T, "gol.pld"); open(G, "wb").write(b"")
new(); MSG.clear()
dm.filedialog.askopenfilenames = lambda **k: (A, BAD, G, PLD)
a.import_files(); w = a.import_dialog; w.attributes("-alpha", 0.0); a.update()
chk("fereastra: 2 fisiere bune in lista, cele stricate in mesaj", len(w.items) == 2 and "stricat.dxf" in w.msg.cget("text")
    and "gol.pld" in w.msg.cget("text"), w.msg.cget("text"))
w.gap.set("abc"); w.apply(); chk("distanta gresita: mesaj, fereastra ramane", w.winfo_exists() and "invalida" in w.msg.cget("text"))
w.gap.set("30"); w.tree.selection_set("0"); w.remove(); w.apply(); a.update()
chk("dupa Scoate: se importa doar PLD-ul", "LWPOLYLINE" not in types() and "ARC" in types() and not w.winfo_exists(), types())

# 9) cuplare: coltul piesei importate pe coltul placii
new(); rect(a.doc.modelspace(), 0, 0, 100, 60); a.collect_geometry(); a.render()
a.import_docs([doc(B)], "langa", 20); a.update()
pc = [e for e in a.doc.modelspace() if e.dxftype() == "LWPOLYLINE"][1]; x0 = ext([pc])[0]
a.coin_move((100.0, 0.0), [e for e in a.doc.modelspace() if e.dxftype() == "LWPOLYLINE"][0], (x0, 0.0), pc); a.update()
E = [ext([e]) for e in a.doc.modelspace() if e.dxftype() == "LWPOLYLINE"]
I = [e for e in a.doc.modelspace() if e.dxftype() == "INSERT"][0]
chk("Coincidenta: piesa importata lipita de placa, cu blocul ei", (0, 0, 100, 60) in E and (100, 0, 160, 20) in E, (E, I.dxf.insert))

z = a.tool_bar.winfo_children()[0]
print("latimea randului 1:", z.winfo_reqwidth())
chk("randul 1 al barei incape in 1495 px", z.winfo_reqwidth() <= 1495, z.winfo_reqwidth())
print("TOTAL", ok, "corecte" if not ok[1] else "GRESITE")
a.destroy()
sys.exit(1 if ok[1] else 0)
