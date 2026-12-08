"""Verificarile modulului Stanta (stanta.py) si imaginile manualului lui - INVIZIBIL (ferestre transparente,
fara capturi de ecran; imaginile le face stanta: plan_png / die_png).
   python verificari_stanta.py      (apelat si de make_manual_stanta.py --imagini)
Verifica: exemplul din manual (joc, banda, forte, mutare manuala, export), integrarea in DXF Manager (butonul,
tutorialul) si varianta "doar DXF" (DXF_FARA_STANTA=1: fara buton, fara tutorial, autotest fara stanta)."""
import os, sys, math, shutil, subprocess, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
IMG = os.path.join(HERE, "img")
CHECKS = []
for _st in (sys.stdout, sys.stderr):
    try:
        _st.reconfigure(errors="replace")                # consola cp1252
    except Exception:
        pass


def check(desc, ok):
    CHECKS.append((desc, bool(ok)))
    print(("  OK   " if ok else "  GRESIT ") + desc, flush=True)


def doar_dxf():
    """Ruleaza in alt proces DXF Manager fara modulul Stanta."""
    code = ("import os, sys, tkinter as tk\n"
            "sys.path.insert(0, %r)\n"
            "import dxf_manager as M\n"
            "a = M.App(); a.attributes('-alpha', 0.0); a.update()\n"
            "btn = any('Stanta' in str(w.cget('text')) for w in a.panel_btns['db'].master.winfo_children()"
            " if w.winfo_class() == 'TButton')\n"
            "tut = any(t[1].startswith('Stanta') for t in M.TUTORIALS)\n"
            "a.modified = False; a.destroy()\n"
            "rep = os.path.join(%r, 'autotest_doar_dxf.txt')\n"
            "M.autotest(rep)\n"
            "txt = open(rep, encoding='utf-8').read()\n"
            "print('REZ', btn, tut, 'varianta doar DXF' in txt, 'TOTAL OK' in txt)\n") % (REPO, tempfile.gettempdir())
    env = dict(os.environ, DXF_FARA_STANTA="1", DXF_NO_SYNC="1")
    r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=600)
    line = [l for l in r.stdout.splitlines() if l.startswith("REZ")]
    return line[0].split()[1:] if line else ["?"] * 4


