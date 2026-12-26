"""Stanta Studio - proiectarea si simularea stantelor de decupare plana (progresive si combinate), inclusiv tole de
motoare si transformatoare.

Pornire:  python stanta_studio.py [piesa.dxf | proiect.stanta]
Verificare fara ecran:  python stanta_studio.py --autotest raport.txt
"""
import os
import sys
import json
import math
import time
import traceback

FROZEN = getattr(sys, "frozen", False)
BASE = os.path.dirname(sys.executable if FROZEN else os.path.abspath(__file__))
VERSIUNE = "2.3"
DATA_VERSIUNE = "26.12.2026"
AUTOR = "By eng Spirea Vasile"
TITLU = "Stanta Studio"

import stanta_calc as sc        # noqa: E402
import geom                     # noqa: E402
import tole                     # noqa: E402


# ============================================================ proiect (fisier .stanta = JSON)
def _segs_js(segs):
    return [dict(g, s=list(g["s"]), e=list(g["e"]), **({"c": list(g["c"])} if g["k"] == "A" else {})) for g in segs]


def _segs_py(js):
    out = []
    for g in js:
        h = {"k": g["k"], "s": tuple(g["s"]), "e": tuple(g["e"])}
        if g["k"] == "A":
            h.update(c=tuple(g["c"]), R=float(g["R"]), ccw=bool(g["ccw"]))
        out.append(h)
    return out


def piece_to_js(pc):
    return dict(outer=_segs_js(pc["outer"]), holes=[_segs_js(h) for h in pc["holes"]],
                inner=[dict(outer=_segs_js(i["outer"]), holes=[_segs_js(h) for h in i["holes"]], host=i["host"],
                            area=i["area"]) for i in pc.get("inner", [])],
                area=pc["area"], area_main=pc.get("area_main", pc["area"]), area_outer=pc.get("area_outer", 0.0),
                warn=pc.get("warn", []))


def piece_from_js(js):
    return dict(outer=_segs_py(js["outer"]), holes=[_segs_py(h) for h in js["holes"]],
                inner=[dict(outer=_segs_py(i["outer"]), holes=[_segs_py(h) for h in i["holes"]], host=i["host"],
                            area=i["area"]) for i in js.get("inner", [])],
                area=js["area"], area_main=js.get("area_main", js["area"]), area_outer=js.get("area_outer", 0.0),
                warn=list(js.get("warn", [])))


def save_project(path, name, piece, prm, manual):
    data = dict(program=TITLU, versiune=VERSIUNE, nume=name, piesa=piece_to_js(piece), parametri=prm,
                pasi=manual or None)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)


def load_project(path):
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    prm = sc.params_default()
    prm.update(d.get("parametri") or {})
    return d.get("nume", "piesa"), piece_from_js(d["piesa"]), prm, d.get("pasi")


def recognized_summary(pc):
    """Ce operatii vor rezulta din desen (inainte de calcul): text scurt."""
    n_h = len(pc["holes"])
    rnd = sum(1 for h in pc["holes"] if sc.is_circle(h))
    notch = [sc.split_notches(h, False) for h in pc["holes"]]
    on = sc.split_notches(pc["outer"], True)
    parts = [f"{n_h} gauri ({rnd} rotunde, {n_h - rnd} profilate)"]
    nn = sum(len(q["notches"]) for q in notch if q)
    if nn:
        parts.append(f"{nn} crestaturi in {sum(1 for q in notch if q)} alezaj(e)")
    if on:
        parts.append(f"{len(on['notches'])} crestaturi pe conturul exterior")
    for i, ip in enumerate(pc.get("inner", [])):
        oi = sc.split_notches(ip["outer"], True)
        parts.append(f"piesa interioara {i + 1}: {len(ip['holes'])} gauri" +
                     (f", {len(oi['notches'])} crestaturi deschise" if oi else ""))
    return "; ".join(parts)


# ============================================================ baza de desene (DXF Manager)
def db_candidates():
    home = os.path.expanduser("~")
    c = [os.path.join(BASE, "..", "DXF_Manager", "desene.db"), os.path.join(home, "Desktop", "DXF_Manager", "desene.db"),
         os.path.join(home, "Desktop", "DXF_Manager_Portabil", "date", "desene.db"),
         os.path.join(home, "Desktop", "DXF_Laser", "date", "desene.db")]
    return [os.path.normpath(p) for p in c if os.path.isfile(p)]


