# -*- coding: utf-8 -*-
"""Stanta Studio - puntea de calcul pentru workbench-ul FreeCAD "Stante".

FreeCAD are Python-ul lui (fara ezdxf), asa ca workbench-ul porneste acest script cu Python-ul sistemului:
    python wb_calc.py cerere.json      (o singura cerere)
    python wb_calc.py --server         (ramane pornit: cate o cerere JSON pe linie, la intrare)
cerere = {cmd: info | plan | variants | calc | desene | export | save, src: {kind: demo|tola|ei|dxf|stanta|segs, path,
          segs}, prm: {...}, steps: {id: pas} | null, name, out, result: fisierul raspunsului}
  plan = rapid, fara constructia stantei: geometria benzii si a piesei, pentru desenul din FreeCAD.
Pe iesire se scriu linii "@@ mesaj" (progres); raspunsul complet merge in fisierul "result" (JSON), iar la --server
intr-o linie "@@R {...}".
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
    if kind == "segs":                        # contururile luate din FreeCAD (schita, fata unei piese)
        import stanta_studio as st
        return sc.piece_from_contours([st._segs_py(c) for c in src["segs"]]), src.get("name") or "piesa", {}, None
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
    import rigiditate
    import stanta_calc as sc
    prm = sc.params_default()
    prm.update(base)
    for k, v in (over or {}).items():
        if k in ("zp", "Hd", "lseg", "Fnom", "a", "b", "kw", "dmin", "ang", "h", "alfa", "Hb", "kr"):
            prm[k] = _num(v)
        elif k == "masa":
            prm[k] = str(v).strip() or None if v else None
            rigiditate.masa_xy(prm[k])                        # scriere gresita = eroare pe loc
        elif k == "posturi":
            prm[k] = None if v in (None, "", "auto", 0) else int(v)
        elif k in ("s", "tau", "ke"):
            prm[k] = float(v)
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
    con, rig = res.get("con") or {}, res.get("rig")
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
                rig=dict(Hbi=rig["Hbi"], max=rig["r"]["max"], adm=rig["adm"], sag=rig["r"]["sag"], ok=rig["ok"],
                         n=res["ret"]["n"], Fi=res["ret"]["F"] / 1000) if rig and rig["r"] else None,
                errs=list(res.get("errs", [])))


def materials():
    import stanta_calc as sc
    return [m[0] for m in sc.MATERIALE]


def _pts(segs, deg=4.0):
    import stanta_calc as sc
    return [[round(x, 4), round(y, 4)] for x, y in sc.segs_pts(segs, deg)]


def plan_view(res, pc):
    """Geometria pentru desenul din FreeCAD: banda, operatiile (in pasul 1, se deplaseaza cu p) si piesa."""
    import stanta_calc as sc
    import stanta_studio as st
    from shapely import affinity
    ops = []
    for o in res["ops"]:
        pts = _pts(o["cut"] if o["kind"] != "cutit" else o["punch"])
        if o["kind"] == "cutit":
            pts = [[x, min(y, res["B"])] for x, y in pts]
        ops.append(dict(id=o["id"], name=o["name"], kind=o["kind"], step=o["step"], after=list(o.get("after", [])),
                        grp=o.get("grp", ""), L=o["L"], F=o["F"] / 1000, desc=o["desc"], pts=pts))
    thin = []                       # perechile prea apropiate in placa, dupa diferenta dintre pasi (pentru mutari)
    if not res["comb"]:
        P = {o["id"]: sc._opening_poly(o, 1) for o in res["ops"]}
        q = [(o["id"], P[o["id"]], P[o["id"]].bounds) for o in res["ops"]]
        for i in range(len(q)):
            for j in range(i + 1, len(q)):
                a, b = q[i][2], q[j][2]
                if max(a[1] - b[3], b[1] - a[3]) >= res["dmin"]:
                    continue
                for dk in range(-sc.MAX_STEPS, sc.MAX_STEPS + 1):
                    t = dk * res["p"]
                    if max(a[0] - b[2] - t, b[0] + t - a[2]) >= res["dmin"]:
                        continue
                    d = q[i][1].distance(affinity.translate(q[j][1], t))
                    if d < res["dmin"] - 1e-6:
                        thin.append([q[i][0], q[j][0], dk, round(d, 3)])
    x0, y0, x1, y1 = sc.segs_bbox(pc["outer"])

    def hole(h):
        q = sc.segs_bbox(h)
        return dict(pts=_pts(h), d=round(q[2] - q[0], 3) if sc.is_circle(h) else None,
                    c=[(q[0] + q[2]) / 2, (q[1] + q[3]) / 2])
    piece = dict(outer=_pts(pc["outer"]), holes=[hole(h) for h in pc["holes"]],
                 inner=[dict(outer=_pts(i["outer"]), holes=[_pts(h) for h in i["holes"]])
                        for i in pc.get("inner", [])], bbox=[x0, y0, x1, y1], rec=st.recognized_summary(pc))
    return dict(p=res["p"], B=res["B"], nst=res["nst"], kw=res["kw"], ang=res["ang"], eta=res["eta"], a=res["a"],
                b=res["b"], comb=bool(res["comb"]), blank=bool(res["blank"]), cp=list(res["cp"]), dec_step=res["dec_step"],
                thin=thin,                 strip=[[float(x), float(y)] for x, y in sc.strip_outline(res)], ops=ops, piece=piece,
                pilots=[dict(c=list(q["c"]), d=q["d"]) for q in res["pilots"]], max_steps=sc.MAX_STEPS)


_CACHE = {}                     # la --server: ultima piesa citita si ultimul calcul complet


def _piece_cached(src):
    p = src.get("path") or ""
    key = json.dumps(src, sort_keys=True) + (str(os.path.getmtime(p)) if p and os.path.isfile(p) else "")
    if _CACHE.get("pkey") != key:
        _CACHE.update(piece=load_piece(src), pkey=key, rkey=None)
    return _CACHE["piece"], key


def _res_cached(pc, pkey, prm, steps, cons):
    import stanta_calc as sc
    key = json.dumps([pkey, prm, steps], sort_keys=True, default=str)
    if _CACHE.get("rkey") != key or (cons and not _CACHE.get("rcons")):
        _CACHE.update(res=sc.proiect(pc, prm, steps, cons=cons), rkey=key, rcons=cons)
    return _CACHE["res"]


def run(req):
    import stanta_calc as sc
    cmd = req.get("cmd", "calc")
    if cmd == "info":
        d = sc.params_default()
        return dict(ok=True, materials=materials(), alt=sc.ALT_MATERIAL, taus=[m[1] for m in sc.MATERIALE],
                    coloane=[list(c[:2]) for c in sc.COLOANE], prese=list(sc.PRESE), max_steps=sc.MAX_STEPS, defaults=dict(Hd=sc.HD_PRACTIC, lseg=sc.LSEG, s=d["s"], mat=d["mat"]))
    say("Citesc piesa ...")
    (pc, name0, base, manual), pkey = _piece_cached(req.get("src") or {})
    name = req.get("name") or name0
    prm = params(base, req.get("prm"))
    if "steps" in req:                        # pasii mutati in FreeCAD (None = propunerea programului)
        manual = req["steps"]
    say("Calculez " + ("banda si pasii ..." if cmd in ("plan", "variants") else
                       "stanta (operatii, pasi, constructie) ..."))
    t0 = time.time()
    res = _res_cached(pc, pkey, prm, manual or None, cmd not in ("plan", "variants", "save"))
    if cmd == "plan":
        return dict(ok=True, name=name, summary=summary(res), view=plan_view(res, pc), steps=manual or None,
                    prm={k: v for k, v in prm.items() if isinstance(v, (int, float, str, bool, type(None)))})
    if cmd == "variants":
        if res["blank"]:
            return dict(ok=True, variants=[])
        V = sc.strip_variants(pc, res["a"], res["b"], res["kw"])
        return dict(ok=True, b=res["b"], variants=[
            dict(ang=L["ang"], p=L["p"], B=L["B"], W=L["W"], eta=L["eta"], pts=_pts(sc.segs_xform(pc["outer"], L["ang"]), 8),
                 g=L["p"] * L["B"] * prm["s"] * prm.get("rho", 7.85) * 1e-3) for L in V])
    if cmd == "save":
        import stanta_studio as st
        st.save_project(req["out"], name, pc, prm, manual or None)
        return dict(ok=True, path=req["out"])
    if cmd == "sim":
        import simulare
        path = os.path.splitext(req["result"])[0] + "_sim.json"
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(simulare.date_sim(res), fh)
        return dict(ok=True, sim=path)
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


def server():
    """Raspunde la cereri pana se inchide intrarea; bibliotecile se incarca o singura data."""
    import stanta_calc                                      # noqa: F401
    say("pornit")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            out = run(json.loads(line))
        except Exception as ex:
            out = dict(ok=False, error=f"{ex}", trace=traceback.format_exc())
        print("@@R " + json.dumps(out), flush=True)
    return 0


def main(argv):
    if len(argv) > 1 and argv[1] == "--server":
        return server()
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