def main():
    import tkinter as tk
    _tl = tk.Toplevel.__init__

    def tl_init(self, *a_, **k_):
        _tl(self, *a_, **k_)
        try:
            self.attributes("-alpha", 0.0)
        except Exception:
            pass
    tk.Toplevel.__init__ = tl_init
    import ezdxf
    import dxf_manager as M
    for n in ("showinfo", "showerror", "showwarning"):
        setattr(M.messagebox, n, lambda *a_, **k_: print("   [mesaj]", a_[1][:120] if len(a_) > 1 else a_))
    M.messagebox.askyesnocancel = lambda *a_, **k_: False
    M.messagebox.askyesno = lambda *a_, **k_: True
    os.environ["DXF_NO_SYNC"] = "1"
    WORK = tempfile.mkdtemp(prefix="stanta_")
    os.makedirs(IMG, exist_ok=True)
    a = M.App()
    a.attributes("-alpha", 0.0)
    a.update()
    btn = [w for w in a.panel_btns["db"].master.winfo_children()
           if w.winfo_class() == "TButton" and "Stanta" in str(w.cget("text"))]
    check("Stanta in DXF Manager: butonul ⚒ Stanta deasupra desenului si tutorialul in lista",
          btn and any(t[1].startswith("Stanta") for t in M.TUTORIALS))
    a.new_drawing()
    import stanta as S_
    a.demo_stanta(); a.update()
    a.open_stanta(); sd_ = a.stanta_dialog; a.update()
    r_ = sd_.res
    check(f"Stanta: piesa {len(r_['piece']['holes'])} gauri, arie {S_.fnum(r_['piece']['area'])} mm2; joc z = "
          f"{S_.fnum(r_['z'], 3)} (0,01 x 1 x 1,5 x sqrt(300) = 0,26)",
          len(r_["piece"]["holes"]) == 3 and abs(r_["z"] - 0.015 * math.sqrt(300)) < 1e-9
          and abs(r_["piece"]["area"] - (1500 + math.pi * 112.5 - math.pi * 34 - 60)) < 1e-6)
    check(f"Stanta: unghi {S_.fnum(r_['ang'])}, pas {S_.fnum(r_['p'])}, banda {S_.fnum(r_['B'])}, "
          f"{r_['nst']} pasi, folosire {S_.fnum(100 * r_['eta'], 1)}%",
          r_["ang"] == 90 and abs(r_["p"] - 31.2) < 1e-9 and abs(r_["B"] - 69.5) < 1e-9 and r_["nst"] == 2)
    Lt_ = 100 + 60 - 30 + math.pi * 31 + 32 + 31.2 + 1.5
    check(f"Stanta: F = {S_.fnum(r_['F'] / 1000)} kN (L x s x tau), presa {S_.fnum(r_['Fpresa'] / 1000, 1)} kN, "
          f"{len(r_['pilots'])} piloti, placa {S_.fnum(r_['PLx'])} x {S_.fnum(r_['PLy'])} x {S_.fnum(r_['Hd'])}",
          abs(r_["F"] - Lt_ * 1.5 * 300) < 1e-3 and len(r_["pilots"]) == 2 and not r_["errs"])
    S_.plan_png(r_, os.path.join(IMG, "stanta_banda.png"))
    S_.die_png(r_, os.path.join(IMG, "stanta_placa.png"))
    sd_.v["ang"].set("0"); sd_.apply()
    check(f"Stanta: unghi 0 -> pas {S_.fnum(sd_.res['p'])}, banda {S_.fnum(sd_.res['B'])}",
          abs(sd_.res["p"] - 66.2) < 1e-9 and abs(sd_.res["B"] - 34.5) < 1e-9)
    sd_.v["ang"].set("auto"); sd_.apply()
    sd_.tv.selection_set("P2"); sd_.move(1); a.update()
    st_ = {o_["id"]: o_["step"] for o_ in sd_.res["ops"]}
    check(f"Stanta: Perforare 2 mutata in pasul {st_['P2']} -> decuparea trece in pasul {st_['D']}",
          st_["P2"] == 2 and st_["D"] == 3 and not sd_.res["errs"])
    sd_.auto()
    fl_ = sd_.export(os.path.join(WORK, "stanta_exemplu"), ask=False) or []
    dz_ = ezdxf.readfile(os.path.join(WORK, "stanta_exemplu", "placa_taietoare.dxf"))
    cz_ = sorted(round(2 * e_.dxf.radius, 3) for e_ in dz_.modelspace().query("CIRCLE[layer=='DESCHIDERI']"))
    check(f"Stanta: export {len(fl_)} fisiere; placa taietoare Ø{cz_}", len(fl_) == 5 and cz_ == [6.26, 10.26])
    # numar de posturi cerut
    sd_.v["posturi"].set("3"); sd_.apply()
    st_ = {o_["id"]: o_["step"] for o_ in sd_.res["ops"]}
    check(f"Stanta: 3 posturi cerute -> {sd_.res['nst']} posturi, decuparea in postul {st_['D']}, pas gol "
          f"{sd_.res['empty']}", sd_.res["nst"] == 3 and st_["D"] == 3 and sd_.res["empty"] == [2] and not sd_.res["errs"])
    # simulare (progresiva automata, 2 posturi)
    sd_.v["posturi"].set("auto"); sd_.apply()
    r_ = sd_.res
    f_ = [S_.sim_stroke(r_, k_)["F"] for k_ in (1, 2, 3)]
    check(f"Simulare: forta pe curse {[S_.fnum(x_ / 1000, 1) for x_ in f_]} kN (cursa 1 fara decupare), prima piesa "
          f"la cursa {r_['dec_step']}, excentricitate cursa 1 = {S_.fnum(S_.sim_stroke(r_, 1)['ecc'], 1)} mm",
          f_[0] < f_[1] == f_[2] and abs(f_[1] - r_["F"]) < 1e-6 and S_.sim_stroke(r_, 1)["pieces"] == 0
          and S_.sim_stroke(r_, 3)["pieces"] == 2)
    sm_ = sd_.open_sim(); a.update()
    sm_.speed.set("rapida"); sm_.stroke()
    import time as _t
    t0_ = _t.time()
    while sm_._frames and _t.time() - t0_ < 30:
        a.update(); _t.sleep(0.01)
    check(f"Simulare: fereastra, o cursa animata -> cursa {sm_.n}", sm_.n == 2 and not sm_._frames)
    S_.sim_png(r_, os.path.join(IMG, "stanta_simulare.png"), 2, 1.0, True, 0.5)
    sm_.close()
    # 1 post, presa automata (Mossini): stanta combinata cu banda
    sd_.v["posturi"].set("1"); sd_.v["presa"].set(S_.PRESE[0]); sd_.apply()
    rc_ = sd_.res
    check(f"1 post automat: toate operatiile in postul 1, banda {S_.fnum(rc_['B'])} (fara cutit), presa "
          f"{S_.fnum(rc_['Fpresa'] / 1000, 1)} kN = 1,3 (F + Fe), Fa {S_.fnum(rc_['Fa'] / 1000, 2)} kN la revenire",
          rc_["comb"] and all(o_["step"] == 1 for o_ in rc_["ops"]) and rc_["kw"] == 0 and abs(rc_["B"] - 68) < 1e-9
          and abs(rc_["Fpresa"] - 1.3 * (rc_["F"] + rc_["Fe"])) < 1e-6 and rc_["Fa"] > 0)
    fl_ = sd_.export(os.path.join(WORK, "comb_auto"), ask=False) or []
    pm_ = ezdxf.readfile(os.path.join(WORK, "comb_auto", "poanson_matrita.dxf")).modelspace()
    ar_ = ezdxf.readfile(os.path.join(WORK, "comb_auto", "aruncator.dxf")).modelspace()
    c1_ = sorted(round(2 * e_.dxf.radius, 3) for e_ in pm_.query("CIRCLE"))
    c2_ = sorted(round(2 * e_.dxf.radius, 3) for e_ in ar_.query("CIRCLE"))
    check(f"1 post automat: {', '.join(os.path.basename(f_) for f_ in fl_)}; poanson-matrita Ø{c1_}, aruncator Ø{c2_}",
          len(fl_) == 6 and c1_ == [6.26, 10.26] and c2_ == [6.0, 10.0])
    S_.sim_png(rc_, os.path.join(IMG, "stanta_combinata.png"), 2, 1.0, True, 0.8)
    # 1 post, presa manuala: semifabricat individual
    sd_.v["presa"].set(S_.PRESE[1]); sd_.v["Fnom"].set("150"); sd_.apply()
    rm_ = sd_.res
    check(f"1 post manual: semifabricat {S_.fnum(rm_['p'])} x {S_.fnum(rm_['B'])} (65 x 30 + 2 x 1,5), unghi "
          f"{S_.fnum(rm_['ang'])}, folosire {S_.fnum(100 * rm_['eta'], 1)}%, presa {S_.fnum(rm_['Fpresa'] / 1000, 1)} kN "
          "= 1,3 (F + Fe + Fa); peste 150 kN -> avertisment",
          rm_["blank"] and rm_["p"] == 68 and rm_["B"] == 33 and rm_["ang"] == 0
          and abs(rm_["Fpresa"] - 1.3 * (rm_["F"] + rm_["Fe"] + rm_["Fa"])) < 1e-6
          and any("forta nominala" in w_ for w_ in rm_["warn"]) and len(rm_["pins"]) == 3)
    fl_ = sd_.export(os.path.join(WORK, "comb_man"), ask=False) or []
    check(f"1 post manual: {', '.join(os.path.basename(f_) for f_ in fl_)}",
          len(fl_) == 6 and os.path.basename(fl_[0]) == "semifabricat.dxf")
    S_.plan_png(rm_, os.path.join(IMG, "stanta_semifabricat.png"))
    S_.sim_png(rm_, os.path.join(IMG, "stanta_manuala.png"), 2, 1.0, True, 0.5)
    sd_.v["posturi"].set("auto"); sd_.v["presa"].set(S_.PRESE[0]); sd_.v["Fnom"].set(""); sd_.apply()
    sd_.close(); a.modified = False


    # tutorialul (demonstratia) deseneaza piesa si deschide fereastra
    a.open_tutorials(); td = a.tut_dialog
    i_ = [t_[1] for t_ in M.TUTORIALS].index("Stanta progresiva de decupare")
    td.tree.selection_set(f"t{i_}"); a.update()
    a.modified = False
    td.demo(wait=0); a.update()
    d_ = getattr(a, "stanta_dialog", None)
    check(f"Stanta: tutorialul deseneaza piesa ({len(list(a.doc.modelspace()))} elemente) si calculeaza "
          f"(s = {d_.v['s'].get() if d_ else '?'})",
          len(list(a.doc.modelspace())) == 4 and d_ is not None and d_.res is not None and d_.v["s"].get() == "2")
    if d_ is not None:
        d_.close()
    td.close()
    a.modified = False
    a.destroy()
    shutil.rmtree(WORK, ignore_errors=True)
    b_, t_, at_, ok_ = doar_dxf()
    check(f"Varianta doar DXF: buton {b_}, tutorial {t_}, autotest 'modul neinclus' {at_}, autotest total OK {ok_}",
          (b_, t_, at_, ok_) == ("False", "False", "True", "True"))
    bad = [c for c in CHECKS if not c[1]]
    print(f"\nVerificari stanta: {len(CHECKS) - len(bad)}/{len(CHECKS)} corecte")
    return not bad


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