def db_rows(db):
    import sqlite3
    con = sqlite3.connect(db)
    try:
        rows = con.execute("SELECT cod, denumire, fisier FROM desene ORDER BY cod").fetchall()
    finally:
        con.close()
    store = os.path.join(os.path.dirname(db), "desene")
    return [(r[0] or "", r[1] or "", os.path.join(store, r[2])) for r in rows]


# ============================================================ autotest (fara ecran)
def autotest(path, with_freecad=False):
    """Verificarile lente ruleaza in paralel (procese separate), fiecare cu rezultatele ei; raportul e unul singur."""
    import subprocess
    import tempfile
    groups = ["interfata", "interfata_tola", "export", "model_freecad", "rest", "calcul"] + (["freecad"] if with_freecad else [])
    d = tempfile.mkdtemp(prefix="stanta_test_")
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    run = []
    for g in groups:
        f = os.path.join(d, g + ".txt")
        run.append((g, f, subprocess.Popen([sys.executable, os.path.abspath(__file__), "--autotest-grup", g, f], env=env,
                                           cwd=BASE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))
    lines, ok = [], True
    for g, f, p in run:
        rc = p.wait()
        if os.path.isfile(f):
            with open(f, encoding="utf-8") as fh:
                lines.append(fh.read().rstrip())
        else:
            lines.append(f"EROARE grupul {g}: procesul s-a oprit fara raport (cod {rc})")
        ok = ok and rc == 0
    lines.append("TOTAL " + ("OK" if ok else "CU ERORI"))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return ok


def autotest_grup(group, path):
    lines, ok = [], True

    def chk(name, fn):
        nonlocal ok
        t = time.time()
        try:
            msg = fn()
            lines.append(f"OK    {name} ({time.time() - t:.1f} s){': ' + msg if msg else ''}")
        except Exception as ex:
            ok = False
            lines.append(f"EROARE {name}: {ex}\n{traceback.format_exc()}")

    class _Res(dict):
        """Rezultatele de baza, calculate cand e nevoie de ele in grupul curent."""
        def __missing__(self, k):
            {"demo": demo, "tola": tola}[k]()
            return self[k]
    st = _Res()

    def demo():
        r = sc.proiect(sc.piece_from_doc(sc.demo_doc()), sc.params_default())
        assert abs(r["p"] - 31.2) < 1e-6 and abs(r["B"] - 69.5) < 1e-6, (r["p"], r["B"])
        assert abs(r["F"] / 1000 - 131.44) < 0.01, r["F"]
        assert r["nst"] == 2 and not r["errs"], (r["nst"], r["errs"])
        st["demo"] = r
        return f"p {r['p']}, B {r['B']}, F {r['F'] / 1000:.2f} kN, {r['nst']} pasi"

    def tola():
        doc = tole.stator_doc(tole.stator_default())
        pc = sc.piece_from_doc(doc)
        assert len(pc["inner"]) == 1 and len(pc["inner"][0]["holes"]) == 29, "rotorul nu a fost recunoscut"
        prm = sc.params_default()
        prm.update(mat="Tabla electrotehnica (M400-50)", s=0.5, tau=360.0)
        r = sc.proiect(pc, prm)
        assert abs(r["z"] - 0.05) < 1e-9 and abs(r["j"] - 0.025) < 1e-9, ("joc", r["z"])   # tabla 0,5: z <= 0,06
        assert r["Hd"] == 30.0, ("placa taietoare", r["Hd"])
        kinds = {}
        for o in r["ops"]:
            kinds.setdefault(o["kind"], set()).add(o["step"])
        assert r["nst"] == 5 and not r["errs"], (r["nst"], r["errs"])
        assert sum(1 for o in r["ops"] if o["kind"] == "crest") == 40, "crestaturi"
        assert kinds["deci"] == {2} and kinds["dec"] == {5}, kinds
        assert len(r["pilots"]) == 2, "piloti in deseu"
        st["tola"] = r
        return f"{len(r['ops'])} operatii in {r['nst']} pasi, F {r['F'] / 1000:.0f} kN, placa {r['PLx']} x {r['PLy']}"

    def ei():
        prm = sc.params_default()
        prm.update(s=0.5, tau=360.0, hull=True)
        r = sc.proiect(sc.piece_from_doc(tole.ei_doc(dict(A=96.0, piece="E", dhole=6.0))), prm)
        assert any(o["kind"] == "crest" for o in r["ops"]) and not r["errs"], r["errs"]
        return f"tola E: {r['nst']} pasi, {sum(1 for o in r['ops'] if o['kind'] == 'crest')} ferestre crestate"

    def comb():
        prm = sc.params_default()
        prm.update(posturi=1)
        r = sc.proiect(sc.piece_from_doc(sc.demo_doc()), prm)
        assert r["comb"] and r["nst"] == 1 and r["con"] is not None
        return "stanta combinata"

    def manual():
        r = st["demo"]
        steps = {o["id"]: o["step"] for o in r["ops"]}
        pid = [o["id"] for o in r["ops"] if o["kind"] == "perf"][0]
        steps[pid] = 2
        steps["D1"] = 3
        r2 = sc.proiect(r["piece"], r["prm"] | {"knife": True, "pilots": True}, steps)
        assert r2["nst"] == 3 and not r2["errs"], (r2["nst"], r2["errs"])
        return "mutare manuala"

    def export():
        import tempfile
        d = tempfile.mkdtemp(prefix="stanta_")
        files = sc.export_all(st["tola"], d, "tola")
        segs = [pl["seg"] for pl in st["tola"]["con"]["plates"] if pl.get("seg")]
        assert segs and all(q[3] - q[2] <= sc.LSEG + 1e-6 for q in segs), ("segmente <= LSEG", segs)
        nseg = sum(1 for f in files if "placa_taietoare_s" in f)
        assert nseg >= 3, ("placa taietoare din segmente (1285 mm)", nseg)
        assert len(files) == 10 + nseg and all(os.path.getsize(f) > 0 for f in files), len(files)
        from pypdf import PdfReader
        pdf = [f for f in files if f.endswith(".pdf")][0]
        n = len(PdfReader(pdf).pages)
        assert n >= 3 + 10, ("pagini PDF (fisa + documentatia de executie)", n)
        sec = sc.section_doc(st["tola"], st["tola"]["con"])
        assert any(e.dxf.layer == "STIFTURI" for e in sec.modelspace()), "stifturi in sectiune"
        return f"{len(files)} fisiere, PDF {n} pagini (cu documentatia de executie)"

    def proj():
        import tempfile
        f = os.path.join(tempfile.mkdtemp(prefix="stanta_"), "t.stanta")
        r = st["tola"]
        save_project(f, "tola", r["piece"], r["prm"], None)
        n, pc, prm, _ = load_project(f)
        r2 = sc.proiect(pc, prm)
        assert abs(r2["F"] - r["F"]) < 1e-6 and r2["nst"] == r["nst"]
        return "salvare + citire"

    def v3d():
        import vizual3d as v3
        a = v3.assembly(st["demo"])
        m = v3.strip_mesh(st["demo"], 3)
        assert a and m is not None and m.n_points > 0
        return f"{len(a)} piese 3D"

    def fcmodel():
        import json
        import freecad_proiect as fp
        out = []
        for key in ("demo", "tola"):
            m = fp.build_model(st[key], key)
            json.dumps(m)
            kinds = {pt["draw"]["kind"] for pt in m["parts"] if pt.get("draw")}
            assert {"placa", "poanson", "banda"} <= kinds, kinds
            t = {h["t"] for h in m["hw"]}
            assert {"screw", "dowel", "column", "bush", "ejpin", "spring"} <= t, t
            nct = sum(1 for pt in m["parts"] if (pt.get("draw") or {}).get("contours"))
            assert nct >= 3, ("contururi cotate (poansoane + placi active)", nct)
            if key == "tola":
                pu = [pt for pt in m["parts"] if pt.get("draw") and pt["draw"]["kind"] == "poanson"
                      and pt["draw"].get("contours")]
                big = max(len(t["pos"]) for pt in pu for t in pt["draw"]["contours"])
                assert big >= 36, ("poansoanele identice (crestaturile statorului) = un singur reper", big)
            out.append(f"{key}: {len(m['parts'])} piese, {len(m['hw'])} elemente, {len(m['bom'])} pozitii, "
                       f"{nct} repere cu contur cotat")
        prm = sc.params_default()
        prm.update(posturi=1)
        m = fp.build_model(sc.proiect(sc.piece_from_doc(sc.demo_doc()), prm), "comb")
        t = {h["t"] for h in m["hw"]}
        assert {"spring", "shoulder", "rod"} <= t and any(pt["id"] == "ej" for pt in m["parts"]), t
        return "; ".join(out) + "; combinata: aruncator, arcuri, suruburi cu umar, tije"

    def wbcalc():
        import json
        import tempfile
        import wb_calc
        d = tempfile.mkdtemp(prefix="stanta_wb_")
        out = wb_calc.run({"cmd": "calc", "src": {"kind": "demo"}, "prm": {"lseg": "300", "zp": "auto"},
                           "result": os.path.join(d, "r.json")})
        assert out["ok"] and out["summary"]["nst"] == 2, out.get("error")
        m = json.load(open(out["model"], encoding="utf-8"))
        assert m["parts"] and m["hw"], "model"
        info = wb_calc.run({"cmd": "info"})
        assert len(info["materials"]) == len(sc.MATERIALE)
        for f_ in ("InitGui.py", "stante_wb.py", os.path.join("icons", "stante.svg")):
            assert os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "freecad_wb", "Stante", f_)), f_
        return f"workbench Stante: calcul {out['summary']['nst']} pasi, model {len(m['parts'])} piese"

    def freecad():
        import tempfile
        import freecad_proiect as fp
        if not fp.find_freecad():
            return "FreeCAD nu este instalat - sarit"
        d = tempfile.mkdtemp(prefix="stanta_fc_")
        out = fp.generate(st["demo"], d, "demo")
        from pypdf import PdfReader
        n = len(PdfReader(out["files"][2]).pages)
        assert n == out["pages"] >= 12 and os.path.getsize(out["files"][0]) > 0, (n, out["pages"])
        return f"{n} planse, FCStd + STEP + PDF"

    def notch():
        import crestare
        r = crestare.analiza(st["tola"]["piece"], 0.5, 360.0, 200)
        assert r and r[0]["Z"] == 36, r
        return f"crestare cu divizare: Z = {r[0]['Z']}, {r[0]['ang']:.3f} grade"

    def ghid():
        import test_ghid
        return test_ghid.run()

    def ghid_tola():
        import test_ghid
        return test_ghid.run("tola")

    def rigid():
        """Retinerea si rigiditatea: solutii cunoscute + proprietatile care trebuie respectate."""
        import numpy as np
        from scipy.sparse import diags
        from shapely.geometry import box
        import rigiditate as rg
        R = rg.Retea(100, 100, 24)                          # placa patrata rezemata pe contur: w = 0,00406 q a^4 / D
        K = R.matrice(rg._ke_placa(R.a, R.b), np.ones(len(R.el)), 3)
        f, d = np.zeros(R.nn * 3), np.zeros(R.nn * 3)
        np.add.at(f, R.el.ravel() * 3, -R.a * R.b / 4)
        d[::3] = np.where(np.abs(R.xy).max(1) > 100 - 1e-6, 1e9, 0)
        w = -rg._rezolva(K + diags(d).tocsc(), f)[::3].min() / 200 ** 4
        assert abs(w / 0.00406 - 1) < 0.01, ("sageata placii", w)
        I, A = rg.inertie_min(box(0, 0, 10, 4))
        assert abs(I - 10 * 64 / 12) < 1e-9 and abs(A - 40) < 1e-9, (I, A)
        r = st["demo"]
        ret, rig = r["ret"], r["rig"]
        assert ret["n"] == 2 and abs(ret["F"] - 2 * 0.055 * r["F"]) < 1, ret["F"]
        assert abs(sc.sim_impingere(r, 9) - ret["F"]) < 1e-6 and sc.sim_impingere(r, 1) < ret["F"], "impingerea pe curse"
        assert abs(r["Fpresa"] - sc.PRESS_K * (r["F"] + r["Fe"] + ret["F"])) < 1, "forta presei"
        assert rig["ok"] and rig["r"]["max"] <= 0.5 * r["j"] and rig["Hbi"] == r["con"]["Hbi"], rig["r"]["max"]
        t = st["tola"]
        assert t["rig"]["ok"] and t["con"]["Hbi"] > t["con"]["Hb"], ("placa de baza ingrosata", t["con"]["Hbi"])
        bi = [q for q in t["con"]["plates"] if q["key"] == "bi"][0]
        assert bi["H"] == t["con"]["Hbi"] and bi["z"] == (-bi["H"], 0.0) and abs(
            t["con"]["Hinch"] - t["con"]["Z"]["bs"][1] - bi["H"]) < 1e-9, "cotele placii de baza"
        thin = sc.proiect(t["piece"], dict(t["prm"], Hb=30.0))
        assert not thin["rig"]["ok"] and any("muchia taietoare" in q for q in thin["warn"]), "placa subtire neavertizata"
        full = sc.proiect(t["piece"], dict(t["prm"], masa="0"))
        assert full["con"]["Hbi"] <= t["con"]["Hbi"] and full["rig"]["r"]["sag"] < t["rig"]["r"]["sag"], "masa plina"
        slim = sc.proiect(r["piece"], dict(r["prm"], tau=6000.0))       # forta uriasa: flambajul trebuie semnalat
        assert any(q.startswith("Flambaj") for q in slim["warn"]), min(v["c"] for v in slim["rig"]["pu"].values())
        return (f"placa {w:.5f} (teorie 0,00406); exemplu: muchia {rig['r']['max']:.3f} din j {r['j']:.3f}; tola: baza "
                f"{t['con']['Hbi']:.0f} mm")

    def simul():
        import json
        import simulare
        from shapely.geometry import box
        out = []
        for key in ("demo", "tola"):
            r = st[key]
            d = simulare.date_sim(r)
            json.dumps(d)
            k = len(d["banda"]) + 3                             # ce iese pe un pas + scheletul ramas = banda pe un pas
            x = (r["nst"] - 0.5) * r["p"]
            left = sc.sim_strip(r, k, 1.0, True).intersection(box(x, -9, x + r["p"], 1e4)).area
            cut = sum(g.area for g in simulare.decupaje(r).values())
            assert abs(cut + left - r["p"] * r["B"]) < 0.01, (cut, left, r["p"] * r["B"])
            assert len(d["ops"]) == len(r["ops"]) and all(o["m"]["t"] for o in d["ops"]), "forme goale"
            out.append(f"{key}: {len(d['ops'])} feluri de bucati, bilant exact")
        return "; ".join(out)

    def variante():
        pc = sc.piece_from_doc(sc.demo_doc())
        r = st["demo"]
        V = sc.strip_variants(pc, r["a"], r["b"], r["kw"])
        assert abs(V[0]["p"] - r["p"]) < 1e-6 and abs(V[0]["B"] - r["B"]) < 1e-6, "prima varianta = cea calculata"
        assert len(V) >= 2 and all(q["p"] * q["B"] >= V[0]["p"] * V[0]["B"] - 1e-6 for q in V), "ordinea"
        r2 = sc.proiect(pc, dict(sc.params_default(), ang=V[1]["ang"]))
        assert abs(r2["p"] - V[1]["p"]) < 1e-6 and abs(r2["eta"] - V[1]["eta"]) < 1e-9, "varianta aleasa"
        return ", ".join(f"{q['ang']} grade: {100 * q['eta']:.1f}%" for q in V)

    tests = {"interfata": (("interfata ghidata", ghid),),
             "interfata_tola": (("interfata ghidata: tola", ghid_tola),), "export": (("export DXF + PDF", export),),
             "model_freecad": (("model FreeCAD", fcmodel),), "freecad": (("proiect FreeCAD (FreeCAD real)", freecad),),
             "calcul": (("retinere, sageata, flambaj", rigid), ("simulare: bilantul materialului", simul)),
             "rest": (("stanta progresiva (exemplu)", demo), ("variante de asezare", variante),
                      ("tola stator + rotor", tola), ("tola E transformator", ei), ("stanta combinata", comb),
                      ("pasi mutati manual", manual), ("proiect .stanta", proj), ("model 3D", v3d),
                      ("crestare cu divizare", notch), ("workbench FreeCAD (puntea de calcul)", wbcalc))}
    for n, f in tests[group]:
        chk(n, f)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return ok


# ============================================================ interfata
def main(argv):
    if len(argv) > 2 and argv[1] == "--autotest":
        sys.exit(0 if autotest(argv[2], "--freecad" in argv) else 1)
    if len(argv) > 3 and argv[1] == "--autotest-grup":
        sys.exit(0 if autotest_grup(argv[2], argv[3]) else 1)
    from gui import run
    run(argv)


if __name__ == "__main__":
    main(sys.argv)
