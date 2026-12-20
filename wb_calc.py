# -*- coding: utf-8 -*-
"""Stanta Studio - puntea de calcul pentru workbench-ul FreeCAD "Stante".

FreeCAD are Python-ul lui (fara ezdxf), asa ca workbench-ul porneste acest script cu Python-ul sistemului:
    python wb_calc.py cerere.json
cerere = {cmd: info | calc | desene | export, src: {kind: demo|tola|ei|dxf|stanta, path}, prm: {...}, name, out,
          result: fisierul raspunsului}
Pe iesire se scriu linii "@@ mesaj" (progres); raspunsul complet merge in fisierul "result" (JSON).
"""
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def say(msg):
    print("@@ " + str(msg), flush=True)


def _num(v):
    return None if v in (None, "", "auto") else float(v)


def load_piece(src):
    """Piesa ceruta -> (piesa, nume implicit, parametri din proiect, pasi mutati manual)."""
    import stanta_calc as sc
    kind = src.get("kind", "demo")
    if kind == "demo":
        return sc.piece_from_doc(sc.demo_doc()), "exemplu", {}, None
    if kind == "tola":
        import tole
        return (sc.piece_from_doc(tole.stator_doc(tole.stator_default())), "tola_stator",
                dict(mat="Tabla electrotehnica (M400-50)", s=0.5, tau=360.0), None)
    if kind == "ei":
        import tole
        return (sc.piece_from_doc(tole.ei_doc(dict(A=96.0, piece="E", dhole=6.0))), "tola_E96",
                dict(mat="Tabla electrotehnica (M400-50)", s=0.5, tau=360.0, hull=True), None)
    path = src.get("path") or ""
    if not os.path.isfile(path):
        raise ValueError(f"Fisierul nu exista: {path}")
    name = os.path.splitext(os.path.basename(path))[0]
    if kind == "stanta":
        import stanta_studio as st
        n, pc, prm, manual = st.load_project(path)
        return pc, n or name, prm, manual
    return sc.piece_from_file(path), name, {}, None


def params(base, over):
    import stanta_calc as sc
    prm = sc.params_default()
    prm.update(base)
    for k, v in (over or {}).items():
        if k in ("zp", "Hd", "lseg", "Fnom", "a", "b", "kw", "dmin"):
            prm[k] = _num(v)
        elif k == "posturi":
            prm[k] = None if v in (None, "", "auto", 0) else int(v)
        elif k == "mat":
            prm["mat"] = v
            m = sc.material(v)
            if m:
                prm["tau"], prm["rho"] = m[1], m[2]
        else:
            prm[k] = v
    return prm


def summary(res):
    """Rezumatul pentru panoul din FreeCAD."""
    import stanta_calc as sc
    con = res.get("con") or {}
    ops = [dict(id=o["id"], kind=sc.OP_KINDS.get(o["kind"], o["kind"]), step=o["step"], F=round(o["F"] / 1000, 2))
           for o in res["ops"]]
    plates = [dict(title=pl["title"], H=pl["H"],
                   dims=f"{sc.fnum(2 * pl['X'] if pl['X'] is not None else res['PLx'])} x "
                        f"{sc.fnum(2 * pl['Y'] if pl['Y'] is not None else res['PLy'])} x {sc.fnum(pl['H'])}",
                   mat=pl["mat"]) for pl in con.get("plates", [])]
    return dict(nst=res["nst"], comb=bool(res.get("comb")), p=res["p"], B=res["B"], F=res["F"] / 1000,
                Fpresa=res["Fpresa"] / 1000, PL=[res["PLx"], res["PLy"]], Hd=res["Hd"], z=res["z"], j=res["j"],
                mat=res["prm"]["mat"], s=res["prm"]["s"], ops=ops, plates=plates,
                screws=[list(x) for x in con.get("screws", [])], Hinch=con.get("Hinch"),
                warn=list(dict.fromkeys(list(res.get("warn", [])) + list(con.get("warn", [])))),
                errs=list(res.get("errs", [])))


def materials():
    import stanta_calc as sc
    return [m[0] for m in sc.MATERIALE]


def run(req):
    import stanta_calc as sc
    cmd = req.get("cmd", "calc")
    if cmd == "info":
        d = sc.params_default()
        return dict(materials=materials(), defaults=dict(Hd=sc.HD_PRACTIC, lseg=sc.LSEG, s=d["s"], mat=d["mat"]))
    say("Citesc piesa ...")
    pc, name0, base, manual = load_piece(req.get("src") or {})
    name = req.get("name") or name0
    prm = params(base, req.get("prm"))
    say("Calculez stanta (operatii, pasi, constructie) ...")
    t0 = time.time()
    res = sc.proiect(pc, prm, manual) if manual else sc.proiect(pc, prm)
    if res.get("errs"):
        return dict(ok=False, summary=summary(res), error="\n".join(res["errs"]))
    say(f"  {res['nst']} pasi, {len(res['ops'])} operatii, F = {sc.fnum(res['F'] / 1000, 1)} kN "
        f"({time.time() - t0:.1f} s)")
    out = dict(ok=True, name=name, summary=summary(res), prm={k: v for k, v in prm.items()
                                                             if isinstance(v, (int, float, str, bool, type(None)))})
    if cmd == "calc":
        import freecad_proiect as fp
        say("Pregatesc modelul 3D ...")
        model = fp.build_model(res, name)
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
        model["meta"]["out"] = None
        model["meta"]["safe"] = safe
        mpath = os.path.splitext(req["result"])[0] + "_model.json"
        with open(mpath, "w", encoding="utf-8") as fh:
            json.dump(model, fh)
        out["model"] = mpath
    elif cmd == "desene":
        import freecad_proiect as fp
        folder = req.get("out") or os.path.join(os.path.expanduser("~"), "Documents", f"stanta_{name}_freecad")
        r = fp.generate(res, folder, name, log=say, colors=False)
        out.update(files=r["files"], pages=r["pages"], folder=folder)
    elif cmd == "export":
        folder = req.get("out") or os.path.join(os.path.expanduser("~"), "Documents", f"stanta_{name}")
        say("Scriu DXF-urile si fisa de calcul ...")
        out.update(files=sc.export_all(res, folder, name), folder=folder)
    return out


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    req = json.load(open(argv[1], encoding="utf-8"))
    try:
        out = run(req)
    except Exception as ex:
        out = dict(ok=False, error=f"{ex}", trace=traceback.format_exc())
    with open(req["result"], "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    say("GATA" if out.get("ok", True) else "EROARE: " + str(out.get("error", ""))[:300])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
