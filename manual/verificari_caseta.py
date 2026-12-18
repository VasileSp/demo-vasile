"""Verificari fara ecran pentru caseta de introducere dinamica (campurile de langa cursor).
Rulare: python manual/verificari_caseta.py  (fereastra programului e transparenta, nu ocupa ecranul)."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dxf_manager as dm
from matplotlib.backend_bases import MouseEvent

# nicio fereastra de intrebare pe ecran: raspunsurile sunt date automat (nu salva, nu intreba)
for _n in ("askyesno", "askyesnocancel", "askokcancel", "askquestion", "showinfo", "showwarning", "showerror"):
    setattr(dm.messagebox, _n, lambda *a, **k: False)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
app = dm.App()
app.confirm_discard = lambda *a, **k: True
app.attributes("-alpha", 0.0)
app.update()
app.new_drawing()
app.modified = False
res = []


def chk(name, cond, info=""):
    res.append((bool(cond), name, info))


def ents(t):
    return [e for e in app.doc.modelspace() if e.dxftype() == t]


def tool(m):
    app.mode.set(m)
    app.on_mode()
    app.update()


def move(x, y):
    px, py = app.ax.transData.transform((x, y))
    app.canvas.callbacks.process("motion_notify_event", MouseEvent("motion_notify_event", app.canvas, px, py))
    app._motion_flush()                  # ca la mouse-ul real: miscarea se trateaza cand coada e libera


def click(x, y):
    px, py = app.ax.transData.transform((x, y))
    for ev in ("motion_notify_event", "button_press_event", "button_release_event"):
        app.canvas.callbacks.process(ev, MouseEvent(ev, app.canvas, px, py, button=1))


def typ(**kv):
    """Tasteaza in campurile casetei (cheie -> text), ca utilizatorul."""
    for f_ in app.di.fields:
        if f_["k"] in kv:
            f_["var"].set(kv[f_["k"]])


def near(a, b, t=1e-6):
    return all(abs(u - v) < t for u, v in zip(tuple(a)[:2], b))


app.ax.set_xlim(-200, 200)
app.ax.set_ylim(-150, 150)
app.canvas.draw()
app.snap.set(False)

# 1. linie: X;Y in caseta, apoi lungime + unghi
tool("line")
chk("linie: caseta X/Y vizibila", app.di.visible and app.di.kind == "xy")
typ(x="10", y="20")
app.di.commit()
chk("linie: primul punct din caseta", app.picks == [(10.0, 20.0)], app.picks)
chk("linie: pasul 2 = L si unghi", app.di.kind == "la")
typ(L="50", a="90")
app.di.commit()
L = ents("LINE")[-1]
chk("linie: L=50 la 90 grade", near(L.dxf.start, (10, 20)) and near(L.dxf.end, (10, 70)), (L.dxf.start, L.dxf.end))

# 2. doar lungimea fixata, directia din mouse
typ(x="0", y="0")
app.di.commit()
move(100, 0)
chk("valorile urmaresc mouse-ul", app.di.fields[0]["var"].get() == "100", app.di.fields[0]["var"].get())
typ(L="30")
chk("lungime fixata -> previzualizarea pe 30", near(app._cursor, (30, 0)), app._cursor)
move(0, 100)
chk("unghiul nefixat urmeaza mouse-ul", near(app._cursor, (0, 30)), app._cursor)
app.di.commit()
L = ents("LINE")[-1]
chk("linie: L=30 pe directia mouse-ului", near(L.dxf.end, (0, 30)), L.dxf.end)

# 3. click cu lungimea fixata
typ(x="0", y="0")
app.di.commit()
typ(L="25")
click(80, 0)
L = ents("LINE")[-1]
chk("click cu L fixat = 25", near(L.dxf.end, (25, 0)), L.dxf.end)
chk("dupa click campurile se elibereaza", not any(f_["lock"] for f_ in app.di.fields))

# 4. comanda clasica in camp: @dx;dy
typ(x="0", y="10")
app.di.commit()
typ(L="@60;0")
app.di.commit()
L = ents("LINE")[-1]
chk("@60;0 tastat in camp", near(L.dxf.end, (60, 10)), L.dxf.end)

# 5. dreptunghi: semnul din partea mouse-ului, +/- = semn impus
tool("rect")
typ(x="0", y="0")
app.di.commit()
move(-50, -50)
typ(w="80", h="+50")
app.di.commit()
P = ents("LWPOLYLINE")[-1]
pts = [tuple(p[:2]) for p in P.get_points()]
chk("dreptunghi 80 spre stanga, 50 in sus (+)", sorted(pts) == sorted([(0, 0), (-80, 0), (-80, 50), (0, 50)]), pts)

# 6. cerc: diametrul
tool("circle")
typ(x="5", y="5")
app.di.commit()
typ(d="20")
chk("Ø20 -> R afisat 10", app.di.fields[0]["var"].get() == "10", app.di.fields[0]["var"].get())
app.di.commit()
C = ents("CIRCLE")[-1]
chk("cerc Ø20", abs(C.dxf.radius - 10) < 1e-9 and near(C.dxf.center, (5, 5)))

# 7. polilinie inchisa cu C
tool("pline")
n0 = len(ents("LWPOLYLINE"))
typ(x="0", y="0")
app.di.commit()
typ(L="40", a="0")
app.di.commit()
typ(L="30", a="90")
app.di.commit()
typ(L="C")
app.di.commit()
P = ents("LWPOLYLINE")
chk("polilinie: C in camp = inchide", len(P) == n0 + 1 and P[-1].closed and len(P[-1]) == 3, len(P))

# 8. tastare pe desen (fara click in caseta)
tool("line")
app.canvas.get_tk_widget().focus_force()
app.update()
for ch in "15":
    app.di.type_char(ch)
chk("tasta pe desen -> campul X", app.di.fields[0]["var"].get() == "15" and app.di.fields[0]["lock"])
app.di.next_field(1)
for ch in "7":
    app.di.type_char(ch)
app.di.commit()
chk("Tab -> Y, Enter -> punct", app.picks == [(15.0, 7.0)], app.picks)
app.cancel_pick()
chk("Esc elibereaza pasul", app.picks == [] and app.di.kind == "xy")

# 9. canal: latimea in caseta
tool("slot")
typ(x="0", y="0")
app.di.commit()
typ(L="40", a="0")
app.di.commit()
chk("canal: campul Latime", app.di.kind == "w")
typ(w="10")
app.di.commit()
P = ents("LWPOLYLINE")[-1]
xs = [p[0] for p in P.get_points()]
chk("canal 40 + latime 10", P.closed and abs(min(xs)) < 1e-6 and abs(max(xs) - 40) < 1e-6)

# 10. instrument cu valoare (Racordare): campul liber
tool("fillet")
chk("racordare: camp liber", app.di.kind == "gen" and app.di.visible)
app.cmd.set("5")
app.di.commit()
chk("racordare: raza 5 primita", app.fillet_r == 5)

# 11. instrument doar cu click: caseta ascunsa
tool("trim")
chk("trim: fara caseta", not app.di.visible)
tool("")
chk("fara instrument: fara caseta", not app.di.visible)

# 12. tutorialele de desenare merg in continuare (tastare clasica)
from dxf_manager import TutorialDialog, TUTORIALS
ok_t = True
for i, t in enumerate(TUTORIALS):
    if t[0] != "Desenare":
        continue
    app.new_drawing()
    app.modified = False
    td = TutorialDialog.__new__(TutorialDialog)
    td.app = app
    td._mark = None
    td._clear_mark = lambda: None
    td._show_click = lambda x, y: None
    try:
        for _s, acts in t[5]:
            for a in acts:
                TutorialDialog._do(td, a)
    except Exception as ex:
        ok_t = False
        res.append((False, f"tutorial {t[1]}", repr(ex)))
chk("tutorialele Desenare ruleaza", ok_t)

# 13. vocea tutorialelor (fara sunet: fisierul se deschide doar ca sa i se afle durata)
chk("vorbire: @60;0 -> relativ 60, 0", "relativ 60, 0" in dm.vorbire("Tastati @60;0 + Enter"))
chk("vorbire: diacritice", dm.vorbire("Alegeti Linie si tastati") == "Alegeți Linie și tastați")
dm.load_stanta()
allt = [x for t in TUTORIALS for x in dm.tutorial_texts(t)]
miss = [x for x in allt if not os.path.isfile(dm.voice_file(x))]
chk(f"voce: fisiere pentru toate cele {len(allt)} texte", not miss, f"lipsesc {len(miss)}: {miss[:2]}")
vp = dm.VoicePlayer()
if vp._mci is not None and not miss:
    vp._cmd(f'open "{dm.voice_file(allt[0])}" type mpegvideo alias dxfvoce')
    vp._cmd("set dxfvoce time format milliseconds")
    n_ = int(vp._cmd("status dxfvoce length") or 0)
    vp._cmd("close dxfvoce")
    chk(f"voce: redarea Windows citeste fisierul ({n_} ms)", n_ > 500)

# 10. Tab goleste campul; mouse-ul nu-l mai rescrie; prima tasta inlocuieste valoarea veche
def keys(w, text):
    w.focus_force()
    app.update()
    for ch in text:
        w.event_generate("<KeyPress>", keysym={",": "comma", ".": "period"}.get(ch, ch))
    app.update()


tool("line")
click(0, 0)
move(40, 30)
L_ = app.di.fields[0]
chk("L arata valoarea din mouse (50)", L_["var"].get() == "50", L_["var"].get())
app.di.focus(0)
app.update()
chk("Tab in campul L: campul e gol", L_["var"].get() == "", L_["var"].get())
move(30, 40)
chk("mouse-ul nu rescrie campul in care se scrie", L_["var"].get() == "", L_["var"].get())
keys(L_["e"], "60")
chk("tastat 60 in L: exact 60 (fara cifre vechi)", L_["var"].get() == "60" and L_["lock"], L_["var"].get())
app.di.next_field(1)
app.update()
A_ = app.di.fields[1]
chk("Tab -> campul unghi gol", A_["var"].get() == "", A_["var"].get())
app.di.next_field(-1)
app.update()
chk("inapoi in L: 60 ramane afisat", L_["var"].get() == "60")
keys(L_["e"], "75")
chk("L fixat + tastat 75: exact 75", L_["var"].get() == "75", L_["var"].get())
keys(A_["e"], "")
app.di.focus(1)
keys(A_["e"], "90")
app.di.commit()
L2 = ents("LINE")[-1]
chk("linia: 75 la 90 grade", near(L2.dxf.end, (0, 75), 1e-6), tuple(L2.dxf.end))
app.cancel_pick()

# 11. editorul cotei de pe desen: prima tasta inlocuieste valoarea
tool("rect")
for p in ("200;0", "@100;50"):
    app.cmd.set(p)
    app.on_input()
tool("horiz")
for p in ("200;0", "300;0", "250;-20"):
    app.cmd.set(p)
    app.on_input()
tool("")
D = ents("DIMENSION")[-1]
app.dim_inline.open(D)
keys(app.dim_inline.e, "120")
chk("editorul cotei: tastat 120 -> exact 120", app.dim_inline.var.get() == "120", app.dim_inline.var.get())
app.dim_inline.close()

# 12. proprietatile elementului de sub mouse nu sunt acoperite de caseta
def overlap():
    app.update()
    app.canvas.draw()
    lb = app._prop_lbl.get_window_extent(app.canvas.get_renderer())
    cw = app.canvas.get_tk_widget()
    W, H = cw.winfo_width(), cw.winfo_height()
    fb = app.fig.bbox
    sx, sy = W / fb.width, H / fb.height
    L = (lb.x0 * sx, H - lb.y1 * sy, lb.x1 * sx, H - lb.y0 * sy)
    f = app.di.f
    B = (f.winfo_x(), f.winfo_y(), f.winfo_x() + f.winfo_width(), f.winfo_y() + f.winfo_height())
    return not (L[2] <= B[0] or B[2] <= L[0] or L[3] <= B[1] or B[3] <= L[1]), L, B


tool("line")
for p in ("0;0", "200;0"):
    app.cmd.set(p)
    app.on_input()
tool("line")
for xx in (100, 195):                               # la mijloc si langa marginea din dreapta
    xl, yl = app.ax.get_xlim(), app.ax.get_ylim()
    app.ax.set_xlim(xx - (xl[1] - xl[0]) * (0.5 if xx == 100 else 0.9), xx + (xl[1] - xl[0]) * (0.5 if xx == 100 else 0.1))
    app.canvas.draw()
    move(xx, 0)
    move(xx, 0)
    ov, L, B = overlap()
    chk(f"proprietati vizibile si neacoperite de caseta (x={xx})",
        app._prop_lbl.get_visible() and app.di.visible and not ov, (L, B))

bad = [r for r in res if not r[0]]
for ok, n, info in res:
    print(("OK   " if ok else "GRESIT ") + n + ("" if ok else f"   {info}"))
print(f"\n{len(res) - len(bad)}/{len(res)} verificari trecute")
app.modified = False
app.destroy()
sys.exit(1 if bad else 0)
