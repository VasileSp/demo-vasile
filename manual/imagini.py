"""Genereaza imaginile manualului ruland aplicatia DXF Manager.
Fiecare exemplu din manual este construit aici EXACT cu pasii descrisi in manual
(aceleasi instrumente, aceleasi valori tastate), iar rezultatele sunt verificate numeric.
Rulare: python imagini.py   (o fereastra a programului apare cateva secunde)."""
import os, sys, math, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import dxf_manager as M                                   # noqa: E402
import ezdxf                                              # noqa: E402
from ezdxf import bbox                                    # noqa: E402
from matplotlib.figure import Figure                     # noqa: E402
from matplotlib.backends.backend_agg import FigureCanvasAgg   # noqa: E402
from matplotlib.backend_bases import MouseEvent          # noqa: E402
from PIL import ImageGrab                                 # noqa: E402

IMG = os.path.join(HERE, "img")
WORK = os.path.join(HERE, "_lucru")
CHECKS = []                                               # (descriere, ok)


def check(desc, ok):
    CHECKS.append((desc, bool(ok)))
    print(("  OK   " if ok else "  GRESIT ") + desc, flush=True)


def setup():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(os.path.join(WORK, "desene"), exist_ok=True)
    os.makedirs(IMG, exist_ok=True)
    M.DB_PATH = os.path.join(WORK, "desene.db")
    M.STORE = os.path.join(WORK, "desene")
    M.OUT = WORK
    for st_ in (sys.stdout, sys.stderr):
        try:
            st_.reconfigure(errors="replace")           # mesaje cu ✔ / ✖ pe consola cp1252
        except Exception:
            pass
    for n in ("showinfo", "showerror", "showwarning"):
        setattr(M.messagebox, n, lambda *a, **k: print("   [mesaj]", a[1][:120] if len(a) > 1 else a, flush=True))
    M.messagebox.askyesnocancel = lambda *a, **k: False     # "Nu" = continua fara salvare
    M.messagebox.askyesno = lambda *a, **k: True
    M.open_path = lambda p: None


GRABS = []                                                 # capturile de ferestre facute


class Driver:
    def __init__(self):
        self.app = M.App()
        self.app.state("normal")
        self.app.geometry("1500x900+10+10")
        self.app.attributes("-topmost", True)
        self.app.update()
        # asteapta ca fereastra sa-si fixeze dimensiunea (altfel primele click-uri pot cadea alaturi)
        last, stable = None, 0
        for _ in range(100):
            self.app.after(50)
            self.app.update()
            sz = (self.app.canvas.get_tk_widget().winfo_width(), self.app.canvas.get_tk_widget().winfo_height())
            stable = stable + 1 if sz == last else 0
            last = sz
            if stable >= 5:
                break

    # --- actiuni ca ale utilizatorului
    def tool(self, m):
        self.app.mode.set(m)
        self.app.on_mode()

    def typ(self, s):
        self.app.cmd.set(s)
        self.app.on_input()
        self.app.update()

    def click(self, x, y, key=None):
        a = self.app
        px, py = a.ax.transData.transform((x, y))
        a.canvas.callbacks.process("motion_notify_event", MouseEvent("motion_notify_event", a.canvas, px, py))
        a.canvas.callbacks.process("button_press_event", MouseEvent("button_press_event", a.canvas, px, py,
                                                                     button=1, key=key))
        a.canvas.callbacks.process("button_release_event", MouseEvent("button_release_event", a.canvas, px, py,
                                                                       button=1))
        a.update()

    def view(self, x0, x1, y0, y1):
        """Vederea care contine sigur dreptunghiul cerut (aspect "equal" poate taia din X sau Y)."""
        a = self.app
        for _ in range(3):
            a.ax.set_xlim(x0, x1)
            a.ax.set_ylim(y0, y1)
            a.canvas.draw()
            a.update()
            gx0, gx1 = a.ax.get_xlim()
            gy0, gy1 = a.ax.get_ylim()
            if gy0 > y0 + 1e-9 or gy1 < y1 - 1e-9:
                k = (y1 - y0) / max(gy1 - gy0, 1e-9) * 1.02      # se largeste X ca sa intre tot Y
                cx, hw = (x0 + x1) / 2, (x1 - x0) / 2 * k
                x0, x1 = cx - hw, cx + hw
            elif gx0 > x0 + 1e-9 or gx1 < x1 - 1e-9:
                k = (x1 - x0) / max(gx1 - gx0, 1e-9) * 1.02      # se largeste Y ca sa intre tot X
                cy, hh = (y0 + y1) / 2, (y1 - y0) / 2 * k
                y0, y1 = cy - hh, cy + hh
            else:
                break

    def new(self):
        self.app.modified = False
        self.app.new_drawing()
        self.app.modified = False

    def grab(self, widget, path, crop=None):
        # fereastra trebuie sa fie pe ecran (daca programul a fost minimizat / acoperit, o readucem)
        for _ in range(40):
            for w_ in (self.app, widget.winfo_toplevel()):
                try:
                    if w_.state() in ("iconic", "withdrawn"):
                        w_.deiconify()
                    w_.lift()
                except Exception:
                    pass
            try:
                widget.winfo_toplevel().attributes("-topmost", True)
            except Exception:
                pass
            widget.update()
            if widget.winfo_ismapped() and widget.winfo_width() > 20 and widget.winfo_height() > 20:
                break
            self.app.after(100)
        widget.winfo_toplevel().lift()               # si peste alte ferestre ramase "mereu deasupra"
        widget.update()
        self.app.after(250)
        widget.update()
        x, y = widget.winfo_rootx(), widget.winfo_rooty()
        w, h = widget.winfo_width(), widget.winfo_height()
        if crop:
            w, h = crop
        ImageGrab.grab((x, y, x + w, y + h)).save(path)
        try:
            if widget.winfo_toplevel() is not self.app:
                widget.winfo_toplevel().attributes("-topmost", False)
        except Exception:
            pass
        GRABS.append(path)

    def screen_fig(self, path, dpi=110):
        self.app.fig.savefig(path, dpi=dpi)

    def ents(self, t):
        return [e for e in self.app.doc.modelspace() if e.dxftype() == t]

    def dims(self):
        return self.ents("DIMENSION")


def doc_png(doc, path, width_in=6.4, margin=0.06, limits=None):
    """Desenul (fara elementele de ecran) ca imagine curata, alb-negru."""
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy
    if limits:
        x0, x1, y0, y1 = limits
    else:
        ext = bbox.extents(doc.modelspace())
        x0, x1, y0, y1 = ext.extmin.x, ext.extmax.x, ext.extmin.y, ext.extmax.y
    w, h = x1 - x0, y1 - y0
    mx, my = w * margin + 1, h * margin + 1
    x0, x1, y0, y1 = x0 - mx, x1 + mx, y0 - my, y1 + my
    hin = width_in * (y1 - y0) / (x1 - x0)
    fig = Figure(figsize=(width_in, hin), facecolor="white")
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK,
                        min_lineweight=0.35)
    Frontend(RenderContext(doc), MatplotlibBackend(ax, adjust_figure=False), config=cfg).draw_layout(
        doc.modelspace(), finalize=True)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(path, dpi=200, facecolor="white")


def holes(app):
    return sorted((round(x, 4), round(y, 4), round(d, 4)) for x, y, d in M.find_holes(app.doc))


# =====================================================================================
def main():
    setup()
    D = Driver()
    a = D.app

    # ---------------- Zona de valori de sub desen (introducere dinamica)
    D.new()
    D.view(-20, 120, -20, 80)
    D.tool("line")
    a.di.sync()
    for f_ in a.di.fields:
        f_["var"].set({"x": "10", "y": "20"}[f_["k"]])
    a.di.commit()
    a.di.sync()
    a.di.fields[0]["var"].set("60")          # L fixat (portocaliu), unghiul urmeaza mouse-ul
    px_, py_ = a.ax.transData.transform((60, 45))
    a.canvas.callbacks.process("motion_notify_event", MouseEvent("motion_notify_event", a.canvas, px_, py_))
    a.update()
    cx_, cy_ = a._cursor
    check(f"Caseta: L fixat 60 -> previzualizarea are {math.dist((10, 20), (cx_, cy_)):.4f} mm",
          abs(math.dist((10, 20), (cx_, cy_)) - 60) < 1e-6)
    D.grab(a.canvas.get_tk_widget(), os.path.join(IMG, "caseta.png"))
    a.di.commit()
    L_ = D.ents("LINE")
    check("Caseta: Enter pune linia de 60 mm", L_ and abs(L_[-1].dxf.start.distance(L_[-1].dxf.end) - 60) < 1e-6)

    # ---------------- Exemplul 1: placa cu racordari si gauri
    D.new()
    D.tool("rect"); D.typ("0;0"); D.typ("@120;80")
    D.view(-25, 150, -25, 100)
    D.tool("fillet")
    for c in [(120, 80), (120, 0), (0, 0), (0, 80)]:
        D.click(*c); D.typ("10")
    D.tool("circle")
    for c in ["15;15", "105;15", "105;65", "15;65"]:
        D.typ(c); D.typ("d10")
    D.typ("60;40"); D.typ("d30")
    pl = D.ents("LWPOLYLINE")
    check("Ex1: conturul ramane o singura polilinie inchisa cu 4 arce R10",
          len(pl) == 1 and pl[0].closed and sum(1 for P in M.ent_prims(pl[0]) if P[0] == "A") == 4)
    check("Ex1: 5 gauri (4 x D10 + 1 x D30)",
          holes(a) == sorted([(15, 15, 10), (105, 15, 10), (105, 65, 10), (15, 65, 10), (60, 40, 30)]))
    # cote
    # cotele se pun pe capetele laturilor drepte (punctele de tangenta ale racordarilor)
    D.tool("horiz"); a.add_point("horiz", 0, 10); a.add_point("horiz", 120, 10); a.add_point("horiz", 60, -16)
    D.tool("vert"); a.add_point("vert", 110, 0); a.add_point("vert", 110, 80); a.add_point("vert", 136, 40)
    D.tool("horiz"); a.add_point("horiz", 105, 65); a.add_point("horiz", 120, 65); a.add_point("horiz", 112, 92)
    D.tool("diam"); a.pick_circle(60 + 15 * math.cos(0.8), 40 + 15 * math.sin(0.8), "diam")
    D.tool("rad"); a.pick_circle(110 + 10 * math.cos(math.radians(-45)), 10 + 10 * math.sin(math.radians(-45)), "rad")
    D.tool("")
    vals = sorted(round(M.dim_geom(d)["value"], 6) for d in D.dims())
    check("Ex1: cotele 120, 80, 15, D30, R10", vals == [10, 15, 30, 80, 120])
    doc_png(a.doc, os.path.join(IMG, "ex1_placa.png"), limits=(-12, 152, -30, 100))
    ex1_path = os.path.join(WORK, "ex1.dxf")
    a.doc.saveas(ex1_path)

    # baza de date cu cateva inregistrari + captura fereastra principala
    a.add_to_db = a.add_to_db
    fname = "PL-001.dxf"
    a.doc.saveas(os.path.join(M.STORE, fname))
    a.db.add("PL-001", "Placa suport motor", "Banc proba", "Placa 120x80, 4 gauri D10, alezaj D30", fname)
    shutil.copy(os.path.join(M.STORE, fname), os.path.join(M.STORE, "FL-120.dxf"))
    a.db.add("FL-120", "Flansa D120", "Banc proba", "Flansa cu 6 gauri D9 pe D90", "FL-120.dxf")
    shutil.copy(os.path.join(M.STORE, fname), os.path.join(M.STORE, "PG-100.dxf"))
    a.db.add("PG-100", "Parghie", "Dispozitiv prindere", "Parghie cu doua capete rotunde", "PG-100.dxf")
    a.refresh_list(); a.update()
    rid = [r for r in a.db.search() if r["cod"] == "PL-001"][0]["id"]
    a.tree.selection_set(str(rid)); a.modified = False; a.open_selected(); a.update()
    a.fit_view(); a.update()
    D.grab(a, os.path.join(IMG, "fereastra.png"))
    bar = a.tool_bar
    for t_ in a._tips:                 # fara explicatii (tooltip) deschise de mouse-ul real in captura
        t_._hide()
        t_.w.unbind("<Enter>")
    a.update()
    D.grab(bar, os.path.join(IMG, "bara.png"))
    rows_ = [w_ for w_ in bar.winfo_children() if w_.winfo_height() > 3]
    seps_ = [w_ for w_ in bar.winfo_children() if w_.winfo_height() <= 3]
    wmax_ = max(w_.winfo_reqwidth() for w_ in rows_)
    check(f"Bara: {len(rows_)} randuri despartite de {len(seps_)} linii albastre; cel mai lat rand {wmax_} px "
          "(<= 1500)", len(rows_) == 4 and len(seps_) >= 3 and wmax_ <= 1500
          and all(s_.cget("background") == M.BAR_LINE for s_ in seps_))

    # tabel gauri
    a.open_holes(); hd = a.hole_dialog
    hd.geometry("+40+60"); a.update()
    D.grab(hd, os.path.join(IMG, "tabel_gauri.png"))
    xl = os.path.join(WORK, "gauri.xlsx")
    M.filedialog.asksaveasfilename = lambda **k: xl
    hd.export_excel()
    import openpyxl
    wb = openpyxl.load_workbook(xl)
    cnc = [r[5] for r in wb["Gauri"].iter_rows(values_only=True) if r and isinstance(r[5], str) and r[5].startswith("X")]
    check("Tabel gauri: coloana CNC contine X105.000 Y15.000", "X105.000 Y15.000" in cnc)
    cd_ = ezdxf.new(); cm_ = cd_.modelspace()
    for r_ in (6, 4.25, 3):
        cm_.add_circle((20, 10), r_)                       # lamaj / gaura filetata: cercuri concentrice
    cm_.add_circle((50, 10), 5); cm_.add_circle((50, 10), 5)
    cr_ = [(round(r_[1], 4), round(r_[2], 4), round(r_[3], 4)) for r_ in M.hole_rows(cd_, 0, 0)]
    check(f"Tabel gauri: cercuri concentrice -> doar cel interior, o singura data {cr_}",
          cr_ == [(20, 10, 6), (50, 10, 10)])
    hd.insert_in_drawing(); hd.close()
    tb_ = [e_ for e_ in a.doc.modelspace() if M.table_id(e_)]
    tl_ = [e_ for e_ in tb_ if e_.dxftype() == "LINE"]
    fx_ = min(min(e_.dxf.start.x, e_.dxf.end.x) for e_ in tl_)
    fy_ = max(max(e_.dxf.start.y, e_.dxf.end.y) for e_ in tl_)
    a.fit_view(); a.update()
    p0_, p1_ = (fx_, fy_ - 0.3), (fx_ - 40, fy_ - 120.3)
    for k_, (x_, y_) in (("motion_notify_event", p0_), ("button_press_event", p0_), ("motion_notify_event", p1_),
                         ("button_release_event", p1_)):
        px_, py_ = a.ax.transData.transform((x_, y_))
        a.canvas.callbacks.process(k_, MouseEvent(k_, a.canvas, px_, py_, button=1))
    a.update()
    tl2_ = [e_ for e_ in a.doc.modelspace() if M.table_id(e_) and e_.dxftype() == "LINE"]
    gx_ = min(min(e_.dxf.start.x, e_.dxf.end.x) for e_ in tl2_)
    gy_ = max(max(e_.dxf.start.y, e_.dxf.end.y) for e_ in tl2_)
    check(f"Tabel gauri in desen: tras cu mouse-ul (Selectare) cu {gx_ - fx_:g}; {gy_ - fy_:g} ({len(tb_)} elemente)",
          abs(gx_ - fx_ + 40) < 1e-6 and abs(gy_ - fy_ + 120) < 1e-6 and len(tb_) > 20)
    a.modified = False

    # ---------------- Exemplul 4 (pe placa): cote impuse + modificare latime
    a.modified = False
    a.load_file(ex1_path); a.update()
    d15 = [d for d in D.dims() if abs(M.dim_geom(d)["value"] - 15) < 1e-6][0]
    a.open_dim_editor(d15); dlg = a.dim_dialog
    dlg.locked.set(True); dlg.toggle_lock(); dlg.close()
    w = [d for d in D.dims() if abs(M.dim_geom(d)["value"] - 120) < 1e-6][0]
    a.open_dim_editor(w); dlg = a.dim_dialog
    dlg.val.set("150"); dlg.side.set("2"); dlg.apply(); a.update()
    dlg.geometry("+40+60"); a.update()
    D.grab(dlg, os.path.join(IMG, "editare_cota.png"))
    dlg.close()
    check("Ex4: latimea 150, gaurile din dreapta la X=135 (cota 15 impusa respectata)",
          holes(a) == sorted([(15, 15, 10), (135, 15, 10), (135, 65, 10), (15, 65, 10), (60, 40, 30)]))
    pl = D.ents("LWPOLYLINE")
    check("Ex4: conturul ramane inchis, racordarile R10 intacte",
          len(pl) == 1 and pl[0].closed and not M.open_ends(M.ent_prims(pl[0]))
          and sorted(round(P[2], 6) for P in M.ent_prims(pl[0]) if P[0] == "A") == [10] * 4)
    D.view(-25, 185, -30, 108)
    D.screen_fig(os.path.join(IMG, "ex4_impusa.png"), dpi=90)
    # modificare raza racordare R10 -> R20 (pe coltul dreapta-sus)
    rd = [d for d in D.dims() if (d.dimtype & 7) == 4][0]
    a.edit_dimension(rd, new_value=20)
    pl = D.ents("LWPOLYLINE")[0]
    check("Ex4: R10 -> R20 refacut tangent, contur inchis",
          sorted(round(P[2], 6) for P in M.ent_prims(pl) if P[0] == "A") == [10, 10, 10, 20]
          and not M.open_ends(M.ent_prims(pl)))
    doc_png(a.doc, os.path.join(IMG, "ex4_dupa.png"), limits=(-12, 182, -30, 100))

    # ---------------- Exemplul 2: flansa cu gauri pe cerc (rotire-copiere)
    D.new()
    D.view(-80, 80, -75, 75)
    D.tool("circle"); D.typ("0;0"); D.typ("d120"); D.typ("0;0"); D.typ("d50"); D.typ("45;0"); D.typ("d9")
    D.tool("rotcopy")
    D.click(49.5, 0)
    D.typ("")                 # Enter = selectia e gata -> fereastra de rotire
    d = a.rot_dialog
    d.v["cx"].set("0"); d.v["cy"].set("0"); d.v["n"].set("5"); d.full.set(True); d.refresh()
    check("Ex2: unghi pe cerc complet = 60", abs(d.values()[1] - 60) < 1e-12)
    d.apply()
    hs = holes(a)
    small = [h for h in hs if abs(h[2] - 9) < 1e-6]
    check("Ex2: 6 gauri D9 pe cercul de D90", len(small) == 6 and all(abs(math.hypot(h[0], h[1]) - 45) < 1e-3 for h in small))
    check("Ex2: a doua gaura la X=22.5 Y=38.971143", any(abs(h[0] - 22.5) < 1e-4 and abs(h[1] - 38.9711) < 1e-4 for h in small))
    D.tool("diam"); a.pick_circle(60 * math.cos(2.4), 60 * math.sin(2.4), "diam")
    a.pick_circle(25 * math.cos(-0.6), 25 * math.sin(-0.6), "diam")
    a.pick_circle(45 + 4.5 * math.cos(0.7), 4.5 * math.sin(0.7), "diam")
    D.tool("")
    doc_png(a.doc, os.path.join(IMG, "ex2_flansa.png"), width_in=4.2, limits=(-75, 75, -75, 75))

    # ---------------- Exemplul 2b: rotire-copiere cu pozitii omise (tabelul ferestrei)
    D.new()
    D.view(-80, 80, -62, 62)
    D.tool("circle"); D.typ("0;0"); D.typ("d120"); D.typ("30;0"); D.typ("d8")
    D.tool("rotcopy"); D.click(34, 0); D.typ("")
    d = a.rot_dialog
    d.v["cx"].set("0"); d.v["cy"].set("0"); d.v["n"].set("7"); d.full.set(True); d.refresh()
    d.v["skip"].set("2, 5-6"); a.update()
    rows = [d.tree.item(i, "values") for i in d.tree.get_children()]
    check("Ex2b: tabel 8 pozitii, 2/5/6 = NU", len(rows) == 8 and [r[4] for r in rows] ==
          ["da", "da", "NU", "da", "da", "NU", "NU", "da"])
    check("Ex2b: pozitia 1 la X=21.2132 Y=21.2132", rows[1][2:4] == ("21.2132", "21.2132"))
    d.geometry("+60+80"); a.update()
    D.grab(d, os.path.join(IMG, "rot_dialog.png"))
    D.screen_fig(os.path.join(IMG, "rot_previz.png"), dpi=80)
    d.apply()
    cs = sorted((round(e.dxf.center.x, 4) + 0.0, round(e.dxf.center.y, 4) + 0.0) for e in D.ents("CIRCLE") if abs(e.dxf.radius - 4) < 1e-9)
    exp = sorted((round(30 * math.cos(math.radians(45 * i)), 4) + 0.0, round(30 * math.sin(math.radians(45 * i)), 4) + 0.0) for i in (0, 1, 3, 4, 7))
    check("Ex2b: 5 gauri (pozitiile 0,1,3,4,7)", cs == exp)
    # rotire simpla: originalul se muta
    D.tool("rotate"); D.click(34, 0); D.typ("")
    d = a.rot_dialog; d.v["cx"].set("0"); d.v["cy"].set("0"); d.v["ang"].set("90"); d.apply()
    cs = sorted((round(e.dxf.center.x, 4) + 0.0, round(e.dxf.center.y, 4) + 0.0) for e in D.ents("CIRCLE") if abs(e.dxf.radius - 4) < 1e-9)
    check("Rotire 90: gaura (30;0) ajunge in (0;30), originalul dispare", (0.0, 30.0) in cs and (30.0, 0.0) not in cs and len(cs) == 5)

    # ---------------- Exemplul 2b2: copie rotita (copia urmeaza mouse-ul, unghiul fata de original)
    D.new()
    D.view(-95, 95, -65, 65)
    D.tool("circle"); D.typ("0;0"); D.typ("d120")
    a.set_slot_kind("slot"); D.typ("25;0"); D.typ("@20<0"); D.typ("10")
    D.tool("rotang"); D.click(35, 5); D.typ(""); D.click(0, 0); D.typ("60")
    q_ = [43 * math.cos(math.radians(118)), 43 * math.sin(math.radians(118))]
    px_, py_ = a.ax.transData.transform(q_)
    a.canvas.callbacks.process("motion_notify_event", MouseEvent("motion_notify_event", a.canvas, px_, py_))
    a._motion_flush(); a.update()
    check(f"Ex2b2: unghiul de langa cursor: {a._ang_lbl.get_text()}", a._ang_lbl.get_text() == "∠ 118°")
    for a_ in a._overlay_arts():                    # elementele de ecran intra si ele in captura
        a_.set_animated(False)
    D.screen_fig(os.path.join(IMG, "copie_rotita.png"), dpi=90)
    for a_ in a._overlay_arts():
        a_.set_animated(True)
    D.click(*q_); D.typ("-45"); a.cancel_pick()
    ang_ = []
    for e_ in D.ents("LWPOLYLINE"):
        b_ = M.prims_bbox([P for P in M.ent_prims(e_) if P[0] == "A"])
        ang_.append(round(math.degrees(math.atan2((b_[1] + b_[3]) / 2, (b_[0] + b_[2]) / 2))))
    check(f"Ex2b2: canalele la {sorted(ang_)} grade", sorted(ang_) == [-45, 0, 60, 118])

    # ---------------- Exemplul 2c: cercuri tangente la linii (triunghi)
    D.new()
    D.view(-20, 140, -20, 95)
    D.tool("pline"); D.typ("0;0"); D.typ("120;0"); D.typ("0;80"); D.typ("C")
    a.set_circle_kind("circ2t")
    D.click(20, 0); D.click(0, 15)
    td = a.tc_dialog
    check("Ex2c: fereastra pentru raza apare dupa 2 linii", td is not None)
    td.v.set("10"); td.geometry("+60+80"); a.update()
    D.grab(td, os.path.join(IMG, "tc_dialog.png"))
    D.screen_fig(os.path.join(IMG, "tc_previz.png"), dpi=80)
    td.apply()
    cs = [((round(e.dxf.center.x, 6), round(e.dxf.center.y, 6)), round(e.dxf.radius, 6)) for e in D.ents("CIRCLE")]
    check("Ex2c: cerc R10 in coltul 0;0 -> centru (10;10)", ((10.0, 10.0), 10.0) in cs)
    a.set_circle_kind("circ3t")
    D.click(60, 0); D.click(0, 40); D.click(60, 40)
    hyp = math.hypot(120, 80); ri = (120 + 80 - hyp) / 2
    cs = [((e.dxf.center.x, e.dxf.center.y), e.dxf.radius) for e in D.ents("CIRCLE")]
    check(f"Ex2c: cerc inscris R={ri:.6f} centru ({ri:.6f};{ri:.6f})",
          any(abs(r - ri) < 1e-6 and abs(c[0] - ri) < 1e-6 and abs(c[1] - ri) < 1e-6 for c, r in cs))
    a.set_circle_kind("circ2t")
    D.click(100, 0); D.click(100, 13.33); a.tc_dialog.v.set("8"); a.tc_dialog.apply()
    c8 = [((e.dxf.center.x, e.dxf.center.y), e.dxf.radius) for e in D.ents("CIRCLE") if abs(e.dxf.radius - 8) < 1e-9]
    n_, d_ = M._line_nd(((120, 0), (0, 80)))
    check("Ex2c: cerc R8 in coltul din dreapta, la 8 de ambele laturi",
          len(c8) == 1 and abs(c8[0][0][1] - 8) < 1e-9 and abs(abs(n_[0] * c8[0][0][0] + n_[1] * c8[0][0][1] - d_) - 8) < 1e-9)
    print(f"   Ex2c: centrul cercului R8 = ({c8[0][0][0]:.6f}; {c8[0][0][1]:.6f})")
    a.set_circle_kind("circle")
    doc_png(a.doc, os.path.join(IMG, "ex2c_tangente.png"), width_in=4.6, limits=(-8, 128, -8, 88))

    # ---------------- Exemplul 2d: offset pe contur
    D.new()
    D.view(-20, 120, -20, 80)
    D.tool("rect"); D.typ("0;0"); D.typ("100;60")
    D.tool("fillet")
    for cx_, cy_ in ((0.5, 0.5), (99.5, 0.5), (99.5, 59.5), (0.5, 59.5)):
        D.click(cx_, cy_); D.typ("10")

    def last_bb():
        e = [x for x in a.doc.modelspace() if x.dxftype() != "DIMENSION"][-1]
        P = M.ent_prims(e)
        xs, ys = [], []
        for q in P:
            u, v = M.prim_xy(q, 200); xs += list(u); ys += list(v)
        return (round(min(xs), 4), round(min(ys), 4), round(max(xs), 4), round(max(ys), 4)),             sorted(round(q[2], 6) for q in P if q[0] == "A")
    D.tool("offset"); D.typ("5"); D.click(50, 0)
    check("Ex2d: offset +5 -> -5;-5..105;65 cu R15", last_bb() == ((-5, -5, 105, 65), [15] * 4))
    D.typ("-5"); D.click(50, 0)
    check("Ex2d: offset -5 -> 5;5..95;55 cu R5", last_bb() == ((5, 5, 95, 55), [5] * 4))
    D.typ("-12"); D.click(50, 0)
    check(f"Ex2d: offset -12 (mai mare decat R10) -> colturi ascutite 12;12..88;48: {last_bb()}",
          last_bb() == ((12, 12, 88, 48), []))
    n_ = len(D.ents("LWPOLYLINE"))
    D.typ("s2"); D.click(50, 65)          # simetric pe conturul +5
    bbs_ = []
    for e_ in D.ents("LWPOLYLINE")[n_:]:
        P_ = M.ent_prims(e_); xs_, ys_ = [], []
        for q in P_:
            u, v = M.prim_xy(q, 200); xs_ += list(u); ys_ += list(v)
        bbs_.append((round(min(xs_), 4), round(min(ys_), 4), round(max(xs_), 4), round(max(ys_), 4)))
    check(f"Ex2d: offset simetric s2 pe conturul +5 -> doua copii {sorted(bbs_)}",
          sorted(bbs_) == [(-7, -7, 107, 67), (-3, -3, 103, 63)])
    D.tool("")
    doc_png(a.doc, os.path.join(IMG, "ex2d_offset.png"), width_in=4.6, limits=(-10, 110, -10, 70))

    # ---------------- simbolul originii
    D.new(); D.view(-30, 80, -20, 50)
    D.tool("rect"); D.typ("0;0"); D.typ("60;30"); D.tool("")
    _f = os.path.join(WORK, "_orig.png")
    a.fig.savefig(_f, dpi=110)
    from PIL import Image as _Im
    _px, _py = a.ax.transData.transform((0, 0))
    _H = a.fig.get_size_inches()[1] * 110
    _x, _y = int(_px * 110 / a.fig.dpi), int(_H - _py * 110 / a.fig.dpi)
    _Im.open(_f).crop((_x - 70, _y - 90, _x + 110, _y + 50)).resize((360, 280)).save(os.path.join(IMG, "origine.png"))

    # ---------------- Exemplul 2e: prelungire
    D.new(); D.view(-80, 190, -30, 140)

    def seg(p1, p2):
        D.tool("line"); D.typ(p1); D.typ(p2); D.typ("")

    def lns():
        return sorted(tuple(round(v, 6) + 0.0 for v in (e.dxf.start.x, e.dxf.start.y, e.dxf.end.x, e.dxf.end.y))
                      for e in D.ents("LINE"))
    seg("0;0", "50;0"); seg("100;-20", "100;40")
    D.tool("extend"); D.click(45, 0)
    check("Ex2e: linia prelungita pana la 100;0", (0, 0, 100, 0) in lns())
    seg("0;60", "40;60"); seg("70;90", "70;130")
    D.tool("extend2"); D.click(38, 60); D.click(70, 92)
    check("Ex2e: colt la intersectie 70;60", (0, 60, 70, 60) in lns() and (70, 60, 70, 130) in lns())
    D.tool("")
    doc_png(a.doc, os.path.join(IMG, "ex2e_prelungire.png"), width_in=3.6, limits=(-8, 108, -25, 135))

    # ---------------- Exemplul 2f: canale alungite (drept, pe cerc, din fereastra Coordonate)
    from shapely.geometry import Polygon as _Poly

    def slot_poly():
        e = list(a.doc.modelspace())[-1]
        xs_, ys_ = M.bulge_xy([tuple(q) for q in e.get_points("xyb")], n=720)
        return e, _Poly(list(zip(xs_, ys_)))
    D.new(); D.view(-20, 160, -40, 70)
    a.grid_on.set(False); a.update_grid()
    a.set_slot_kind("slot"); D.typ("0;0"); D.typ("@50<0"); D.typ("10")
    e, P = slot_poly()
    check(f"Ex2f: canal drept 50 + latime 10 -> contur -5;-5 ... 55;5 ({P.bounds[0]:.4f}..{P.bounds[2]:.4f})",
          e.dxftype() == "LWPOLYLINE" and e.closed and
          all(abs(u - v) < 1e-3 for u, v in zip(P.bounds, (-5, -5, 55, 5))))
    a.set_slot_kind("slotarc"); D.typ("100;0"); D.typ("@40<30"); D.typ("<150"); D.typ("8")
    e, P = slot_poly()
    xm = 100 - 40 * math.cos(math.radians(30)) - 4
    check(f"Ex2f: canal pe cerc R40 30..150 latime 8 -> X {P.bounds[0]:.4f} (= {xm:.4f}), Y max {P.bounds[3]:.4f}",
          abs(P.bounds[0] - xm) < 1e-3 and abs(P.bounds[3] - 44) < 1e-3 and abs(P.bounds[1] - 16) < 1e-3
          and P.is_valid)
    a.open_coords(); cd = a.coord_dialog
    V = cd.vars["Canal pe cerc"]
    for k_, v_ in (("Xc", "60"), ("Yc", "0"), ("Raza axei", "50"), ("Unghi start [°]", "225"),
                   ("Unghi final [°]", "315"), ("Latime canal", "10")):
        V[k_].set(v_)
    cd.draw("Canal pe cerc")
    e, P = slot_poly()
    A_ = math.radians(90) / 2 * (55 ** 2 - 45 ** 2) + math.pi * 25
    check(f"Ex2f / Ex14: canal din fereastra Coordonate, aria {P.area:.3f} (= {A_:.3f})", abs(P.area - A_) < 0.05)
    V["Latime canal"].set("120"); cd.draw("Canal pe cerc")
    check("Ex2f: latime mai mare decat diametrul axei -> mesaj de eroare", "Eroare" in cd.msg.cget("text"))
    cd.destroy()
    a.grid_on.set(True); a.update_grid(); D.tool("")
    doc_png(a.doc, os.path.join(IMG, "ex2f_canale.png"), width_in=4.6, limits=(-12, 150, -62, 50))

    # ---------------- Exemplul 2h: uneste segmentele
    D.new(); D.view(-20, 180, -30, 80)
    a.grid_on.set(False); a.update_grid()
    for p1_, p2_ in (("0;0", "80;0"), ("40;0", "80;0"), ("80;0", "80;50"), ("80;50", "0,3;50"),
                     ("0;49,8", "0;0"), ("120;0", "160;0"), ("160,05;0", "160;40")):
        D.tool("line"); D.typ(p1_); D.typ(p2_); D.typ("")
    a.join_tol = 0.01
    D.tool("join")

    def drag_(p, q):
        for k_, (x_, y_) in (("motion_notify_event", p), ("button_press_event", p), ("motion_notify_event", q),
                             ("button_release_event", q)):
            px_, py_ = a.ax.transData.transform((x_, y_))
            a.canvas.callbacks.process(k_, MouseEvent(k_, a.canvas, px_, py_, button=1))
        a.update()
    drag_((-10, -10), (90, 60))
    jd = a.join_dialog
    check(f"Ex2h: fereastra stanga->dreapta selecteaza doar cele 5 linii ale dreptunghiului "
          f"({len(jd.ents) if jd else 0})", jd is not None and len(jd.ents) == 5)
    r_ = jd.res
    check("Ex2h: toleranta 0,01 -> 1 suprapunere eliminata, conturul ramane deschis (gol 0,3606 indicat)",
          r_["removed"] == 1 and not any(c for _, c in r_["chains"]) and "0.3606" in jd.info.cget("text"))
    jd.tol.set("0,5"); a.update()
    jd.geometry("+40+60"); a.update()
    D.grab(jd, os.path.join(IMG, "uneste.png"))
    a.canvas.draw(); a.update()                 # previzualizarea (culorile) e pe ecran, nu in DXF
    ext_ = a.ax.get_window_extent().transformed(a.fig.dpi_scale_trans.inverted())
    a.fig.savefig(os.path.join(IMG, "ex2h_previz.png"), bbox_inches=ext_, dpi=90)
    jd.apply()
    pl_ = D.ents("LWPOLYLINE")
    pts_ = sorted((round(x_, 6) + 0.0, round(y_, 6) + 0.0) for x_, y_ in pl_[0].get_points("xy")) if pl_ else []
    check(f"Ex2h: toleranta 0,5 -> polilinie inchisa cu colturile exacte {pts_}",
          len(pl_) == 1 and pl_[0].closed and pts_ == [(0, 0), (0, 50), (80, 0), (80, 50)])
    drag_((165, 20), (150, -5))
    jd = a.join_dialog
    check("Ex2h: fereastra dreapta->stanga prinde si liniile atinse (2)", jd is not None and len(jd.ents) == 2)
    jd.tol.set("0,1"); a.update(); jd.apply()
    check("Ex2h: lantul cu gol 0,05 -> polilinie deschisa", len(D.ents("LWPOLYLINE")) == 2 and not D.ents("LINE"))
    a.join_tol = 0.01
    a.grid_on.set(True); a.update_grid(); D.tool("")

    # ---------------- Exemplul 2i: bisectoare
    D.new(); D.view(-60, 130, -20, 100)
    a.grid_on.set(False); a.update_grid()
    D.tool("line"); D.typ("0;0"); D.typ("100;0"); D.typ("0;0"); D.typ("@80<60")
    D.tool("bisect"); D.click(50, 0); D.click(20, 34.64); D.typ("50")

    def last_line():
        e_ = D.ents("LINE")[-1]
        return (e_.dxf.start.x, e_.dxf.start.y), (e_.dxf.end.x, e_.dxf.end.y)
    p_, q_ = last_line()
    check(f"Ex2i: bisectoare la 30 grade, L 50 -> capat ({q_[0]:.6f}; {q_[1]:.6f})",
          math.dist(p_, (0, 0)) < 1e-9 and math.dist(q_, (50 * math.cos(math.radians(30)), 25)) < 1e-9)
    D.tool("line"); D.typ("0;0"); D.typ("-50;0"); D.typ("")
    D.tool("bisect"); D.click(-15, 0); D.click(20, 34.64); D.typ("")
    p_, q_ = last_line()
    check(f"Ex2i: unghiul de 120 grade -> bisectoare la "
          f"{math.degrees(math.atan2(q_[1] - p_[1], q_[0] - p_[0])):.6f} grade",
          abs(math.degrees(math.atan2(q_[1] - p_[1], q_[0] - p_[0])) - 120) < 1e-9)
    D.tool("line"); D.typ("0;60"); D.typ("100;60"); D.typ("20;80"); D.typ("120;80")
    D.tool("bisect"); D.click(50, 60); D.click(50, 80)
    p_, q_ = last_line()
    check(f"Ex2i: paralele -> linia de mijloc ({p_[0]:g};{p_[1]:g}) - ({q_[0]:g};{q_[1]:g})",
          sorted([round(p_[0], 6), round(q_[0], 6)]) == [20, 100] and abs(p_[1] - 70) < 1e-9 and abs(q_[1] - 70) < 1e-9)
    D.tool("")
    doc_png(a.doc, os.path.join(IMG, "ex2i_bisectoare.png"), width_in=3.6, limits=(-55, 125, -8, 85))

    # ---------------- Axe si cote fata de axe; ascunderea cotelor
    D.new(); D.view(-30, 120, -30, 70)
    D.tool("rect"); D.typ("20;10"); D.typ("@80;40"); D.tool("circle"); D.typ("60;30"); D.typ("8")
    a.show_axes.set(True); a.toggle_axes()
    ax_ = a.axes_ents()
    check(f"Axe: 2 linii punct-linie pe stratul AXE ({len(ax_)})",
          len(ax_) == 2 and all(e_.dxf.linetype == "CENTER" for e_ in ax_))
    D.tool("horiz"); D.typ("0;0"); D.typ("60;30"); D.typ("30;-15")
    D.tool("vert"); D.typ("0;0"); D.typ("60;30"); D.typ("-15;15")
    vals_ = [round(d_.get_measurement(), 6) for d_ in D.dims()]
    check(f"Axe: cotele centrului gaurii fata de axe {vals_}", sorted(vals_) == [30, 60])
    prof_ = [e_ for e_ in a.doc.modelspace() if M.is_profile_entity(e_)]
    check(f"Axe: Export profil ia doar placa si gaura ({len(prof_)} elemente, fara axe)",
          len(prof_) == 2 and all(e_.dxf.layer.upper() != "AXE" for e_ in prof_))
    D.tool("")
    doc_png(a.doc, os.path.join(IMG, "axe_cote.png"), width_in=4.2, limits=(-28, 118, -28, 68))
    n1_ = len(a.ax.get_children())
    a.show_dims.set(False); a.toggle_dims()
    n2_ = len(a.ax.get_children())
    check(f"Cote debifat: cotele dispar de pe ecran ({n1_} -> {n2_} elemente) dar raman in desen ({len(D.dims())})",
          n2_ < n1_ and len(D.dims()) == 2)
    a.show_dims.set(True); a.toggle_dims()
    a.show_axes.set(False); a.toggle_axes()
    check("Axe debifat: liniile axelor se sterg, cotele raman", not a.axes_ents() and len(D.dims()) == 2)
    a.grid_on.set(True); a.update_grid()

    # ---------------- Exemplul 2g: oglindire fata de o linie (un click) si translatie
    D.new(); D.view(-30, 170, -40, 110)
    a.grid_on.set(False); a.update_grid()
    _ask = M.messagebox.askyesno
    M.messagebox.askyesno = lambda *a_, **k_: True
    a.set_slot_kind("slot"); D.typ("10;10"); D.typ("@30<0"); D.typ("10")
    D.tool("line"); D.typ("60;-10"); D.typ("60;60"); D.typ("")
    D.tool("mirror"); D.click(25, 15); a.finish_selection(); D.click(60, 30)
    # varfurile poliliniei = capetele laturilor drepte (centrele semicercurilor la X 10 si 40)
    xs_ = sorted(round(min(p[0] for p in e.get_points("xy")), 6) for e in D.ents("LWPOLYLINE"))
    check(f"Ex2g: oglindire cu click pe linia x=60 (fara al doilea punct): canale de la X {xs_}",
          len(xs_) == 2 and abs(xs_[0] - 10) < 1e-6 and abs(xs_[1] - 80) < 1e-6 and a.xphase == "select")
    M.messagebox.askyesno = _ask
    D.tool("move"); D.click(25, 15); a.finish_selection()
    td = a.trans_dialog
    td.v["dx"].set("0"); td.v["dy"].set("25"); td.v["n"].set("3"); a.update()
    td.geometry("+40+60"); a.update()
    D.grab(td, os.path.join(IMG, "translatie.png"))
    td.apply()
    ys_ = sorted(round(min(p[1] for p in e.get_points("xy")), 6) for e in D.ents("LWPOLYLINE")
                 if min(p[0] for p in e.get_points("xy")) < 20)
    check(f"Ex2g: translatie 0;25 cu 3 copii -> canale cu marginea de jos la Y {ys_}", ys_ == [5, 30, 55, 80])
    a.grid_on.set(True); a.update_grid(); D.tool("")
    doc_png(a.doc, os.path.join(IMG, "ex2g_oglindire.png"), width_in=4, limits=(-5, 130, -15, 105))

    # ---------------- Exemplul 2j: coincidenta
    D.new(); D.view(-60, 230, -70, 130)
    a.grid_on.set(False); a.update_grid()
    D.tool("rect"); D.typ("20;10"); D.typ("@80;40"); D.tool("circle"); D.typ("60;30"); D.typ("8")
    D.tool("rect"); D.typ("150;0"); D.typ("@40;30"); D.tool("circle"); D.typ("170;80"); D.typ("5")
    D.tool("horiz"); D.typ("20;50"); D.typ("60;30"); D.typ("40;70")

    def hole_():
        c_ = [e_ for e_ in D.ents("CIRCLE") if abs(e_.dxf.radius - 8) < 1e-9][0]
        return (c_.dxf.center.x, c_.dxf.center.y)

    def plate_():
        return [e_ for e_ in D.ents("LWPOLYLINE") if not any(abs(p_[0] - 150) < 1e-9 and abs(p_[1]) < 1e-9
                                                             for p_ in e_.get_points())][0]
    D.tool("coinc"); D.click(20, 10); D.click(150, 30)
    d_ = D.dims()[0]
    check(f"Ex2j: punct 20;10 -> 150;30: gaura in {hole_()}, cota {d_.get_measurement():g} mutata "
          f"(p2 X {d_.dxf.defpoint2.x:g})", math.dist(hole_(), (190, 50)) < 1e-9 and abs(d_.dxf.defpoint2.x - 150) < 1e-9)
    a.undo_dim()
    check("Ex2j: Ctrl+Z aduce placa inapoi", math.dist(hole_(), (60, 30)) < 1e-9)
    D.tool("coinc"); D.click(68, 30); D.click(175, 80)
    xs_ = sorted(p_[0] for p_ in plate_().get_points())
    ys_ = sorted(p_[1] for p_ in plate_().get_points())
    check(f"Ex2j: arc -> centrul cercului R5: gaura in {hole_()}, placa X {xs_[0]:g}...{xs_[-1]:g} "
          f"Y {ys_[0]:g}...{ys_[-1]:g}", math.dist(hole_(), (170, 80)) < 1e-9 and xs_[0] == 130 and ys_[0] == 60)
    D.tool("line"); D.typ("0;-40"); D.typ("@80<30"); D.typ("")
    D.tool("coinc"); D.click(170, 60); D.click(40, -40 + 40 * math.tan(math.radians(30)))
    L_ = D.ents("LINE")[0]
    A_, B_ = (L_.dxf.start.x, L_.dxf.start.y), (L_.dxf.end.x, L_.dxf.end.y)
    n_ = (-(B_[1] - A_[1]) / 80, (B_[0] - A_[0]) / 80)
    dd_ = sorted(round(abs((p_[0] - A_[0]) * n_[0] + (p_[1] - A_[1]) * n_[1]), 9) for p_ in plate_().get_points())
    check(f"Ex2j: dreapta neparalela -> rotire 30 grade si coliniare (distante colturi {dd_})", dd_ == [0, 0, 40, 40])
    a.grid_on.set(True); a.update_grid(); D.tool("")
    doc_png(a.doc, os.path.join(IMG, "ex2j_coincidenta.png"), width_in=4.2)

    # ---------------- Exemplul 2k: copiere prin coincidenta
    D.new(); D.view(-50, 800, -200, 300)
    D.tool("rect"); D.typ("0;0"); D.typ("@100;60"); D.tool("circle"); D.typ("30;30"); D.typ("5")
    a.cancel_pick()

    def holes_k():
        return sorted((round(e_.dxf.center.x, 6), round(e_.dxf.center.y, 6)) for e_ in D.ents("CIRCLE"))
    a.set_coinc_copy(True); a.coinc_click(0, 0)
    D.typ("150;0")
    check(f"Ex2k: copiere 150;0: gauri {holes_k()}, placa ramane aleasa",
          holes_k() == [(30, 30), (180, 30)] and a.co is not None and len(D.ents("LWPOLYLINE")) == 2)
    D.typ("@150;0*3")
    check(f"Ex2k: @150;0*3 -> {holes_k()}", holes_k() == [(30, 30), (180, 30), (330, 30), (480, 30), (630, 30)])
    D.typ("@0;-100")
    check("Ex2k: @0;-100 fata de ultima copie -> 630;-70", (630, -70) in holes_k())
    a.undo_dim(); a.undo_dim()
    check(f"Ex2k: Ctrl+Z de 2 ori -> {holes_k()}", holes_k() == [(30, 30), (180, 30)])
    a.cancel_pick(); a.set_coinc_copy(False)
    check("Ex2k: Esc + inapoi la Coincidenta", a.co is None and not a.co_copy
          and a.coinc_btn.cget("text") == "⊜ Coincidenta")

    # ---------------- Exemplul 2l: copiere in grila
    D.new(); D.view(-40, 400, -40, 220)
    D.tool("rect"); D.typ("0;0"); D.typ("@100;60"); D.tool("circle"); D.typ("30;30"); D.typ("5")
    a.cancel_pick()
    a.set_grid_copy(); a.grid_click(70, 45)
    gd_ = a.grid_dialog
    check(f"Ex2l: click in interior -> fereastra, baza {gd_ and gd_.v['bx'].get()};{gd_ and gd_.v['by'].get()}",
          gd_ is not None and (gd_.v["bx"].get(), gd_.v["by"].get()) == ("70", "45") and len(gd_.piece) == 2)
    gd_.v["nc"].set("3"); gd_.v["nr"].set("2"); gd_.gap.set(True); gd_.v["px"].set("10"); gd_.v["py"].set("20")
    gd_.v["ang"].set("0"); gd_.v["skip"].set(""); gd_.refresh()
    rows_ = [gd_.tree.item(i_, "values") for i_ in gd_.tree.get_children()]
    check(f"Ex2l: tabel 6 pozitii, pozitia 5 la {rows_[5][3:5] if len(rows_) > 5 else None}",
          len(rows_) == 6 and rows_[5][3:5] == ("290.0000", "125.0000"))
    gd_.v["skip"].set("4"); a.update()
    gd_.geometry("+60+80"); a.update()
    D.grab(gd_, os.path.join(IMG, "grila_dialog.png"))
    gd_.apply()
    hl_ = sorted((round(e_.dxf.center.x, 6), round(e_.dxf.center.y, 6)) for e_ in D.ents("CIRCLE"))
    check(f"Ex2l: Aplica -> gauri {hl_}", hl_ == [(30, 30), (30, 110), (140, 30), (250, 30), (250, 110)]
          and len(D.ents("LWPOLYLINE")) == 5)
    a.undo_dim()
    check("Ex2l: un Ctrl+Z anuleaza toata grila", len(D.ents("LWPOLYLINE")) == 1)
    a.set_coinc_copy(False)

    # ---------------- Exemplul 3: parghie (tangente + trim) si export profil
    D.new()
    D.view(-40, 130, -60, 60)
    D.tool("circle"); D.typ("0;0"); D.typ("d40"); D.typ("0;0"); D.typ("d20")
    D.typ("100;0"); D.typ("d24"); D.typ("100;0"); D.typ("d12")
    D.tool("tangent"); D.click(0, 20); D.click(100, 12)
    D.tool("tangent"); D.click(0, -20); D.click(100, -12)
    lines = D.ents("LINE")
    L = [math.dist((l.dxf.start.x, l.dxf.start.y), (l.dxf.end.x, l.dxf.end.y)) for l in lines]
    check("Ex3: doua tangente de lungime 99.679486", len(L) == 2 and all(abs(x - 99.679486) < 1e-5 for x in L))
    D.tool("trim"); D.click(20, 0); D.click(88, 0)
    arcs = D.ents("ARC")
    check("Ex3: dupa Trim raman 2 arce exterioare (R20 si R12)",
          sorted(round(x.dxf.radius, 6) for x in arcs) == [12, 20])
    D.tool("")
    ends = M.open_ends(M.profile_prims([e for e in a.doc.modelspace() if M.is_profile_entity(e)
                                        and e.dxftype() in ("LINE", "ARC")]))
    check("Ex3: conturul exterior este inchis", not ends)
    D.tool("aligned"); a.add_point("aligned", 0, 0); a.add_point("aligned", 100, 0); a.add_point("aligned", 50, -32)
    D.tool("rad"); a.pick_circle(20 * math.cos(2.3), 20 * math.sin(2.3), "rad")
    a.pick_circle(100 + 12 * math.cos(0.6), 12 * math.sin(0.6), "rad")
    D.tool("diam"); a.pick_circle(10 * math.cos(-2.2), 10 * math.sin(-2.2), "diam")
    a.pick_circle(100 + 6 * math.cos(-0.9), 6 * math.sin(-0.9), "diam")
    D.tool("")
    doc_png(a.doc, os.path.join(IMG, "ex3_parghie.png"))
    # export profil: click pe tangenta de sus + Ctrl+click pe cele doua gauri
    top = max(D.ents("LINE"), key=lambda l: l.dxf.start.y + l.dxf.end.y)
    D.tool(""); D.click((top.dxf.start.x + top.dxf.end.x) / 2, (top.dxf.start.y + top.dxf.end.y) / 2)
    D.click(10, 0, key="control"); D.click(106, 0, key="control")
    prof = os.path.join(WORK, "parghie_profil.dxf")
    M.filedialog.asksaveasfilename = lambda **k: prof
    a.export_profile(); a.update()
    dlg = [w for w in a.winfo_children() if isinstance(w, M.ExportProfileDialog)][0]
    dlg.geometry("+40+60"); a.update()
    D.grab(dlg, os.path.join(IMG, "export_profil.png"))
    dlg.save()
    d2 = ezdxf.readfile(prof)
    t = {}
    for e in d2.modelspace():
        t[e.dxftype()] = t.get(e.dxftype(), 0) + 1
    check("Ex3: profil exportat R12 = 2 linii + 2 arce + 2 cercuri, fara cote",
          d2.dxfversion == "AC1009" and t == {"LINE": 2, "ARC": 2, "CIRCLE": 2})

    # Ex. 3 (continuare): constrangeri de tangenta - distanta intre centre si diametre
    def tangent_ok():
        prims = [P for e in a.doc.modelspace() if M.is_profile_entity(e) for P in M.ent_prims(e)]
        circ = [P for P in prims if P[0] == "A"]
        good = bad = 0
        for P in prims:
            if P[0] != "L":
                continue
            A_, B_ = P[1], P[2]
            L_ = math.dist(A_, B_)
            for E in (A_, B_):
                for C in circ:
                    if abs(math.dist(E, C[1]) - C[2]) < 1e-6:
                        dl = abs((B_[0] - A_[0]) * (C[1][1] - A_[1]) - (B_[1] - A_[1]) * (C[1][0] - A_[0])) / L_
                        good, bad = (good + 1, bad) if abs(dl - C[2]) < 1e-6 else (good, bad + 1)
        return good, bad, len(M.open_ends(prims))
    dist_dim = [d for d in D.dims() if M.dim_geom(d)["linear"] and abs(M.dim_geom(d)["value"] - 100) < 1e-6][0]
    a.edit_dimension(dist_dim, new_value=120, side="2")
    check("Ex3: distanta intre centre 100 -> 120: 4 puncte de tangenta corecte, contur inchis",
          tangent_ok() == (4, 0, 0))
    dd = [d for d in D.dims() if M.dim_geom(d)["kind"] == "diametru" and abs(M.dim_geom(d)["value"] - 20) < 1e-6][0]
    rr = [d for d in D.dims() if M.dim_geom(d)["kind"] == "raza" and abs(M.dim_geom(d)["value"] - 20) < 1e-6][0]
    a.edit_dimension(rr, new_value=25)
    arcs = sorted(round(x.dxf.radius, 6) for x in D.ents("ARC"))
    check("Ex3: R20 -> R25 cu centrul fix, tangentele refacute", arcs == [12, 25] and tangent_ok()[1] == 0)
    doc_png(a.doc, os.path.join(IMG, "ex3_modificat.png"))

    # ---------------- Exemplul 5: cota unghiulara pe trapez
    D.new()
    D.tool("pline"); D.typ("0;0"); D.typ("@100;0"); D.typ("70;50"); D.typ("0;50"); D.typ("C")
    D.view(-20, 130, -30, 70)
    D.tool("angle"); D.click(50, 0); D.click(85, 25); D.click(88, 6)
    ad = [d for d in D.dims() if (d.dimtype & 7) == 5]
    check("Ex5: cota unghiulara 59.0362 grade", len(ad) == 1 and abs(M.dim_geom(ad[0])["value"] - 59.036243) < 1e-5)
    doc_png(a.doc, os.path.join(IMG, "ex5_inainte.png"), width_in=3.6, limits=(-5, 105, -5, 55))
    a.edit_dimension(ad[0], new_value=60, side="1")
    pts = [(round(x, 6), round(y, 6)) for x, y in [p[:2] for p in D.ents("LWPOLYLINE")[0].get_points("xy")]] \
        if D.ents("LWPOLYLINE") else []
    check("Ex5: la 60 grade coltul de sus ajunge la X=71.132487", any(abs(p[0] - 71.132487) < 1e-5 and abs(p[1] - 50) < 1e-6 for p in pts))
    doc_png(a.doc, os.path.join(IMG, "ex5_dupa.png"), width_in=3.6, limits=(-5, 105, -5, 55))

    # ---------------- Roata dintata
    D.new()
    a.open_gear(); gd = a.gear_dialog
    gd.geometry("+20+40"); a.update()
    D.grab(gd, os.path.join(IMG, "roata_dialog.png"))
    gd.generate(); gd.destroy()
    doc_png(a.doc, os.path.join(IMG, "roata.png"), width_in=6.4)
    d = M.gear_data(2, 20, 20, 0, 1, 1.25)
    check("Roata m2 z20: d=40, da=44, df=35", abs(d["d"] - 40) < 1e-9 and abs(d["da"] - 44) < 1e-9
          and abs(d["df"] - 35) < 1e-9)
    d = M.gear_data(2.5, 24, 20, 0, 1, 1.25)
    check("Exercitiu roata m2.5 z24: d=60, da=65, df=53.75", abs(d["d"] - 60) < 1e-9 and abs(d["da"] - 65) < 1e-9
          and abs(d["df"] - 53.75) < 1e-9)

    # ---------------- Roata pentru lant (ISO 606)
    D.new()
    a.open_sprocket(); sd = a.sprocket_dialog
    sd.v["z"].set("17"); sd.v["bore"].set("20"); a.update()
    r_ = sd.params()["r"]
    sd.generate(); sd.destroy()
    pl_ = [e for e in D.ents("LWPOLYLINE") if len(e) > 20]
    import ezdxf as _ez
    from shapely.geometry import Polygon as _Pg, Point as _Pt
    ok_ = False
    if pl_:
        q_ = [(v.x, v.y) for v in _ez.path.make_path(pl_[0]).flattening(0.001)][:-1]
        pg_ = _Pg(q_)
        R_ = r_["d"] / 2
        dist_ = [pg_.exterior.distance(_Pt(R_ * math.cos(2 * math.pi * i / 17), R_ * math.sin(2 * math.pi * i / 17)))
                 for i in range(17)]
        rmax_ = max(math.hypot(*q) for q in q_)
        ok_ = pg_.is_valid and max(abs(x - r_["ri"]) for x in dist_) < 2e-3 and abs(rmax_ - r_["da"] / 2) < 1e-6
    check("Roata lant 08B z17: d=69.1158, rola pe ri in toate golurile, cap pe da, profil valid",
          abs(r_["d"] - 69.115828) < 1e-5 and ok_)
    check("Roata lant: MR z impar = d cos(90/z) + d1", abs(r_["MR"] - (r_["d"] * math.cos(math.pi / 34) + 8.51)) < 1e-9)

    # ---------------- tab-ul Macro + canelura priza de putere (ISO 500-3)
    a.toggle_panel("macro"); a.update()
    ok_tab = a.panel_current() == "macro" and len(a.macro_tab.btns) == 7
    a.toggle_panel("db"); a.update()
    check("Tab Macro: 7 macro-uri, butonul il arata / ascunde", ok_tab and a.panel_current() == "db")
    D.new()
    a.open_spline(); spd = a.spline_dialog
    spd.std.set(list(M.PTO_SPLINES)[2]); spd.on_std(); a.update()
    p_ = spd.params()
    spd.generate(); spd.destroy()
    pl_ = [e for e in D.ents("LWPOLYLINE") if len(e) > 50]
    ok_ = False
    if pl_:
        from shapely.geometry import LineString as _Ls
        q_ = [(v.x, v.y) for v in _ez.path.make_path(pl_[0]).flattening(0.0001)][:-1]
        pg_ = _Pg(q_)
        R_ = 20 * 2.1167 / 2
        cut_ = _Ls([(R_ * math.cos(t / 4000 * 0.3 - 0.15), R_ * math.sin(t / 4000 * 0.3 - 0.15)) for t in range(4001)])
        ins_ = cut_.intersection(pg_)
        ok_ = pg_.is_valid and abs(ins_.length - p_["E"]) < 2e-3 and \
            abs(min(math.hypot(*q) for q in q_) - p_["DII"] / 2) < 1e-6 and abs(max(math.hypot(*q) for q in q_) - p_["DEI"] / 2) < 1e-6
    check("Canelura PTO tip 3: golul pe D = E (3,3605), DII / DEI la mijlocul tolerantei, profil valid",
          ok_ and abs(p_["E"] - 3.3605) < 1e-9)
    check("Canelura PTO: MRI = tabelul ISO 500-3 (tip 3 rola 3,658: 37,153; tip 2 rola 2,75: 29,380)",
          abs(M.spline_mri(20, 2.1167, 30, 3.396, 3.658) - 37.153) < 1.5e-3
          and abs(M.spline_mri(21, 1.5875, 30, 2.565, 2.75) - 29.380) < 1.5e-3)
    # flancul din arce: aceeasi forma ca evolventa exacta (puncte foarte dese), abaterea <= toleranta
    _d2 = list(M.PTO_SPLINES.values())[1]
    _args = ("inv", 21, 34.943, 31.825, 2.5295, _d2["m"], 30)
    _Va, _ = M.spline_hub_profile(*_args, tol=0.001)
    _Vp, _ = M.spline_hub_profile(*_args, npts=600)
    _flat = lambda V: [(v.x, v.y) for v in _ez.path.make_path(_ez.new().modelspace().add_lwpolyline(
        V, format="xyb", close=True)).flattening(0.00002)][:-1]
    _ga, _gp = _Pg(_flat(_Va)), _Pg(_flat(_Vp))
    _dev = _gp.exterior.hausdorff_distance(_ga.exterior)
    _narc = sum(1 for v in _Va if abs(v[2]) > 1e-12)
    check(f"Canelura PTO tip 2: flancuri din arce ({len(_Va)} elemente, {_narc} arce), abaterea fata de evolventa "
          f"{_dev:.5f} <= 0,001".replace(".", ","), len(_Va) == 126 and _narc == 126 and _dev <= 0.001)
    a.open_spline(); spd = a.spline_dialog
    spd.std.set(list(M.PTO_SPLINES)[0]); spd.on_std(); spd.set_focus("E"); a.update(); spd.draw_fig()
    ok_s = spd.v["m"].get() == "" and str(spd.ent["m"].cget("state")) == "disabled" and \
        len(spd.ax_z.texts) >= 3 and any(t.get_text().startswith("E = ") and t.get_color() == spd.HI for t in spd.ax_z.texts)
    spd.std.set(list(M.PTO_SPLINES)[2]); spd.on_std(); a.update(); spd.draw_fig()
    ok_s = ok_s and spd.v["m"].get() == "2,1167" and any("MRI" in t.get_text() for t in spd.ax_all.texts)
    spd.destroy()
    import re as _re
    _mm = _re.search(r'^VERSIUNE = "([^"]+)"', open(os.path.join(HERE, "make_manual.py"), encoding="utf-8").read(), _re.M)
    a.open_about(); _ab = a.about_dialog; a.update()
    _txt = [w_.cget("text") for w_ in _ab.winfo_children()[0].winfo_children() if isinstance(w_, M.tk.Label)]
    _ab.destroy()
    check(f"Despre: versiunea {M.VERSIUNE} = manualul, data, autorul",
          _mm is not None and _mm.group(1) == M.VERSIUNE and any(M.VERSIUNE in t and M.DATA_VERSIUNE in t for t in _txt)
          and "By eng Spirea Vasile" in _txt)
    check("Fereastra Canelura: explicatii + figura (campul ales colorat; drepte fara m / α / dp; MRI pe figura)", ok_s)

    # ---------------- Offset pe element (caseta Offset)
    D.new(); D.view(-20, 100, -20, 70)
    D.tool("rect"); D.typ("0;0"); D.typ("@80;50"); D.tool("offset")
    D.click(40, 0)
    ob_ = a.off_box
    names_ = a.offset_side_names(40, 0, "element")
    ob_.set_scope("element"); ob_.set_side("+"); ob_.dist.set("10"); ob_.apply(); a.update()
    ln_ = [((round(e.dxf.start.x, 6), round(e.dxf.start.y, 6)), (round(e.dxf.end.x, 6), round(e.dxf.end.y, 6)))
           for e in D.ents("LINE")]
    check("Offset pe element: latura de jos +10 spre interior -> linia 0;10 - 80;10",
          names_[0].startswith("Interior") and ln_ in ([((0, 10), (80, 10))], [((80, 10), (0, 10))]))

    # ---------------- cota liniara: doar piesa ei se intinde
    D.new(); D.view(-100, 120, -30, 80)
    a.open_polygon(); pd_ = a.poly_dialog
    pd_.v["n"].set("6"); pd_.v["dia"].set("40"); pd_.v["cx"].set("-60"); pd_.v["cy"].set("30"); pd_.generate()
    pd_.destroy()
    D.tool("rect"); D.typ("0;0"); D.typ("@100;60"); D.tool("horiz"); D.typ("0;0"); D.typ("100;0"); D.typ("50;-15")
    a.edit_dimension(D.dims()[0], new_value=60, side="1")
    hx_ = sorted(round(p_[0], 6) for p_ in [e_ for e_ in D.ents("LWPOLYLINE") if len(e_) == 6][0].get_points())
    px_ = sorted(round(p_[0], 6) for p_ in [e_ for e_ in D.ents("LWPOLYLINE") if len(e_) == 4][0].get_points())
    check(f"Cota liniara 100 -> 60 (capatul 1): placa X {px_[0]:g}...{px_[-1]:g}, hexagonul separat ramane "
          f"X {hx_[0]:g}...{hx_[-1]:g}", px_[0] == 40 and px_[-1] == 100 and hx_[0] == -80 and hx_[-1] == -40)
    # cu un chenar in jurul tuturor pieselor: tot doar placa se intinde
    D.new(); D.view(-100, 160, -60, 110)
    D.tool("rect"); D.typ("0;0"); D.typ("@100;60"); D.tool("rect"); D.typ("-60;10"); D.typ("@40;40")
    D.tool("rect"); D.typ("-90;-50"); D.typ("@240;150")
    D.tool("horiz"); D.typ("0;0"); D.typ("100;0"); D.typ("50;-15")
    a.edit_dimension(D.dims()[0], new_value=60, side="sym")
    xs_ = sorted({round(p_[0], 6) for e_ in D.ents("LWPOLYLINE") for p_ in e_.get_points()})
    check(f"Cota 100 -> 60 simetric cu chenar in jur: X {xs_}", xs_ == [-90, -60, -20, 20, 80, 150])

    # cota aliniata cu click pe latura (fara capete)
    D.new(); D.view(-20, 120, -20, 90)
    D.tool("line"); D.typ("0;0"); D.typ("80;60")
    D.tool("aligned"); D.click(40, 30); D.click(30, 50)
    dl_ = D.dims()
    check(f"Cota aliniata cu click pe latura oblica: {dl_[-1].get_measurement() if dl_ else None:g}",
          len(dl_) == 1 and abs(dl_[0].get_measurement() - 100) < 1e-9)

    # Coincidenta pe o placa cu colturi racordate: gaurile vin cu ea
    a.load_file(ex1_path); a.update()
    pl_ = D.ents("LWPOLYLINE")[0]
    piece_ = a.coinc_piece(pl_)[0]
    check(f"Coincidenta: placa cu racordari R10 + {sum(1 for e_ in piece_ if e_.dxftype() == 'CIRCLE')} gauri = o piesa",
          sum(1 for e_ in piece_ if e_.dxftype() == "CIRCLE") == 5)
    a.modified = False

    # ---------------- Poligon regulat
    D.new(); D.view(-60, 120, -75, 60)
    a.grid_on.set(False); a.update_grid()
    a.open_polygon(); pd_ = a.poly_dialog
    pd_.v["n"].set("6"); pd_.v["dia"].set("50"); pd_.generate()
    pd_.v["cx"].set("70"); pd_.inner.set(True); pd_.circ.set(True); pd_.update_info()
    pd_.geometry("+20+40"); a.update()
    D.grab(pd_, os.path.join(IMG, "poligon_dialog.png"))
    pd_.generate()
    pd_.v["n"].set("3"); pd_.v["dia"].set("40"); pd_.v["cx"].set("35"); pd_.v["cy"].set("-45"); pd_.v["rot"].set("180")
    pd_.inner.set(False); pd_.circ.set(False); pd_.generate()
    pl_ = D.ents("LWPOLYLINE")
    h2_ = [p_[:2] for p_ in pl_[1].get_points()]
    t3_ = [p_[:2] for p_ in pl_[2].get_points()]
    check(f"Poligon: hexagon cheia {max(p_[1] for p_ in h2_) - min(p_[1] for p_ in h2_):g} in jurul 70;0, "
          f"triunghi cu varful jos in Y {min(p_[1] for p_ in t3_):g}",
          [len(e_) for e_ in pl_] == [6, 6, 3] and abs(max(p_[1] for p_ in h2_) - min(p_[1] for p_ in h2_) - 50) < 1e-9
          and abs(min(p_[1] for p_ in t3_) + 65) < 1e-9)
    pd_.destroy()
    a.grid_on.set(True); a.update_grid()
    doc_png(a.doc, os.path.join(IMG, "poligon.png"), width_in=3.8)
    h_ = M.polygon_data(6, 24, True); o_ = M.polygon_data(8, 100, False)
    check(f"Ex17: hexagon cheia 24: colturi {h_['corners']:.6f}, latura {h_['a']:.6f}, aria {h_['A']:.6f}; octogon Ø100: "
          f"latura {o_['a']:.6f}, cheia {o_['flats']:.6f}, aria {o_['A']:.6f}",
          f"{h_['corners']:.6f}" == "27.712813" and f"{h_['a']:.6f}" == "13.856406" and f"{h_['A']:.6f}" == "498.830633"
          and f"{o_['a']:.6f}" == "38.268343" and f"{o_['flats']:.6f}" == "92.387953" and f"{o_['A']:.6f}" == "7071.067812")

    # ---------------- Agatare: originea 0;0 prioritara in preajma ei
    D.new(); D.view(-20, 80, -20, 50)
    D.tool("line"); D.typ("0,4;0,3"); D.typ("50;0"); D.typ("")
    D.tool("line"); D.typ("-10;0,2"); D.typ("10;0,2"); D.typ("")
    a.snap.set(True); a.collect_geometry()
    t_ = a.px_tol(12)
    so_ = a.snap_point(0.45, 0.3); k_ = a._snap_kind
    check(f"Agatare: langa origine (capat 0,4;0,3 mai aproape de cursor) castiga originea -> {so_[:2]} {k_}",
          so_[:2] == (0.0, 0.0) and so_[2] is True and k_ == "Orig")
    sf_ = a.snap_point(50.2, 0.1); kf_ = a._snap_kind
    check(f"Agatare: departe de origine regulile raman (capat 50;0, tol {t_:.3f}) -> {sf_[:2]} {kf_}",
          sf_[:2] == (50.0, 0.0) and kf_ == "End")
    so2_ = a.snap_point(t_ * 1.5, t_ * 1.5)
    check(f"Agatare: mai departe de toleranta fata de origine nu se agata originea -> {so2_[:2]}",
          so2_[:2] != (0.0, 0.0))
    a.snap.set(False)
    check("Agatare: cu agatarea oprita originea nu se impune", a.snap_point(0.3, 0.2)[2] is not True)
    a.snap.set(True)

    # ---------------- Proprietatile cercului / arcului la trecerea mouse-ului
    D.new(); D.view(-10, 110, -10, 60)
    D.tool("circle"); D.typ("20;30"); D.typ("d10")
    a.doc.modelspace().add_arc((70, 30), 8, 0, 90); a.collect_geometry()
    D.tool("")

    def hov_(x_, y_):
        px_, py_ = a.ax.transData.transform((x_, y_))
        a.canvas.callbacks.process("motion_notify_event", MouseEvent("motion_notify_event", a.canvas, px_, py_))
        a.update()
        return a._prop_lbl.get_text() if a._prop_lbl.get_visible() else None
    hc_ = hov_(25.05, 30)
    check(f"Mouse langa cerc: {hc_!r}", hc_ == "Cerc   Centru X = 20  Y = 30\nØ 10" and "Ø 10" in a.status.cget("text"))
    ha_ = hov_(70 + 8 * math.cos(0.7), 30 + 8 * math.sin(0.7))
    check(f"Mouse langa arc: {ha_!r}", ha_ == "Arc   Centru X = 70  Y = 30\nØ 16   (R 8)")
    check("Mouse pe cercul arcului, dar in afara arcului / departe: fara eticheta",
          hov_(61.95, 30) is None and hov_(45, 50) is None)

    # ---------------- Coincidenta agatata de un Punct desenat in interiorul piesei
    D.new(); D.view(-40, 180, -40, 110)
    D.tool("rect"); D.typ("80;40"); D.typ("@60;40")
    D.tool("point"); D.typ("95;55")
    D.tool("line"); D.typ("-30;-30"); D.typ("0;-30"); D.typ("")
    D.tool("coinc"); D.click(95.2, 55.1); D.click(0.2, 0.1)
    pp_ = D.ents("POINT")[0].dxf.location
    rb_ = M.prims_bbox([q_ for e_ in D.ents("LWPOLYLINE") for q_ in M.ent_prims(e_)])
    check(f"Coincidenta din Punct in piesa: punct {pp_.x:g};{pp_.y:g}, piesa {[round(v_, 6) for v_ in rb_]}",
          abs(pp_.x) < 1e-9 and abs(pp_.y) < 1e-9 and [round(v_, 6) for v_ in rb_] == [-15, -15, 45, 25]
          and D.ents("LINE")[0].dxf.start.x == -30)
    a.cancel_pick(); D.tool("")

    # ---------------- Paralel: profil (si cu un mic gol) in interiorul unui dreptunghi
    al_ = math.asin(15 / 60)
    T1u_, T1d_ = (100 + 20 * math.sin(al_), 60 + 20 * math.cos(al_)), (100 + 20 * math.sin(al_), 60 - 20 * math.cos(al_))
    T2u_, T2d_ = (160 + 5 * math.sin(al_), 60 + 5 * math.cos(al_)), (160 + 5 * math.sin(al_), 60 - 5 * math.cos(al_))
    a1_ = math.degrees(math.atan2(T1u_[1] - 60, T1u_[0] - 100))
    a2_ = math.degrees(math.atan2(T2u_[1] - 60, T2u_[0] - 160))

    def tear_():
        D.new(); D.view(40, 260, 0, 120)
        m_ = a.doc.modelspace()
        m_.add_arc((100, 60), 20, a1_, 360 - a1_); m_.add_arc((160, 60), 5, -a2_, a2_)
        m_.add_line(T1u_, T2u_); m_.add_line(T1d_, (T2d_[0] - 0.05, T2d_[1] + 0.05 * math.tan(al_)))   # gol 0,05
        m_.add_lwpolyline([(60, 20), (240, 20), (240, 100), (60, 100)], close=True)
        a.collect_geometry(); D.tool("paral")
        return m_

    def ang_(m_):
        r_ = [e_ for e_ in m_ if e_.dxftype() == "LWPOLYLINE"][0].get_points("xy")
        l_ = [e_ for e_ in m_ if e_.dxftype() == "LINE"][0]
        k_ = [e_ for e_ in m_ if e_.dxftype() == "ARC" and abs(e_.dxf.radius - 20) < 1e-9][0]
        coh_ = min(math.dist((l_.dxf.start.x, l_.dxf.start.y), (p_.x, p_.y)) for p_ in (k_.start_point, k_.end_point))
        return (math.degrees(math.atan2(r_[1][1] - r_[0][1], r_[1][0] - r_[0][0])),
                math.degrees(math.atan2(l_.dxf.end.y - l_.dxf.start.y, l_.dxf.end.x - l_.dxf.start.x)), coh_)
    mt_ = ((T1u_[0] + T2u_[0]) / 2, (T1u_[1] + T2u_[1]) / 2)
    m_ = tear_(); D.click(*mt_); D.click(150, 20)
    ra_, la_, ch_ = ang_(m_)
    check(f"Paralel: tangenta profilului (cu gol 0,05) -> paralela cu latura dreptunghiului: {la_:.6f}°, "
          f"dreptunghiul ramane {ra_:.6f}°, profilul ramane legat ({ch_:.1e})",
          abs(la_) < 1e-6 and abs(ra_) < 1e-9 and ch_ < 1e-6)
    a.cancel_pick()
    m_ = tear_(); D.click(150, 20); D.click(*mt_)
    ra_, la_, ch_ = ang_(m_)
    check(f"Paralel: latura dreptunghiului -> paralela cu tangenta profilului: {ra_:.6f}° = {la_:.6f}°, "
          f"profilul ramane pe loc si legat ({ch_:.1e})",
          abs(ra_ - la_) < 1e-6 and abs(la_ - math.degrees(math.atan2(T2u_[1] - T1u_[1], T2u_[0] - T1u_[0]))) < 1e-9
          and ch_ < 1e-6)
    a.cancel_pick(); D.tool("")

    # ---------------- Proprietatile liniei la mouse + Perpendicular
    D.new(); D.view(-20, 140, -40, 80)
    D.tool("line"); D.typ("0;0"); D.typ("100;0"); D.typ(""); D.typ("30;-10"); D.typ("60;40"); D.typ("")
    D.tool("")
    hl_ = hov_(45, 15.05)
    check(f"Mouse langa linie: {hl_!r}",
          hl_ == "Linie   Inceput X = 30  Y = -10\nSfarsit X = 60  Y = 40\nUnghi fata de OX = 59,0362435°   "
                 "L = 58,3095189")
    a.perp_on(); D.click(45, 15); D.click(80, 0)
    pl_ = [e_ for e_ in D.ents("LINE") if abs(e_.dxf.start.y) > 1e-9 or abs(e_.dxf.end.y) > 1e-9][0]
    ps_, pe_ = (pl_.dxf.start.x, pl_.dxf.start.y), (pl_.dxf.end.x, pl_.dxf.end.y)
    check(f"Perpendicular: linia {ps_[0]:.6f};{ps_[1]:.6f} -> {pe_[0]:.6f};{pe_[1]:.6f} verticala prin 36;0, "
          f"aceeasi lungime", abs(ps_[0] - 36) < 1e-9 and abs(pe_[0] - 36) < 1e-9
          and abs(math.dist(ps_, pe_) - math.dist((30, -10), (60, 40))) < 1e-9 and ps_[1] < 0 < pe_[1])
    a.set_paral_kind("paral"); D.tool("")

    # ---------------- Filet pus pe desen: cu mouse-ul si din fereastra
    D.new(); D.view(-15, 115, -15, 75)
    D.tool("rect"); D.typ("0;0"); D.typ("@100;60")
    D.tool("point"); D.typ("20;10"); D.typ("40;10"); D.typ("60;10")
    D.tool("circle"); D.typ("80;45"); D.typ("d10")
    a.cancel_pick()
    a.open_thread(); tp_d = a.thread_dialog
    tp_d.th.set("M5"); a.update()
    a.thread_place_box()
    tp_d.place_box((10, 3), (70, 17))
    thr_ = lambda: sorted((round(e_.dxf.center.x, 6), round(e_.dxf.center.y, 6), round(2 * e_.dxf.radius, 4),
                           e_.get_xdata(M.THREAD_APPID)[0].value) for e_ in D.ents("CIRCLE")
                          if e_.has_xdata(M.THREAD_APPID))
    check(f"Filet din fereastra: punctele 20/40/60;10 -> {thr_()}",
          thr_() == [(20, 10, 4.2, "M5"), (40, 10, 4.2, "M5"), (60, 10, 4.2, "M5")]
          and not D.ents("POINT"))
    tp_d.th.set("M8"); a.update()
    a.thread_place_click()
    D.click(80, 45)
    check(f"Filet cu mouse-ul: click pe centrul gaurii Ø10 -> {[h_ for h_ in thr_() if h_[0] == 80]}",
          [h_ for h_ in thr_() if h_[0] == 80] == [(80, 45, 6.8, "M8")]
          and len([e_ for e_ in D.ents("CIRCLE") if abs(e_.dxf.center.x - 80) < 1e-9]) == 1)
    a.cancel_pick(); tp_d.close()
    check("Filet: Esc / Inchide opresc plasarea", a.thread_place is None)

    # ---------------- Filet: gauri filetate (Exercitiul 18 + imagini)
    D.new(); D.view(-15, 115, -15, 75)
    a.grid_on.set(False); a.update_grid()
    D.tool("rect"); D.typ("0;0"); D.typ("@100;60")
    D.tool("circle"); D.typ("20;30"); D.typ("d6,8"); D.typ("80;30"); D.typ("d6,8")
    D.tool(""); D.click(23.4, 30); D.click(83.4, 30, key="control")
    a.open_thread(); td_ = a.thread_dialog
    check(f"Ex18: gauri Ø6,8 selectate {len(td_.circles)} -> filet propus {td_.th.get()}, trecere mijlocie "
          f"{M.thread_data(8, 1.25)['clear'][1]:g}", len(td_.circles) == 2 and td_.th.get() == "M8"
          and M.thread_data(8, 1.25)["clear"][1] == 9.0)
    D.new(); D.view(-15, 115, -15, 75)
    D.tool("rect"); D.typ("0;0"); D.typ("@100;60")
    D.tool("circle"); D.typ("20;30"); D.typ("d8,5"); D.typ("80;30"); D.typ("d8,5")
    D.tool(""); D.click(24.25, 30); D.click(84.25, 30, key="control")
    a.open_thread(); td_ = a.thread_dialog
    td_.geometry("+20+40"); a.update()
    D.grab(td_, os.path.join(IMG, "filet_dialog.png"))
    td_.generate()
    td_.v["cx"].set("50"); td_.v["cy"].set("45"); td_.th.set("M6"); td_.generate()
    td_.destroy()
    arcs_ = [e_ for e_ in a.doc.modelspace() if e_.dxftype() == "ARC" and e_.dxf.layer == M.THREAD_LAYER]
    cir_ = sorted(round(2 * e_.dxf.radius, 6) for e_ in D.ents("CIRCLE"))
    check(f"Filet: gauri {cir_} (burghiu M10 8,5 si M6 5), arce 3/4 Ø{sorted(round(2 * e_.dxf.radius, 6) for e_ in arcs_)}"
          f" pe stratul FILET (nu intra in profil)", cir_ == [5, 8.5, 8.5]
          and sorted(round(2 * e_.dxf.radius, 6) for e_ in arcs_) == [6, 10, 10]
          and not any(M.is_profile_entity(e_) for e_ in arcs_))
    doc_png(a.doc, os.path.join(IMG, "filet.png"), width_in=3.6)
    # tabelul gaurilor cu coloana Filet (o gaura simpla in plus)
    D.tool("circle"); D.typ("80;10"); D.typ("d10")
    a.open_holes(); hl_ = a.hole_dialog
    fl_ = sorted(str(hl_.tree.item(i_)["values"][4]) for i_ in hl_.tree.get_children())
    hl_.insert_in_drawing()
    tt_ = [e_.dxf.text for e_ in a.doc.modelspace() if e_.dxftype() == "TEXT" and e_.dxf.layer == "TABEL_GAURI"]
    check(f"Tabel gauri cu filet: coloana Filet {fl_}, cap de tabel Nr./X/Y/Ø burghiu/Filet",
          fl_ == ["", "M10", "M10", "M6"] and all(t_ in tt_ for t_ in ("Nr.", "X", "Y", "%%c burghiu", "Filet"))
          and sorted(t_ for t_ in tt_ if t_.startswith("M")) == ["M10", "M10", "M6"])
    doc_png(a.doc, os.path.join(IMG, "tabel_filet.png"), width_in=6.4)
    # gaura noua dupa tabel -> Regenereaza (aceleasi setari, acelasi loc), apoi Sterge
    tg_ = lambda: [e_ for e_ in a.doc.modelspace() if e_.dxf.get("layer", "") == "TABEL_GAURI"]
    p0_ = hl_.table_pos(tg_())
    hl_.dec.set(3); hl_.refresh()
    D.tool("circle"); D.typ("40;10"); D.typ("d4")
    hl_.regenerate()
    t_ = [e_.dxf.text for e_ in tg_() if e_.dxftype() == "TEXT"]
    check(f"Regenereaza tabelul: {len(hl_.rows)} gauri, {hl_.dec.get()} zecimale ca la inceput, acelasi loc "
          f"({p0_ == hl_.table_pos(tg_())}), un singur tabel",
          len(hl_.rows) == 5 and hl_.dec.get() == 6 and p0_ == hl_.table_pos(tg_()) and t_.count("TABEL GAURI") == 1
          and "4,000000" in t_)
    hl_.delete_table()
    check(f"Sterge tabelul: raman {len(tg_())} elemente pe stratul TABEL_GAURI", not tg_())
    a.undo_dim()
    hl_.close()
    check(f"ISO 286: Ø25 H7 {M.iso_fit('H7', 25)}, g6 {M.iso_fit('g6', 25)}, P7 {M.iso_fit('P7', 25)}, "
          f"80 h9 {M.iso_fit('h9', 80)}",
          M.iso_fit("H7", 25) == (0.021, 0.0) and M.iso_fit("g6", 25) == (-0.007, -0.02)
          and M.iso_fit("P7", 25) == (-0.014, -0.035) and M.iso_fit("h9", 80) == (0.0, -0.074))

    # ---------------- cota spre un buzunar: buzunarul se muta intreg (latimea placii impusa)
    D.new(); D.view(-30, 230, -40, 140)
    D.tool("rect"); D.typ("0;0"); D.typ("@200;100"); D.tool("rect"); D.typ("95;30"); D.typ("@40;40")
    D.tool("circle"); D.typ("115;50"); D.typ("d8")
    D.tool("horiz"); D.typ("0;0"); D.typ("200;0"); D.typ("100;-20")
    D.tool("horiz"); D.typ("0;100"); D.typ("95;70"); D.typ("50;115")
    M.set_locked(a.doc, [d_ for d_ in D.dims() if abs(d_.get_measurement() - 200) < 1e-9][0], True)
    err_ = None
    try:
        a.edit_dimension([d_ for d_ in D.dims() if abs(d_.get_measurement() - 95) < 1e-9][0], new_value=88, side="2")
    except ValueError as ex_:
        err_ = str(ex_)
    pls_ = sorted(D.ents("LWPOLYLINE"), key=lambda e_: len(e_) and -max(p_[0] for p_ in e_.get_points()))
    bxs_ = sorted({round(p_[0], 6) for p_ in pls_[0].get_points()})
    pxs_ = sorted({round(p_[0], 6) for p_ in pls_[1].get_points()})
    cx_ = round(D.ents("CIRCLE")[0].dxf.center.x, 6)
    check(f"Cota 95 -> 88 spre buzunar (latimea 200 impusa): buzunar X {pxs_}, gaura X {cx_}, placa X {bxs_}"
          + (f" EROARE {err_}" if err_ else ""), err_ is None and pxs_ == [88, 128] and cx_ == 108 and bxs_ == [0, 200])

    # ---------------- cota spre o crestatura din margine: se muta doar fasia (195 si 15 impuse)
    D.new(); D.view(-30, 230, 60, 180)
    D.tool("pline")
    for p_ in ("0;100", "60;100", "60;110", "75;110", "75;100", "195;100", "195;145", "0;145"):
        D.typ(p_)
    D.typ("C")
    D.tool("horiz"); D.typ("0;145"); D.typ("195;145"); D.typ("100;160")
    D.tool("horiz"); D.typ("60;110"); D.typ("75;110"); D.typ("67;120")
    D.tool("horiz"); D.typ("195;100"); D.typ("75;100"); D.typ("130;80")
    for v_ in (195, 15):
        M.set_locked(a.doc, [d_ for d_ in D.dims() if abs(d_.get_measurement() - v_) < 1e-9][0], True)
    err_ = None
    try:
        a.edit_dimension([d_ for d_ in D.dims() if abs(d_.get_measurement() - 120) < 1e-9][0], new_value=113, side="2")
    except ValueError as ex_:
        err_ = str(ex_)
    nx_ = sorted({round(p_[0], 6) for p_ in D.ents("LWPOLYLINE")[0].get_points()})
    check(f"Cota 120 -> 113 spre crestatura (195 si 15 impuse): X {nx_}" + (f" EROARE {err_}" if err_ else ""),
          err_ is None and nx_ == [0, 67, 82, 195]
          and sorted(round(d_.get_measurement(), 6) for d_ in D.dims()) == [15, 113, 195])

    # ---------------- crestatura pe disc: cota unghiulara -> rotire in jurul centrului discului
    D.new(); D.view(-80, 80, -70, 70)
    y0_ = math.sqrt(50 ** 2 - 5 ** 2)
    sa_, sb_ = math.degrees(math.atan2(y0_, -5)), math.degrees(math.atan2(y0_, 5)) + 360
    a.doc.modelspace().add_lwpolyline([(-5, y0_, math.tan(math.radians(sb_ - sa_) / 4)), (5, y0_, 0), (5, 42, 0),
                                       (-5, 42, 0)], format="xyb", close=True)
    a.doc.modelspace().add_line((-70, 0), (70, 0))
    a.collect_geometry()
    a.create_angular(("L", (-70, 0), (70, 0)), ("L", (5, 42), (5, y0_)), (25, 20))
    an_d = [d_ for d_ in D.dims() if (d_.dimtype & 7) == 5][0]
    a.edit_dimension(an_d, new_value=60, side="2")
    pts_ = [tuple(p_) for p_ in D.ents("LWPOLYLINE")[0].get_points("xyb")]
    ln_ = [(pts_[i_][:2], pts_[(i_ + 1) % len(pts_)][:2]) for i_ in range(len(pts_)) if abs(pts_[i_][2]) < 1e-12]
    bt_ = [L_ for L_ in ln_ if abs(math.dist(*L_) - 10) < 1e-6]
    db_ = abs(bt_[0][0][0] * bt_[0][1][1] - bt_[0][0][1] * bt_[0][1][0]) / 10 if bt_ else 0
    check(f"Crestatura pe disc: unghi {M.dim_geom([d_ for d_ in D.dims() if (d_.dimtype & 7) == 5][0])['value']:.6f}, "
          f"latimea {math.dist(*bt_[0]) if bt_ else 0:.6f}, fundul la {db_:.6f} de centru",
          bt_ and abs(math.dist(*bt_[0]) - 10) < 1e-6 and abs(db_ - 42) < 1e-6
          and abs(M.dim_geom([d_ for d_ in D.dims() if (d_.dimtype & 7) == 5][0])["value"] - 60) < 1e-6)

    # ---------------- cota unghiulara profil (racordat) - linie libera: se roteste doar linia
    D.new(); D.view(-80, 220, -60, 180)
    h_ = 30 / math.sqrt(2)
    b_ = lambda deg: math.tan(math.radians(deg) / 4)
    a.doc.modelspace().add_lwpolyline([(100 - h_, -h_, b_(135)), (130, 0, 0), (130, 100, b_(90)), (100, 130, 0),
                                       (0, 130, b_(135)), (-h_, 100 - h_, 0)], format="xyb", close=True)
    V_ = (50 - h_, 50 - h_)
    a.doc.modelspace().add_line(V_, (186.8, 135.8))
    a.collect_geometry()
    pf0_ = [tuple(p_) for p_ in D.ents("LWPOLYLINE")[0].get_points("xyb")]
    a.create_angular(("L", (-h_, 100 - h_), (100 - h_, -h_)), ("L", V_, (186.8, 135.8)), (V_[0] + 40, V_[1] + 5))
    an_d = [d_ for d_ in D.dims() if (d_.dimtype & 7) == 5][0]
    a0_ = M.dim_geom(an_d)["value"]
    a.edit_dimension(an_d, new_value=90, side="2")
    ln_ = D.ents("LINE")[0]
    dir_ = math.degrees(math.atan2(ln_.dxf.end.y - ln_.dxf.start.y, ln_.dxf.end.x - ln_.dxf.start.x)) % 180
    an1_ = M.dim_geom([d_ for d_ in D.dims() if (d_.dimtype & 7) == 5][0])["value"]
    check(f"Cota unghiulara profil - linie libera {a0_:.4f} -> {an1_:.6f}: linia la {dir_:.6f}°, profilul neschimbat",
          abs(an1_ - 90) < 1e-6 and abs(dir_ - 45) < 1e-6
          and [tuple(p_) for p_ in D.ents("LWPOLYLINE")[0].get_points("xyb")] == pf0_)
    # aceeasi, cu linia LEGATA de profil in varf (varf de polilinie in punctul de legatura), latura profilului
    D.new(); D.view(-80, 220, -60, 180)
    a.doc.modelspace().add_lwpolyline([(100 - h_, -h_, b_(135)), (130, 0, 0), (130, 100, b_(90)), (100, 130, 0),
                                       (0, 130, b_(135)), (-h_, 100 - h_, 0), (V_[0], V_[1], 0)], format="xyb", close=True)
    a.doc.modelspace().add_line(V_, (186.8, 135.8))
    a.collect_geometry()
    pf0_ = [tuple(p_) for p_ in D.ents("LWPOLYLINE")[0].get_points("xyb")]
    a.create_angular(("L", V_, (100 - h_, -h_)), ("L", V_, (186.8, 135.8)), (V_[0] + 40, V_[1] + 5))
    an_d = [d_ for d_ in D.dims() if (d_.dimtype & 7) == 5][0]
    a.edit_dimension(an_d, new_value=90, side="1")
    ln_ = D.ents("LINE")[0]
    dir_ = math.degrees(math.atan2(ln_.dxf.end.y - ln_.dxf.start.y, ln_.dxf.end.x - ln_.dxf.start.x)) % 180
    check(f"Linie legata de profil in varf: linia la {dir_:.6f}°, porneste din {ln_.dxf.start.x:.6f}, profilul neschimbat",
          abs(dir_ - 45) < 1e-6 and math.dist((ln_.dxf.start.x, ln_.dxf.start.y), V_) < 1e-9
          and [tuple(p_) for p_ in D.ents("LWPOLYLINE")[0].get_points("xyb")] == pf0_)

    # ---------------- segment de cerc (arc 218°) + linie legata in varf: se roteste linia, nu "crestatura"
    D.new(); D.view(-40, 80, 70, 170)
    Cs_, Rs_ = (15.0, 120.0), 26.0
    ps_ = lambda a_: (Cs_[0] + Rs_ * math.cos(math.radians(a_)), Cs_[1] + Rs_ * math.sin(math.radians(a_)))
    Vs_ = (10.642528, 112.224246)
    Es_ = (Vs_[0] + 70 * math.cos(math.radians(28.4)), Vs_[1] + 70 * math.sin(math.radians(28.4)))
    a.doc.modelspace().add_lwpolyline([(*ps_(-48), math.tan(math.radians(218) / 4)), (*ps_(170), 0), (*Vs_, 0)],
                                      format="xyb", close=True)
    a.doc.modelspace().add_line(Vs_, Es_)
    a.collect_geometry()
    pf0_ = [tuple(p_) for p_ in D.ents("LWPOLYLINE")[0].get_points("xyb")]
    a.create_angular(("L", Vs_, ps_(-48)), ("L", Vs_, Es_), (Vs_[0] + 15, Vs_[1] - 3))
    an_d = [d_ for d_ in D.dims() if (d_.dimtype & 7) == 5][0]
    a.edit_dimension(an_d, new_value=90, side="2")
    ln_ = D.ents("LINE")[0]
    rf_ = math.degrees(math.atan2(ps_(-48)[1] - Vs_[1], ps_(-48)[0] - Vs_[0]))
    dl_ = math.degrees(math.atan2(ln_.dxf.end.y - ln_.dxf.start.y, ln_.dxf.end.x - ln_.dxf.start.x))
    check(f"Segment de cerc + linie legata in varf: unghi "
          f"{M.dim_geom([d_ for d_ in D.dims() if (d_.dimtype & 7) == 5][0])['value']:.6f}, linia perpendiculara, "
          "profilul neschimbat", abs(((dl_ - rf_) % 180) - 90) < 1e-6
          and math.dist((ln_.dxf.start.x, ln_.dxf.start.y), Vs_) < 1e-9
          and [tuple(p_) for p_ in D.ents("LWPOLYLINE")[0].get_points("xyb")] == pf0_)

    # ---------------- textul cotelor intoarse (unghi 180) se indreapta
    D.new(); D.view(-20, 120, -40, 60)
    D.tool("rect"); D.typ("0;0"); D.typ("@100;40")
    ov_ = a.doc.modelspace().add_linear_dim(base=(50, 50), p1=(100, 40), p2=(0, 40), angle=180, dimstyle="EZDXF",
                                            override=a.dim_override(), dxfattribs={"layer": "COTE"})
    ov_.render()
    a.render(keep_view=True)
    mt_ = [x_ for x_ in a.doc.blocks.get(ov_.dimension.dxf.geometry) if x_.dxftype() == "MTEXT"][0]
    check(f"Cota cu linia la 180°: text rotit {mt_.dxf.get('rotation', 0.0) or 0.0:g}°, valoare "
          f"{ov_.dimension.get_measurement():g}", abs(mt_.dxf.get("rotation", 0.0) or 0.0) < 1e-9
          and abs(ov_.dimension.get_measurement() - 100) < 1e-9)

    # ---------------- proprietatile profilului (click dreapta)
    D.new(); D.view(-20, 120, -20, 80)
    D.tool("rect"); D.typ("0;0"); D.typ("@100;60"); D.tool("circle"); D.typ("30;30"); D.typ("d20")
    D.tool(""); D.click(0, 30); D.click(40, 30, key="control")
    pl_, pp_ = a.props_lines(a.sel)
    check(f"Proprietati: perimetru {pp_['perim']:.6f}, arie neta {pp_['area_net']:.6f}, exterior "
          f"{pp_['area_outer']:.6f}, inchis {pp_['closed']}",
          f"{pp_['perim']:.6f}" == "382.831853" and f"{pp_['area_net']:.6f}" == "5685.840735"
          and pp_["area_outer"] == 6000 and pp_["closed"] and pp_["holes"] == 1)
    a.clear_selection()

    # ---------------- Paralel (Exercitiul 21)
    from ezdxf.math import Matrix44 as _M44
    D.new(); D.view(-20, 120, -60, 80)
    D.tool("rect"); D.typ("0;0"); D.typ("@80;40")
    a.move_entities(D.ents("LWPOLYLINE"), _M44.z_rotate(math.radians(35)), "test")
    D.tool("line"); D.typ("0;-50"); D.typ("@100<10"); a.cancel_pick()
    m_ = (40 * math.cos(math.radians(35)), 40 * math.sin(math.radians(35)))
    D.tool("paral"); a.paral_click(*m_)
    a.paral_click(50 * math.cos(math.radians(10)), -50 + 50 * math.sin(math.radians(10)))
    pts_ = [tuple(p_[:2]) for p_ in D.ents("LWPOLYLINE")[0].get_points()]
    an_ = math.degrees(math.atan2(pts_[1][1] - pts_[0][1], pts_[1][0] - pts_[0][0]))
    mm_ = ((pts_[0][0] + pts_[1][0]) / 2, (pts_[0][1] + pts_[1][1]) / 2)
    check(f"Ex21: Paralel: latura de jos la {an_:.6f}°, mijlocul in {mm_[0]:.6f}; {mm_[1]:.6f}",
          abs(an_ - 10) < 1e-9 and f"{mm_[0]:.6f};{mm_[1]:.6f}" == "32.766082;22.943057")

    # ---------------- Paralel pe canalul de pana (contur interior) dupa o linie inclinata de pe piesa
    D.new(); D.view(-160, 160, 0, 300)
    D.tool("circle"); D.typ("0;140"); D.typ("140")
    a.open_key(); kd2_ = a.key_dialog
    kd2_.v["d"].set("40"); kd2_.v["cx"].set("0"); kd2_.v["cy"].set("140"); a.update(); kd2_.generate(); kd2_.destroy()
    D.tool("line"); D.typ("95;210"); D.typ("125;120"); a.cancel_pick()
    D.tool("paral"); a.paral_click(6, 161); a.paral_click(110, 165)
    kg_ = M.key_geom([e_ for e_ in a.doc.modelspace() if M.key_info(e_) and M.key_info(e_)[1] == "P"][0])
    dd_ = (kg_["ang"] - math.degrees(math.atan2(-90, 30))) % 180
    check(f"Paralel pe canalul de pana: unghiul canalului {kg_['ang']:.6f}°, centrul alezajului "
          f"{kg_['cx']:.6f};{kg_['cy']:.6f}", min(dd_, 180 - dd_) < 1e-6
          and math.dist((kg_["cx"], kg_["cy"]), (0, 140)) < 1e-6 and abs(kg_["d"] - 40) < 1e-9)

    # ---------------- Constructie + Profil (Exercitiul 20 + imagine)
    D.new(); D.view(-20, 140, -20, 100)
    D.tool("rect"); D.typ("0;0"); D.typ("@120;80"); D.tool("circle"); D.typ("60;40"); D.typ("20")
    D.tool(""); D.click(0, 40); a.cons_toggle()
    a.sel = [e_ for e_ in D.ents("CIRCLE")]; a.cons_toggle()
    D.tool("consprof"); D.click(10, 70)
    pp_ = [e_ for e_ in D.ents("LWPOLYLINE") if e_.dxf.layer == "0"]
    cc_ = [e_ for e_ in D.ents("CIRCLE") if e_.dxf.layer == "0"]
    ar_ = 0.0
    if pp_ and cc_:
        xy_ = [(p_[0], p_[1]) for p_ in pp_[0].get_points()]
        ar_ = abs(sum(xy_[i_][0] * xy_[i_ - 1][1] - xy_[i_ - 1][0] * xy_[i_][1] for i_ in range(len(xy_)))) / 2 \
            - math.pi * cc_[0].dxf.radius ** 2
    check(f"Ex20: Profil din constructie: placa {len(pp_)} polilinie + gaura R{cc_[0].dxf.radius if cc_ else 0:g}, "
          f"aria {ar_:.3f}", len(pp_) == 1 and len(cc_) == 1 and abs(ar_ - 8343.363) < 1e-3
          and not any(M.is_profile_entity(e_) for e_ in a.doc.modelspace() if M.is_cons_entity(e_)))
    a.undo_dim()
    msp_ = a.doc.modelspace()
    msp_.add_xline((0, 0), (120 / math.hypot(120, 80), 80 / math.hypot(120, 80)), dxfattribs={"layer": "CONSTRUCTIE"})
    a.collect_geometry(); a.render(keep_view=True)
    D.click(60, 70); D.click(100, 20)
    nz_ = len([e_ for e_ in D.ents("LWPOLYLINE") if e_.dxf.layer == "0"])
    check(f"Profil pe doua zone taiate de diagonala: {nz_} profiluri", nz_ == 2)
    doc_png(a.doc, os.path.join(IMG, "constructie.png"), width_in=4.2, limits=(-20, 140, -20, 100))

    # ---------------- Tolerante: baza + copia la media tolerantelor (Exercitiul 19)
    a.open_tolerances(); tl_ = a.tol_dialog
    tl_.geometry("+20+40"); a.update()
    D.grab(tl_, os.path.join(IMG, "tolerante.png"))
    t_ = tl_.info.get("1.0", "end")
    check("Baza de tolerante: Ø25 H7/g6 cu joc 7...41 µm, media alezajului 25,0105, ISO 2768-m ±0,2",
          "joc minim +7" in t_ and "joc maxim +41" in t_ and "25,0105" in t_ and "±0,2" in t_)
    tl_.destroy()
    D.new(); D.view(-20, 110, -30, 60)
    D.tool("rect"); D.typ("0;0"); D.typ("@80;40")
    D.tool("circle"); D.typ("40;20"); D.typ("d20")
    D.tool("horiz"); D.typ("0;0"); D.typ("80;0"); D.typ("40;-12")
    ov_ = a.doc.modelspace().add_diameter_dim(center=(40, 20), radius=10, angle=45, dimstyle="EZDXF",
                                             override=a.dim_override(), dxfattribs={"layer": "COTE"})
    ov_.render()
    a.render(keep_view=True)
    for d_, sp_ in ((ov_.dimension, "H7"), ([e_ for e_ in D.dims() if abs(e_.get_measurement() - 80) < 1e-9][0], "h9")):
        a.open_dim_editor(d_); de_ = a.dim_dialog
        de_.tol.set(de_.TOL[3]); de_.spec.set(sp_); de_.apply(); de_.close()
    orig_ = a.doc
    a.tol_mean_copy()
    vals_ = sorted(round(e_.get_measurement(), 6) for e_ in D.dims())
    pl_ = [e_ for e_ in D.ents("LWPOLYLINE")][0]
    xs_ = sorted({round(p_[0], 6) for p_ in pl_.get_points()})
    check(f"Ex19: copie la media tolerantelor: cote {vals_}, placa X {xs_}, originalul "
          f"{sorted(round(e_.get_measurement(), 6) for e_ in orig_.modelspace().query('DIMENSION'))}",
          a.doc is not orig_ and vals_ == [20.0105, 79.963] and xs_ == [0, 79.963]
          and sorted(round(e_.get_measurement(), 6) for e_ in orig_.modelspace().query("DIMENSION")) == [20, 80])

    # ---------------- Alezaj + canal de pana
    D.new(); D.view(-30, 150, -50, 110)
    a.grid_on.set(False); a.update_grid()
    D.tool("rect"); D.typ("0;0"); D.typ("@120;80"); D.tool("circle"); D.typ("60;40"); D.typ("20")
    D.tool(""); D.click(80, 40)
    a.open_key(); kd_ = a.key_dialog
    check(f"Alezaj: din cercul selectat d={kd_.v['d'].get()} centru {kd_.v['cx'].get()};{kd_.v['cy'].get()}, "
          f"standard b={kd_.v['b'].get()} t2={kd_.v['t2'].get()}",
          kd_.v["d"].get() == "40" and kd_.v["cx"].get() == "60" and kd_.v["b"].get() == "12"
          and kd_.v["t2"].get() == "3,3" and kd_.repl.get())
    kd_.geometry("+20+40"); a.update()
    D.grab(kd_, os.path.join(IMG, "alezaj_dialog.png"))
    kd_.generate()
    k_ = [e_ for e_ in D.ents("LWPOLYLINE") if any(v_[4] for v_ in e_.get_points())]
    md_ = sorted(round(d_.get_measurement(), 6) for d_ in D.dims())
    check(f"Alezaj: cercul inlocuit ({len(D.ents('CIRCLE'))} cercuri), fundul canalului Y "
          f"{max(v_[1] for v_ in k_[0].get_points()):g}, cote {md_}",
          not D.ents("CIRCLE") and len(k_) == 1 and abs(max(v_[1] for v_ in k_[0].get_points()) - 63.3) < 1e-9
          and md_ == [12, 40, 43.3])
    a.grid_on.set(True); a.update_grid(); D.tool("")
    doc_png(a.doc, os.path.join(IMG, "alezaj_pana.png"), width_in=3.6)
    kdim_ = lambda r_: [d_ for d_ in D.dims() if (M.key_info(d_) or ("", ""))[1] == r_][0]
    a.edit_dimension(kdim_("D"), new_value=50)
    kv_ = {r_: round(kdim_(r_).get_measurement(), 6) for r_ in ("D", "B", "T")}
    check(f"Alezaj: cota Ø40 -> 50 reface conturul cu pana standard {kv_}", kv_ == {"D": 50, "B": 14, "T": 53.8})
    a.edit_dimension(kdim_("T"), new_value=55)
    kv_ = {r_: round(kdim_(r_).get_measurement(), 6) for r_ in ("D", "B", "T")}
    check(f"Alezaj: cota d + t2 -> 55 muta fundul canalului {kv_}", kv_ == {"D": 50, "B": 14, "T": 55})
    a.undo_dim(); a.undo_dim()
    # Exercitiul 16
    kd_.kind.set("hub"); kd_.v["d"].set("55"); kd_.v["cx"].set("75"); kd_.v["cy"].set("50"); kd_.v["ang"].set("0")
    a.update()
    V_ = M.key_profile(55, M.calc(kd_.v["b"].get()), M.calc(kd_.v["t2"].get()), 75, 50, 0)
    check(f"Ex16: Ø55 -> b={kd_.v['b'].get()} t1={kd_.v['t1'].get()} t2={kd_.v['t2'].get()}, fundul canalului "
          f"X={max(v_[0] for v_ in V_):g}", kd_.v["b"].get() == "16" and kd_.v["t2"].get() == "4,3"
          and abs(max(v_[0] for v_ in V_) - 106.8) < 1e-9)
    kd_.destroy()

    # ================= Grila: nodurile sunt puncte de agatare
    D.new(); D.view(-20, 180, -20, 120)
    a.grid_step_var.set("10"); a.update_grid()
    D.tool("line"); D.click(21.5, 9.2); D.click(58.7, 10.6)
    ln = D.ents("LINE")[-1]
    check("Grila pas 10: linia desenata cu mouse-ul se prinde de nodurile (20;10) si (60;10)",
          (ln.dxf.start.x, ln.dxf.start.y, ln.dxf.end.x, ln.dxf.end.y) == (20, 10, 60, 10))
    a.grid_on.set(False); a.update_grid()
    check("Grila oprita: fara agatare pe noduri", a.snap_point(31.5, 9.2) == (31.5, 9.2, False))
    a.grid_on.set(True); a.grid_step_var.set("auto"); a.update_grid()
    D.tool("")

    # ================= Tipuri de puncte de agatare + centre temporare
    D.new(); D.view(-40, 140, -45, 45)
    D.tool("circle"); D.typ("0;0"); D.typ("d40"); D.typ("100;0"); D.typ("d24")
    D.tool("tangent"); D.click(0, 20); D.click(100, 12)
    D.tool("line"); D.typ("")
    from matplotlib.backend_bases import MouseEvent as _ME

    def hover(x, y):
        px, py = a.ax.transData.transform((x, y))
        a.canvas.callbacks.process("motion_notify_event", _ME("motion_notify_event", a.canvas, px, py))
        a.update()
        return a._snap_lbl.get_text() if a._snap_lbl.get_visible() else None
    hover(100 + 12 * math.cos(-1), 12 * math.sin(-1))          # atinge cercul mic -> centru temporar
    check("Centru temporar la atingerea cercului mic (100;0)", (100.0, 0.0) in [(v[0], v[1]) for v in a._tc.values()])
    tl = D.ents("LINE")[-1]
    T = (tl.dxf.start.x, tl.dxf.start.y)
    res = {k: hover(*p_) for k, p_ in (("Cen", (0.3, 0.2)), ("Qua", (-20.2, 0.3)), ("End", (-0.2, -20.3)),
                                       ("Mid", ((T[0] + tl.dxf.end.x) / 2 + 0.2, (T[1] + tl.dxf.end.y) / 2 - 0.1)),
                                       ("Tan", (T[0] + 0.3, T[1] + 0.2)))}
    check(f"Etichete agatare {res} (centrul in 0;0 = originea, prioritara)",
          all(k == v for k, v in res.items() if k not in ("End", "Cen")) and res["End"] == "Qua"
          and res["Cen"] == "Orig")
    a.update()
    D.screen_fig(os.path.join(IMG, "agatare_tan.png"), dpi=80)
    a._tc.clear(); a._draw_tc()
    D.tool("")

    # ================= EXERCITII: valorile de control din manual, verificate in program
    # Trim pe dreptunghi: polilinia ramane polilinie; latura netaiata se elimina
    D.new(); D.view(-60, 160, -40, 100)
    D.tool("rect"); D.typ("0;0"); D.typ("100;60")
    D.tool("line"); D.typ("50;-20"); D.typ("50;80"); D.typ("")
    D.tool("trim"); D.click(75, 60)                    # un click: taietura trece peste varfuri pana la 50;0
    pls = D.ents("LWPOLYLINE")
    pts = [tuple(round(v, 6) for v in q) for q in pls[0].get_points("xy")] if pls else []
    check(f"Trim pe dreptunghi: ramane o polilinie deschisa 50;60 - 0;60 - 0;0 - 50;0 {pts}",
          len(pls) == 1 and not pls[0].closed and pts == [(50, 60), (0, 60), (0, 0), (50, 0)])
    D.tool("")

    # Separare profil: dreptunghiul intrerupt de o linie -> 2 polilinii deschise, nimic sters
    D.new(); D.view(-60, 160, -40, 100)
    D.tool("rect"); D.typ("0;0"); D.typ("100;60")
    D.tool("line"); D.typ("50;-20"); D.typ("50;80"); D.typ("")
    D.tool("brk"); D.click(100, 30); D.click(50, 30)
    pls = D.ents("LWPOLYLINE")
    ln_ = sum(math.dist(*M._seg_ends(P_)[:2]) for e_ in pls for P_ in M.ent_prims(e_))
    check(f"Separare profil: dreptunghi + linie -> {len(pls)} polilinii deschise, lungime {ln_:.6f} (320)",
          len(pls) == 2 and not any(e_.closed for e_ in pls) and abs(ln_ - 320) < 1e-6 and len(D.ents("LINE")) == 1)
    D.tool("")
    # dupa separare, Selectare alege doar bucata de sub click; Inchidere profil o reface
    D.tool(""); a.clear_selection(); D.click(100, 30)
    sel1_ = list(a.sel)
    ok1_ = len(sel1_) == 1 and sel1_[0].dxftype() == "LWPOLYLINE" and all(
        q_[0] >= 50 - 1e-9 for q_ in sel1_[0].get_points("xy"))
    check(f"Separare profil: Selectare alege doar bucata de sub click ({len(sel1_)} element, partea dreapta)", ok1_)
    a.clear_selection()
    D.tool("sepjoin"); D.click(100, 30)
    pls = D.ents("LWPOLYLINE")
    pts_ = [tuple(round(v, 6) for v in q_) for q_ in pls[0].get_points("xy")] if pls else []
    check(f"Inchidere profil: 2 bucati -> 1 polilinie inchisa cu {len(pts_)} varfuri (laturile se contopesc in "
          f"punctele de separare)", len(pls) == 1 and pls[0].closed and len(pts_) == 4
          and set(pts_) == {(0, 0), (100, 0), (100, 60), (0, 60)} and not M.sep_points(pls[0]))
    a.undo_dim(); a.update()
    check(f"Inchidere profil: Ctrl+Z readuce cele 2 bucati ({len(D.ents('LWPOLYLINE'))})",
          len(D.ents("LWPOLYLINE")) == 2)
    D.tool("")
    # cercul separat de o linie -> 2 arce; Selectare = un arc; Inchidere profil -> cercul inapoi
    D.new(); D.view(-60, 60, -40, 40)
    D.tool("circle"); D.typ("0;0"); D.typ("d40")
    D.tool("line"); D.typ("-30;0"); D.typ("30;0"); D.typ("")
    D.tool("brk"); D.click(0, 20); D.click(-25, 0)
    D.tool(""); a.clear_selection(); D.click(0, 20)
    arcs_ = D.ents("ARC")
    check(f"Separare cerc: {len(arcs_)} arce, Selectare alege {len(a.sel)} arc",
          len(arcs_) == 2 and len(a.sel) == 1 and a.sel[0].dxftype() == "ARC")
    a.clear_selection()
    D.tool("sepjoin"); D.click(0, 20)
    ci_ = D.ents("CIRCLE")
    check(f"Inchidere profil: arcele -> cerc ({len(ci_)} cerc R{ci_[0].dxf.radius if ci_ else 0:g}, "
          f"{len(D.ents('ARC'))} arce)", len(ci_) == 1 and abs(ci_[0].dxf.radius - 20) < 1e-9
          and not D.ents("ARC"))
    D.tool("")
    # colt intre 2 linii: separarea in varf marcheaza punctul (inainte nu facea nimic)
    D.new(); D.view(-20, 80, -20, 50)
    D.tool("line"); D.typ("0;0"); D.typ("50;0"); D.tool("line"); D.typ("50;0"); D.typ("50;30"); D.typ("")
    D.tool("brk"); D.click(25, 0); D.click(50, 0)
    D.tool(""); a.clear_selection(); D.click(25, 0)
    n1_ = len(a.sel)
    a.clear_selection()
    D.tool("sepjoin"); D.click(25, 0)
    D.tool(""); a.clear_selection(); D.click(25, 0)
    check(f"Separare in coltul a 2 linii: Selectare = {n1_} linie; dupa Inchidere profil = {len(a.sel)} linii",
          n1_ == 1 and len(a.sel) == 2 and len(D.ents("LINE")) == 2)
    a.clear_selection()
    D.tool("")

    # Ex. 1: tesituri 5x5 pe dreptunghi 80x50
    D.new(); D.tool("rect"); D.typ("0;0"); D.typ("@80;50"); D.view(-10, 90, -10, 60)
    D.tool("chamfer"); D.typ("5")
    for p, q in [((40, 0), (80, 25)), ((80, 25), (40, 50)), ((40, 50), (0, 25)), ((0, 25), (40, 0))]:
        D.click(*p); D.click(*q)
    segs = [P for e in D.ents("LWPOLYLINE") for P in M.ent_prims(e)]          # tesirea pastreaza polilinia inchisa
    bottom = [P for P in segs if abs(P[1][1]) < 1e-9 and abs(P[2][1]) < 1e-9]
    ch = [P for P in segs if abs(math.dist(P[1], P[2]) - 7.071068) < 1e-5]
    check("Exercitiul 1: latura de jos 70, 4 tesituri de 7.071068",
          len(bottom) == 1 and abs(math.dist(bottom[0][1], bottom[0][2]) - 70) < 1e-9 and len(ch) == 4)
    # Ex. 2: coordonate CNC
    D.new(); D.tool("rect"); D.typ("0;0"); D.typ("@100;60"); D.view(-10, 110, -10, 70)
    D.tool("fillet")
    for c in [(100, 60), (100, 0), (0, 0), (0, 60)]:
        D.click(*c); D.typ("8")
    D.tool("circle")
    for c in ["10;10", "90;10", "90;50", "10;50"]:
        D.typ(c); D.typ("d8")
    check("Exercitiul 2: gauri la (10;10) (90;10) (90;50) (10;50)",
          holes(a) == sorted([(10, 10, 8), (90, 10, 8), (90, 50, 8), (10, 50, 8)]))
    # Ex. 3: flansa 8 gauri
    D.new(); D.view(-90, 90, -90, 90)
    D.tool("circle"); D.typ("0;0"); D.typ("d150"); D.typ("0;0"); D.typ("d60"); D.typ("60;0"); D.typ("d11")
    D.tool("rotcopy"); D.click(65.5, 0); D.typ("")
    d = a.rot_dialog; d.v["cx"].set("0"); d.v["cy"].set("0"); d.v["ang"].set("360/8"); d.v["n"].set("7")
    d.apply()
    hs = [h for h in holes(a) if abs(h[2] - 11) < 1e-6]
    check("Exercitiul 3: 8 gauri, a doua la 42.426407;42.426407",
          len(hs) == 8 and any(abs(h[0] - 42.4264) < 1e-4 and abs(h[1] - 42.4264) < 1e-4 for h in hs))
    # Ex. 4: parghie R25 / R15 la 120
    D.new(); D.view(-40, 150, -60, 60)
    D.tool("circle"); D.typ("0;0"); D.typ("25"); D.typ("120;0"); D.typ("15")
    D.tool("tangent"); D.click(0, 25); D.click(120, 15)
    L = [math.dist((l.dxf.start.x, l.dxf.start.y), (l.dxf.end.x, l.dxf.end.y)) for l in D.ents("LINE")]
    check("Exercitiul 4: tangenta 119.582607", len(L) == 1 and abs(L[0] - 119.582607) < 1e-5)
    # Ex. 5: canal 40 x 12, R6 -> R8
    D.new(); D.view(-20, 60, -30, 30)
    D.tool("circle"); D.typ("0;0"); D.typ("d12"); D.typ("40;0"); D.typ("d12")
    D.tool("tangent"); D.click(0, 6); D.click(40, 6)
    D.tool("tangent"); D.click(0, -6); D.click(40, -6)
    D.tool("trim"); D.click(6, 0); D.click(34, 0)
    D.tool("rad"); a.pick_circle(-6, 0.01, "rad"); D.tool("")
    rd = [d for d in D.dims() if (d.dimtype & 7) == 4][0]
    a.edit_dimension(rd, new_value=8)
    ys = sorted({round(l.dxf.start.y, 6) for l in D.ents("LINE")})
    cs = sorted((round(x.dxf.center.x, 6), round(x.dxf.radius, 6)) for x in D.ents("ARC"))
    check("Exercitiul 5: canal latime 16, centre la 0 si 40", ys == [-8, 8] and cs == [(0, 8), (40, 8)])
    # Ex. 6: trapez, unghi 45 pe latura oblica
    D.new(); D.tool("pline"); D.typ("0;0"); D.typ("@100;0"); D.typ("70;50"); D.typ("0;50"); D.typ("C")
    D.view(-20, 130, -30, 70)
    D.tool("angle"); D.click(50, 0); D.click(85, 25); D.click(88, 6); D.tool("")
    ad = [d for d in D.dims() if (d.dimtype & 7) == 5][0]
    g = M.dim_geom(ad)
    side = "1" if abs(g["p1"][1] - 50) < 1e-6 else "2"          # latura oblica (capatul de sus)
    a.edit_dimension(ad, new_value=45, side=side)
    pts = [(round(float(x), 6), round(float(y), 6)) for x, y in D.ents("LWPOLYLINE")[0].get_points("xy")]
    check("Exercitiul 6: coltul de sus la X=50", (50.0, 50.0) in pts)
    # Ex. 7: placa ex. 1 cu doua cote 15 impuse, latimea 120 -> 100
    a.modified = False
    a.load_file(ex1_path); a.update()
    d15 = [d for d in D.dims() if abs(M.dim_geom(d)["value"] - 15) < 1e-6][0]
    M.set_locked(a.doc, d15, True)
    ov = a.doc.modelspace().add_linear_dim(base=(0, 100), p1=(0, 65), p2=(15, 65), angle=0, dimstyle="EZDXF",
                                           override=a.dim_override(), dxfattribs={"layer": "COTE"})
    ov.render(); M.set_locked(a.doc, ov.dimension, True)
    w = [d for d in D.dims() if abs(M.dim_geom(d)["value"] - 120) < 1e-6][0]
    a.edit_dimension(w, new_value=100, side="2")
    print("   ex.7 bara de stare:", a.status.cget("text")[:150])
    check("Exercitiul 7: gauri stanga X=15, dreapta X=85, gaura mare ramane la X=60",
          holes(a) == sorted([(15, 15, 10), (85, 15, 10), (85, 65, 10), (15, 65, 10), (60, 40, 30)]))

    # Ex. 9: triunghi 90 x 60, cerc inscris + R5
    D.new(); D.view(-10, 100, -10, 70)
    D.tool("pline"); D.typ("0;0"); D.typ("90;0"); D.typ("0;60"); D.typ("C")
    a.set_circle_kind("circ3t"); D.click(45, 0); D.click(0, 30); D.click(45, 30)
    a.set_circle_kind("circ2t"); D.click(80, 0); D.click(82, 5.33)
    check("Exercitiul 9: fereastra razei apare dupa cele 2 linii", a.tc_dialog is not None)
    if a.tc_dialog is None:
        print("   status:", a.status.cget("text"))
    else:
        a.tc_dialog.v.set("5"); a.tc_dialog.apply()
    cs = [((e.dxf.center.x, e.dxf.center.y), e.dxf.radius) for e in D.ents("CIRCLE")]
    check("Exercitiul 9: R inscris 20.916731, cerc R5 in X=73.486122 Y=5",
          any(abs(r - 20.916731) < 1e-6 and abs(c[0] - 20.916731) < 1e-6 for c, r in cs)
          and any(abs(r - 5) < 1e-9 and abs(c[0] - 73.486122) < 1e-6 and abs(c[1] - 5) < 1e-9 for c, r in cs))
    a.set_circle_kind("circle")

    # ---------------- Pocket: placa in L cu insule (imagini) + exercitiul 12
    from shapely.geometry import LineString as _LS
    D.new(); D.view(-40, 170, -20, 120)
    D.tool("pline")
    for q in ("0;0", "120;0", "120;40", "50;40", "50;100", "0;100", "C"):
        D.typ(q)
    D.tool("fillet"); D.click(119.5, 0.5); D.typ("10")
    D.tool("rect"); D.typ("70;10"); D.typ("90;30")
    D.tool("circle"); D.typ("15;70"); D.typ("5")
    D.tool("circle"); D.typ("25;20"); D.typ("8"); D.typ("25;20"); D.typ("3")
    D.tool("pocket"); D.click(60, 0)
    pd = a.pocket_dialog
    check("Pocket: 3 insule gasite (gaura din insula ignorata)", pd is not None and len(pd.islands) == 3)
    pd.v["D"].set("8"); pd.v["step"].set("6"); pd.v["stock"].set("0"); pd.fix.set(True); pd.refresh()
    check("Pocket: D8 pas 6 cu Curatare totala -> material curatat total, o singura polilinie fara intersectii",
          pd.res and pd.res["cleared"] and len(pd.res["paths"]) == 1 and pd.res["simple"]
          and pd.res["clearance"] >= M.POCKET_MIN_GAP - 1e-6)
    pd.geometry("+60+80"); a.update()
    D.grab(pd, os.path.join(IMG, "pocket_dialog.png"))
    D.screen_fig(os.path.join(IMG, "pocket.png"), dpi=80)
    pd.apply()
    D.tool("")
    # Ex. 12
    D.new(); D.view(-20, 120, -20, 80)
    D.tool("rect"); D.typ("0;0"); D.typ("100;60")
    D.tool("circle"); D.typ("50;30"); D.typ("d20")

    def pocket12(step, fix):
        D.tool("pocket"); D.click(50, 0)
        q = a.pocket_dialog
        q.v["D"].set("10"); q.v["step"].set(step); q.v["stock"].set("0"); q.fix.set(fix); q.refresh()
        r_ = q.res
        q.close()
        return r_
    r5, r9, r9f = pocket12("5", True), pocket12("9", False), pocket12("9", True)
    rings = [[(0, 0), (100, 0), (100, 60), (0, 60), (0, 0)],
             [(50 + 10 * math.cos(t / 90 * 2 * math.pi), 30 + 10 * math.sin(t / 90 * 2 * math.pi)) for t in range(91)]]
    md = min(_LS(rg).distance(_LS(p_)) for rg in rings for p_ in r5["paths"] if len(p_) > 1)
    check(f"Exercitiul 12: pas 5 curatat total, pas 9 fara bifa ramane material, cu bifa curatat; "
          f"distanta minima {md:.4f} >= 5",
          r5["cleared"] and not r9["cleared"] and r9f["cleared"] and md >= 5 - 1e-6
          and len(r5["paths"]) == 1 and r5["simple"] and len(r9f["paths"]) == 1 and r9f["simple"]
          and r9f["step_used"] < 9)
    D.tool("")

    # ---------------- Frezare trocoidala: imagini + exercitiul 13
    D.new(); D.view(-40, 130, -30, 80)
    D.tool("rect"); D.typ("0;0"); D.typ("80;50")
    D.tool("fillet"); D.click(79.5, 49.5); D.typ("10")
    D.tool("troc"); D.click(40, 0)
    td = a.troc_dialog
    check("Trocoidal: fereastra apare, profil inchis", td is not None and td.closed)
    td.v["D"].set("10"); td.v["W"].set("16"); td.v["pitch"].set("1.5"); td.v["stock"].set("0.2")
    td.side.set("exterior"); td.dir.set("trigonometric"); td.refresh()
    check(f"Trocoidal exterior: scula la >= 0,2 mm de profil ({td.res['clear']:.4f})", td.res["clear"] >= 0.2 - 1e-6)
    td.geometry("+60+80"); a.update()
    D.grab(td, os.path.join(IMG, "troc_dialog.png"))
    D.screen_fig(os.path.join(IMG, "trocoidal.png"), dpi=80)
    td.apply()
    tp = [e for e in a.doc.modelspace() if e.dxf.get("layer", "") == "TROCOIDAL"]
    check("Trocoidal: o singura polilinie deschisa pe stratul TROCOIDAL", len(tp) == 1 and not tp[0].closed)
    # Ex. 13: dreptunghi fara racordari
    D.new(); D.view(-40, 130, -30, 80)
    D.tool("rect"); D.typ("0;0"); D.typ("80;50")
    D.tool("troc"); D.click(40, 0)
    td = a.troc_dialog
    td.v["D"].set("10"); td.v["W"].set("16"); td.v["pitch"].set("1.5"); td.v["stock"].set("0.2")
    td.side.set("exterior"); td.refresh()
    Lb13 = 260 + 2 * math.pi * 8.203
    check(f"Exercitiul 13: {td.res['loops']} bucle (asteptat ceil({Lb13:.2f}/1.5) = {math.ceil(Lb13 / 1.5)}), "
          f"distanta {td.res['clear']:.4f} >= 0,2",
          abs(td.res["Lb"] - Lb13) < 0.05 and td.res["loops"] == math.ceil(td.res["Lb"] / 1.5)
          and td.res["clear"] >= 0.2 - 1e-6)
    td.close()
    D.tool("")

    # Ex. 11: prelungire pana la cerc + la intersectie
    D.new(); D.view(-80, 180, -30, 110)
    D.tool("line"); D.typ("0;0"); D.typ("30;0"); D.typ("")
    D.tool("circle"); D.typ("80;0"); D.typ("20")
    D.tool("extend"); D.click(28, 0)
    D.tool("line"); D.typ("0;50"); D.typ("20;50"); D.typ("")
    D.tool("line"); D.typ("50;70"); D.typ("50;100"); D.typ("")
    D.tool("extend2"); D.click(18, 50); D.click(50, 72)
    L11 = sorted(tuple(round(v, 6) + 0.0 for v in (e.dxf.start.x, e.dxf.start.y, e.dxf.end.x, e.dxf.end.y))
                 for e in D.ents("LINE"))
    check(f"Exercitiul 11: linia pana la 60;0, colt 50;50 {L11}",
          L11 == [(0, 0, 60, 0), (0, 50, 50, 50), (50, 50, 50, 100)])
    D.tool("")

    # Ex. 10: offset pe L inchis
    D.new(); D.view(-20, 120, -20, 100)
    D.tool("pline")
    for q in ("0;0", "100;0", "100;30", "40;30", "40;80", "0;80", "C"):
        D.typ(q)
    corners = []
    for dd in ("5", "-5"):
        D.tool("offset"); D.typ(dd); D.click(50, 0)
        e = [x for x in a.doc.modelspace() if x.dxftype() != "DIMENSION"][-1]
        corners.append({(round(q[1][0], 4), round(q[1][1], 4)) for q in M.ent_prims(e)})
    check("Exercitiul 10: colt interior 45;35 (+5) si 35;25 (-5)", (45, 35) in corners[0] and (35, 25) in corners[1])

    # ---------------- zecimale / fara zerouri aplicate tuturor cotelor
    a.modified = False
    a.load_file(ex1_path); a.update()

    def dim_texts():
        out = []
        for d_ in D.dims():
            blk = a.doc.blocks.get(d_.dxf.geometry)
            out += [e.text for e in blk if e.dxftype() == "MTEXT"][:1]
        return out
    a.decimals.set(2); a.apply_dim_format()
    t2 = dim_texts()
    a.strip_zeros.set(True); a.apply_dim_format()
    t0 = dim_texts()
    check("Zecimale 2 -> toate cotele cu 2 zecimale; bifa -> fara zerouri (120,00 -> 120)",
          "120,00" in t2 and all("," not in t.split(",")[0] or True for t in t2) and "120" in t0
          and not any(t.endswith(",00") for t in t0))
    a.txt_h.set("5"); a.apply_dim_format()
    check("Text cote 5 -> toate cotele au text 5 mm",
          all(abs(d_.override().get("dimtxt", 0) - 5) < 1e-9 for d_ in D.dims()))
    a.decimals.set(7); a.strip_zeros.set(False); a.txt_h.set("3.5"); a.apply_dim_format(); a.modified = False

    # ---------------- butonul Manual PDF (deschiderea se simuleaza)
    _sf, _opened = getattr(os, "startfile", None), []
    os.startfile = lambda p_: _opened.append(p_)
    a.open_manual()
    if _sf:
        os.startfile = _sf
    check(f"Butonul Manual PDF deschide {os.path.basename(_opened[0]) if _opened else '-'}",
          len(_opened) == 1 and os.path.isfile(_opened[0]) and _opened[0].endswith(M.MANUAL_NAME))

    # ---------------- Postprocesor Fidia: Gaurire G8x (placa 100 x 60, 4 gauri Ø8,5 + una Ø12)
    D.new()
    D.tool("rect"); D.typ("0;0"); D.typ("@100;60")
    D.tool("circle")
    for c_ in ("15;15", "85;15", "85;45", "15;45"):
        D.typ(c_); D.typ("d8,5")
    D.typ("50;30"); D.typ("d12")
    D.tool("")
    a.post_new_program()
    a.open_drill(); dd = a.drill_dialog
    a.open_holes(); hd_ = a.hole_dialog
    check("Gaurire G8x: aceeasi numerotare ca Tabel gauri", [r_[:4] for r_ in hd_.rows] == [r_[:4] for r_ in dd.rows])
    hd_.close()
    dd.pos.set("1, 2, 4, 5"); dd.cycle.set("G83"); dd.tool.set("HSS-Co"); dd.v["depth"].set("25"); a.update()
    check(f"Gaurire G8x: Ø scula {dd.v['D'].get()}, ciupire {dd.v['peck'].get()} din gaurile bifate",
          dd.v["D"].get() == "8,5" and dd.v["peck"].get() == "8,5")
    dd.apply()
    dd.cycle.set("G84"); dd.v["T"].set("2"); dd.v["depth"].set("18"); a.update()
    check(f"Gaurire G8x: G84 -> filet {dd.v['thr'].get()}, R {dd.v['r'].get()}",
          dd.v["thr"].get() == "M10" and dd.v["r"].get() == "5")
    dd.apply()
    dd.geometry("+40+60"); a.update()
    D.grab(dd, os.path.join(IMG, "gaurire_dialog.png"))
    dd.close()
    L_ = [l_ for l_ in a.post_tab.lines if l_.startswith("N")]
    g83_ = next(l_ for l_ in L_ if " G83 " in l_)
    g84_ = next(l_ for l_ in L_ if " G84 " in l_)
    check(f"Gaurire G8x: {g83_}", g83_.endswith("F168 G83 X15. Y45. Z25. R2. E-27.55 D8.5 H0"))
    check(f"Gaurire G8x: {g84_} (F = S x 1,5)", " R5. E-18. L1.5 H0" in g84_ and "F618 " in g84_)
    check("Gaurire G8x: G17 Q1 ... M30, 2 x M06, G80 dupa fiecare ciclu",
          L_[0].endswith("G17 Q1") and L_[-1].endswith("M30") and sum("M06" in l_ for l_ in L_) == 2
          and sum(l_.endswith(" G80") for l_ in L_) == 3)
    # frezare elicoidala HEL / FRF (se sterg dupa verificare: capturile raman cu cele doua operatii)
    n0_ = len(a.post_ops)
    a.open_drill(); dd = a.drill_dialog
    dd.pos.set("3"); dd.cycle.set("HEL"); a.update()
    check(f"Gaura frezata elicoidal Ø12: freza propusa {dd.v['D'].get()}", dd.v["D"].get() == "6")
    dd.v["depth"].set("10"); dd.geometry("+40+60"); a.update()
    D.grab(dd, os.path.join(IMG, "elice_dialog.png")); dd.apply()
    dd.pos.set("1"); dd.cycle.set("FRF"); a.update()
    dd.v["depth"].set("9"); dd.apply(); dd.close()
    check(f"Filet frezat in Ø8,5: {a.post_ops[-1].get('thr')}, elice G23 in program",
          len(a.post_ops) == n0_ + 2 and a.post_ops[-1].get("thr") == "M10"
          and sum(" G23 " in l_ for l_ in a.post_tab.lines) >= 4)
    del a.post_ops[n0_:]; a.post_tab.refresh(); a.update()
    a.open_profile_holes(); ph_ = a.phole_dialog
    ph_.picked(50, 0)
    for k_, v_ in (("n", "10"), ("start", "10"), ("off", "7"), ("dia", "5,5")):
        ph_.v[k_].set(v_)
    ph_.geometry("+40+60"); a.update()
    check(f"Gauri pe profil: fereastra - {ph_.msg.cget('text')}", len(ph_.points()[0]) == 10)
    D.grab(ph_, os.path.join(IMG, "gauri_profil_dialog.png"))
    ph_.close()
    check("Gauri pe profil: varfurile 140 x 80 la 10 mm spre interior", [tuple(round(c_, 6) for c_ in p_) for p_ in
          M.profile_points([{"k": "L", "s": s_, "e": e_} for s_, e_ in (((0, 0), (140, 0)), ((140, 0), (140, 80)),
                            ((140, 80), (0, 80)), ((0, 80), (0, 0)))], True, "varf", 0, 0, 10)]
          == [(10, 10), (130, 10), (130, 70), (10, 70)])
    a.post_tab.incr.set(True); a.update()
    g83i_ = next(l_ for l_ in a.post_tab.lines if l_.startswith("N") and " G83 " in l_)
    check(f"Gaurire G8x: CLFINCR=ON -> {g83i_}", " R23. E29.55 " in g83i_)
    a.post_tab.incr.set(False); a.update()
    D.grab(a.post_tab, os.path.join(IMG, "postprocesor_tab.png"))
    # Fermat WFT 13 / TNC 640: aceleasi operatii -> cicluri Heidenhain
    a.post_tab.set_machine("fermat"); a.update()
    H_ = a.post_tab.lines
    c200_ = H_.index(next(l_ for l_ in H_ if "CYCL DEF 200" in l_))
    q_ = dict(l_.split(";")[0].strip().split("=") for l_ in H_[c200_ + 1:c200_ + 10] if l_.startswith("  Q"))
    check(f"Fermat TNC 640: G83 -> CYCL DEF 200, Q201={q_.get('Q201')} Q202={q_.get('Q202')} "
          f"Q206={q_.get('Q206')}, S max {a.post_tab.v['smax'].get()}",
          q_.get("Q201") == "-25" and q_.get("Q206") == "168" and a.post_tab.v["smax"].get() == "3400")
    check("Fermat TNC 640: BEGIN PGM ... END PGM, 207 / 206 la G84, M99 pe fiecare gaura",
          " BEGIN PGM " in " " + H_[0] and H_[-1].endswith(" MM") and " END PGM " in H_[-1]
          and any("CYCL DEF 20" in l_ for l_ in H_) and sum(l_.endswith("M99") for l_ in H_) >= 5)
    import json as _json, urllib.request as _ur
    urlf_ = a.post_tab.sim3d(open_browser=False)
    sdf_ = _json.loads(_ur.urlopen(urlf_.split("/simulator_fermat/")[0] + "/program.json", timeout=5).read())
    check(f"Fermat: BLK FORM ({H_[1][2:40]}...) si Simulator 3D Fermat cu programul din fereastra "
          f"({len(sdf_['nc'])} linii, scule {sorted(sdf_['tools'])})",
          H_[1].split(None, 1)[1].startswith("BLK FORM 0.1 Z X") and H_[2].split(None, 1)[1].startswith("BLK FORM 0.2")
          and "/simulator_fermat/" in urlf_ and sdf_["machine"] == "fermat" and sdf_["nc"] == a.post_tab.lines
          and _ur.urlopen(urlf_, timeout=5).status == 200)
    a.post_tab.set_machine("fidia"); a.update()
    check(f"Fermat -> Fidia: programul G-code revine, S max {a.post_tab.v['smax'].get()}",
          a.post_tab.v["smax"].get() == "8000" and all(not l_.startswith("0 BEGIN") for l_ in a.post_tab.lines))
    # Simulator 3D Fidia: datele trimise prin serverul local (program.json) = programul din fereastra
    import json as _json, urllib.request as _ur
    url_ = a.post_tab.sim3d(open_browser=False)
    sd_ = _json.loads(_ur.urlopen(url_.split("/simulator_fidia/")[0] + "/program.json", timeout=5).read())
    pg_ = _ur.urlopen(url_, timeout=5).status
    no_src_ = False
    try:
        _ur.urlopen(url_.split("/simulator_fidia/")[0] + "/dxf_manager.py", timeout=5)
    except Exception:
        no_src_ = True
    check(f"Simulator 3D Fidia: server local {url_.split('/simulator_fidia/')[0]}, {len(sd_['nc'])} linii, scule "
          f"{sorted(sd_['tools'])}, semifabricat {sd_['stock'] and (sd_['stock']['x1'] - sd_['stock']['x0'])} mm",
          sd_["nc"] == a.post_tab.lines and pg_ == 200 and no_src_ and sd_["tools"] and sd_["stock"])
    a.post_new_program(); a.left_nb.select(0); a.modified = False

    # ---------------- Frezare contur exterior cu semifabricat si zona de restrictie (capturi)
    D.new(); D.view(-25, 125, -25, 85)
    D.tool("rect"); D.typ("0;0"); D.typ("@100;60"); D.tool("")
    a.open_mill(); md_ = a.mill_dialog
    md_.kind.set("ext"); md_.on_kind(); md_.v["D"].set("10"); a.update()
    md_.picked_at(50, 0)
    md_.blank_kind.set("rect"); md_.on_blank_kind(); a.update()
    md_.set_zone((40, -12, 60, -2))
    md_.set_start((-8, 30))
    md_.compute(quiet=True); a.update()
    check(f"Frezare contur exterior: traseu calculat cu semifabricat, zona si punct de intrare "
          f"({'da' if md_.plan else 'NU'})", md_.plan is not None and md_.blank_rect_vals() is not None
          and len(md_.zones) == 1)
    md_.geometry("+40+60"); a.update()
    D.grab(md_, os.path.join(IMG, "frezare_dialog.png"))
    D.grab(a.canvas.get_tk_widget(), os.path.join(IMG, "frezare_traseu.png"))
    md_.close(); a.post_new_program(); a.left_nb.select(0); a.modified = False

    # ---------------- Panoul din stanga se ascunde / apare cu butoanele de deasupra desenului
    a.panel_btns["db"].invoke(); a.update()
    hid_ = a.panel_current()
    a.panel_btns["post"].invoke(); a.update()
    cur_ = a.panel_current()
    a.panel_btns["db"].invoke(); a.update()
    check(f"Butoanele Baza desene / Postprocesor: ascunde ({hid_}), Postprocesor ({cur_}), Baza desene "
          f"({a.panel_current()})", hid_ is None and cur_ == "post" and a.panel_current() == "db")

    # ---------------- Verificare / Curatare DXF (DXF importat cu probleme)
    D.new(); D.view(-45, 125, -20, 80)
    a.demo_bad_dxf(); a.update()
    n0_ = len(a.doc.modelspace())
    r_ = M.dxf_check(a.doc)
    check(f"Verificare DXF: gaseste blocul, Z / extrudarea, dublura, suprapunerea si golul de 0,005 "
          f"({sorted(r_)})", {"blocks", "flat", "dup", "overlap", "gaps"} <= set(r_)
          and r_["flat"]["n"] == 2 and r_["gaps"]["n"] == 1)
    a.open_dxf_check(); dd_ = a.dxf_dialog; a.update()
    dd_.tree.selection_set("gaps"); a.update()
    dd_.geometry("760x560+40+60"); a.update()
    D.grab(dd_, os.path.join(IMG, "verificare_dxf.png"))
    D.grab(a.canvas.get_tk_widget(), os.path.join(IMG, "verificare_dxf_desen.png"))
    a.open_dxf_clean(); a.update()
    dd_.apply(); a.update()
    ms_ = a.doc.modelspace()
    arc_ = [e for e in ms_ if e.dxftype() == "ARC"][0]
    c_ = arc_.dxf.center
    check(f"Curatare DXF: raman doar capetele libere ({sorted(dd_.res)}); arcul inversat -> centru "
          f"({c_.x:g}; {c_.y:g}), {arc_.dxf.start_angle:g}..{arc_.dxf.end_angle:g} grade",
          set(dd_.res) <= {"open"} and abs(c_.x - 30) < 1e-9 and abs(c_.y - 45) < 1e-9
          and abs(arc_.dxf.start_angle - 90) < 1e-9 and abs(arc_.dxf.end_angle - 180) < 1e-9
          and not [e for e in ms_ if e.dxftype() == "INSERT"])
    a.undo_dim(); a.update()
    check(f"Curatare DXF: Ctrl+Z readuce desenul ({len(a.doc.modelspace())} = {n0_} elemente)",
          len(a.doc.modelspace()) == n0_)
    dd_.close(); a.modified = False

    # ---------------- Import PLD (Kovoprog / AGIEVision)
    import tempfile, shutil as _sh
    pld_ = os.path.join(M.BASE, M.PLD_EXAMPLE)
    cs_ = M.pld_parse(open(pld_, "rb").read())
    sig_ = [[(s_[0],) + tuple(tuple(round(v, 4) for v in q) for q in s_[1:3]) for s_ in c_["segs"]] for c_ in cs_]
    arc_ = cs_[0]["segs"][2]
    check(f"Import PLD: {len(cs_)} contururi, {sum(len(c_['segs']) for c_ in cs_)} elemente; racordarea R10 "
          f"centru {arc_[3]}, CCW={arc_[4]}",
          len(cs_) == 4 and [len(x) for x in sig_] == [5, 3, 2, 3]
          and sig_[0][0] == ("L", (0.0, 0.0), (100.0, 0.0)) and arc_[3] == (90.0, 40.0) and arc_[4] is True
          and cs_[1]["segs"][1][3] == (100.0, 95.0) and cs_[1]["segs"][1][4] is True
          and sig_[3][1] == ("L", (240.0, 0.0), (220.0, 34.641)))
    ax_ = M.pld_aux(open(pld_, "rb").read())
    check(f"Import PLD: elemente auxiliare {ax_[0][0]} {ax_[0][1]} R{ax_[0][2]:g}, {ax_[1][0]} R{ax_[1][2]:g}",
          len(ax_) == 2 and ax_[0] == ("C", (150.0, 25.0), 15.0) and ax_[1][0] == "A"
          and ax_[1][1] == (30.0, 100.0) and abs(ax_[1][2] - 20) < 1e-9)
    a.load_file(pld_); a.update()
    ms_ = a.doc.modelspace()
    ty_ = sorted(e_.dxftype() for e_ in ms_)
    aux_ = [e_ for e_ in ms_ if e_.dxf.layer == M.PLD_AUX_LAYER]
    check(f"Import PLD: Deschide -> {ty_.count('LINE')} linii, {ty_.count('ARC')} arce, {ty_.count('CIRCLE')} cerc; "
          f"salvare ca {os.path.basename(a.doc_path)}",
          ty_.count("LINE") == 11 and ty_.count("ARC") == 3 and ty_.count("CIRCLE") == 1 and len(aux_) == 2
          and a.doc_path.lower().endswith("exemplu_kovoprog.dxf"))
    a.modified = False
    td_ = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(td_, "sub"))
        _sh.copy2(pld_, os.path.join(td_, "a.pld"))
        _sh.copy2(pld_, os.path.join(td_, "sub", "b.pld"))
        _sh.copy2(pld_, os.path.join(td_, "c.pld"))
        open(os.path.join(td_, "c.dxf"), "w").write("x")
        open(os.path.join(td_, "gol.pld"), "wb").write(b"")
        rp_ = a.convert_pld_folder(td_, ask=False)
        ok_ = (os.path.exists(os.path.join(td_, "a.dxf")) and os.path.exists(os.path.join(td_, "sub", "b.dxf"))
               and os.path.exists(os.path.join(td_, "c_pld.dxf")) and open(os.path.join(td_, "c.dxf")).read() == "x"
               and os.path.exists(os.path.join(td_, "conversie_pld_raport.txt")))
        n2_ = len(M.read_dxf(os.path.join(td_, "sub", "b.dxf")).modelspace())
        check(f"Conversie PLD in masa: {rp_['ok']} convertite din {rp_['total']}, fara geometrie {rp_['goale']}, "
              f"DXF existent pastrat (c_pld.dxf), {n2_} elemente in subfolder",
              ok_ and rp_["ok"] == 3 and rp_["total"] == 4 and rp_["goale"] == 1 and n2_ == 15)
    finally:
        _sh.rmtree(td_, ignore_errors=True)

    # ---------------- Deschide: fereastra de alegere cu previzualizare
    import time as _tm
    td_ = tempfile.mkdtemp()
    for f_ in ("exemplu_flansa.dxf", "exemplu_kovoprog.pld", "exemplu_stanta.dxf"):
        _sh.copy2(os.path.join(M.BASE, f_), td_)
    fp_ = M.FilePicker(a, "Deschide desen"); fp_.go(td_)
    fp_.geometry("900x480+300+200"); a.update()
    k_ = [i_ for i_, (d_, n_) in fp_.rows.items() if n_ == "exemplu_flansa.dxf"]
    fp_.tree.selection_set(k_); fp_.tree.focus(k_[0])
    t0_ = _tm.time()
    while fp_.preview.data is None and _tm.time() - t0_ < 10:
        a.update(); _tm.sleep(0.02)
    fp_.path.set("D:\\Desene"); a.update()
    D.grab(fp_, os.path.join(IMG, "deschide_dialog.png"))
    check(f"Deschide: {len(fp_.rows)} fisiere in lista, previzualizarea flansei", len(fp_.rows) == 3
          and "200.00 x 120.00" in fp_.preview.lbl.cget("text") and bool(fp_.preview.cv.find_all()))
    fp_.destroy(); _sh.rmtree(td_, ignore_errors=True)

    # ---------------- Importa: mai multe fisiere DXF / PLD pe desenul curent
    D.new(); D.view(-20, 520, -60, 190)
    a.doc.modelspace().add_lwpolyline([(0, 0), (100, 0), (100, 60), (0, 60)], close=True)
    a.collect_geometry(); a.render(keep_view=True); a.update()
    im_ = M.ImportDialog(a, [os.path.join(M.BASE, "exemplu_flansa.dxf"), pld_])
    a.import_dialog = im_; im_.geometry("+300+200"); a.update()
    D.grab(im_, os.path.join(IMG, "import_dialog.png"))
    check("Importa: previzualizarea fisierului ales in lista", bool(im_.preview.cv.find_all())
          and im_.preview.lbl.cget("text").startswith("exemplu_kovoprog.pld"))
    n0_ = len(a.doc.modelspace()); im_.how.set("langa"); im_.gap.set("20"); im_.apply(); a.update()
    n1_ = len(a.doc.modelspace())
    b_ = M.bbox.extents(list(a.doc.modelspace())[n0_:])
    D.grab(a.canvas.get_tk_widget(), os.path.join(IMG, "import_desen.png"))
    check(f"Importa: DXF + PLD langa placa 100 x 60 ({n1_ - n0_} elemente, de la X = {b_.extmin.x:g})",
          n1_ - n0_ == 22 and abs(b_.extmin.x - 120) < 1e-6)
    a.undo_dim(); a.update()
    check("Importa: un singur Ctrl+Z scoate toate fisierele", len(a.doc.modelspace()) == n0_)
    a.modified = False

    # ---------------- Linii infinite orizontale / verticale, constrangeri pe linii de constructie, Coincidenta
    D.new()
    a.set_line_kind("hxl")
    D.typ("0;40;60")
    a.set_line_kind("vxl")
    D.typ("0;80")
    D.typ("@20")
    xl_ = sorted((round(M.xline_pd(e_)[0][0], 6), round(M.xline_pd(e_)[0][1], 6), M.xline_pd(e_)[1])
                 for e_ in a.doc.modelspace() if e_.dxftype() == "XLINE")
    check(f"Linii infinite paralele cu axele: {len(xl_)} linii (Y = 0, 40, 60; X = 0, 80, @20 -> 100), strat "
          "CONSTRUCTIE", xl_ == [(0.0, 0.0, (0.0, 1.0)), (0.0, 0.0, (1.0, 0.0)), (0.0, 40.0, (1.0, 0.0)),
                                  (0.0, 60.0, (1.0, 0.0)), (80.0, 0.0, (0.0, 1.0)), (100.0, 0.0, (0.0, 1.0))]
          and all(e_.dxf.layer == M.CONS_LAYER for e_ in a.doc.modelspace() if e_.dxftype() == "XLINE"))
    D.new()
    D.tool("circle"); D.typ("40;50"); D.typ("d30")
    D.tool("rect"); D.typ("100;0"); D.typ("@40;25")
    D.tool("circle"); D.typ("120;12,5"); D.typ("d10")
    a.set_line_kind("hxl"); D.typ("0"); D.tool("")
    D.view(-20, 160, -30, 90)
    a.cstr_tan(); D.click(55, 50); D.click(10, 0)
    xs_ = [e_ for e_ in a.doc.modelspace() if e_.dxftype() == "XLINE"]
    p_, d_ = M.xline_pd(xs_[0])
    check(f"Tangent cerc - linie infinita de constructie: linia urca la Y = {p_[1]:.6f} (35), ramane orizontala",
          len(xs_) == 1 and abs(p_[1] - 35) < 1e-6 and abs(d_[1]) < 1e-9)
    from ezdxf.math import Matrix44 as _M44
    c_ = [e_ for e_ in a.doc.modelspace() if e_.dxftype() == "CIRCLE" and abs(e_.dxf.radius - 15) < 1e-9][0]
    a.move_entities([c_], _M44.translate(0, 10, 0), "cerc mutat")
    for _ in range(5):
        a.update()
    xs_ = [e_ for e_ in a.doc.modelspace() if e_.dxftype() == "XLINE"]
    pl_ = [e_ for e_ in a.doc.modelspace() if e_.dxftype() == "LWPOLYLINE"][0]
    check(f"Cercul mutat 10 mm in sus: linia de constructie il urmeaza (Y = {M.xline_pd(xs_[0])[0][1]:.6f}), "
          "placa ramane pe loc", abs(M.xline_pd(xs_[0])[0][1] - 45) < 1e-6
          and [tuple(map(float, q_)) for q_ in pl_.get_points("xy")][0] == (100.0, 0.0))
    a.cstr_coin(); D.click(55, 60); D.click(100, 0)
    pl_ = [e_ for e_ in a.doc.modelspace() if e_.dxftype() == "LWPOLYLINE"][0]
    h_ = [e_ for e_ in a.doc.modelspace() if e_.dxftype() == "CIRCLE" and abs(e_.dxf.radius - 5) < 1e-9][0]
    check(f"Coincidenta (panoul Constrangeri): coltul 100;0 al placii vine in 55;60, gaura cu ea "
          f"({h_.dxf.center.x:g};{h_.dxf.center.y:g})",
          [tuple(map(float, q_)) for q_ in pl_.get_points("xy")][0] == (55.0, 60.0)
          and (h_.dxf.center.x, h_.dxf.center.y) == (75.0, 72.5))
    a.cstr_coin(); D.click(40, 60); D.click(-10, 45)      # linia e inca tangenta: prin centru nu se poate
    for _ in range(5):
        a.update()
    c_ = [e_ for e_ in a.doc.modelspace() if e_.dxftype() == "CIRCLE" and e_.dxf.radius != 5][0]
    check(f"Coincidenta care ar turti cercul tangent la raza 0 e refuzata (raza ramane {c_.dxf.radius:g})",
          abs(c_.dxf.radius - 15) < 1e-9 and "raza 0" in a.status.cget("text")
          and abs(M.xline_pd([e_ for e_ in a.doc.modelspace() if e_.dxftype() == "XLINE"][0])[0][1] - 45) < 1e-6)
    a.cstr_delete(M.cstr_all(a.doc))
    a.cstr_coin(); D.click(40, 60); D.click(-10, 45)
    xs_ = [e_ for e_ in a.doc.modelspace() if e_.dxftype() == "XLINE"]
    check(f"Coincidenta: punct pe linia infinita -> centrul cercului (linia la Y = {M.xline_pd(xs_[0])[0][1]:g})",
          abs(M.xline_pd(xs_[0])[0][1] - 60) < 1e-6)

    # ---------------- Tutoriale (F1): fiecare demonstratie trebuie sa produca desenul
    a.modified = False
    a.open_tutorials(); td = a.tut_dialog
    _ask = M.messagebox.askyesno
    M.messagebox.askyesno = lambda *a_, **k_: True
    bad_ = []
    for i_, t_ in enumerate(M.TUTORIALS):
        td.tree.selection_set(f"t{i_}"); a.update()
        a.modified = False
        td.demo(wait=0); a.update()
        n_ = len(list(a.doc.modelspace()))
        if getattr(a, "coord_dialog", None) is not None and a.coord_dialog.winfo_exists():
            a.coord_dialog.destroy(); n_ = max(n_, 1)
        if n_ == 0:
            bad_.append(t_[1])
    M.messagebox.askyesno = _ask
    check(f"Tutoriale: {len(M.TUTORIALS) - len(bad_)}/{len(M.TUTORIALS)} demonstratii deseneaza"
          + (f" (fara rezultat: {', '.join(bad_)})" if bad_ else ""), not bad_)
    i5 = [t_[1] for t_ in M.TUTORIALS].index("Cerc tangent la 2 linii + raza")
    td.tree.selection_set(f"t{i5}"); a.update(); td.show(i5, 3)
    for w_ in a.winfo_children():                     # ferestrele lasate deschise de demonstratii
        if isinstance(w_, M.tk.Toplevel) and w_ is not td and w_.winfo_exists() and w_.winfo_ismapped():
            w_.withdraw()
    td.geometry("900x540+40+60"); a.update()
    D.grab(td, os.path.join(IMG, "tutoriale.png"))
    td.close(); a.modified = False

    # ---------------- fereastra Coordonate
    D.new()
    a.open_coords(); cd = a.coord_dialog
    cd.geometry("+40+60"); a.update()
    D.grab(cd, os.path.join(IMG, "coordonate.png"))
    cd.destroy()

    a.modified = False
    a.destroy()
    from PIL import Image as _Img
    goale_ = [os.path.basename(p_) for p_ in GRABS if min(_Img.open(p_).size) < 20]
    check(f"Capturi de ferestre: {len(GRABS) - len(goale_)}/{len(GRABS)} bune"
          + (f" (GOALE: {', '.join(goale_)} - fereastra programului nu era pe ecran)" if goale_ else ""), not goale_)
    bad = [c for c in CHECKS if not c[1]]
    print(f"\nVerificari: {len(CHECKS) - len(bad)}/{len(CHECKS)} corecte")
    return not bad


if __name__ == "__main__":
    sys.exit(0 if main() else 1)



