"""Stanta Studio - proiectul FreeCAD al stantei.

Partea din aplicatie (Python-ul obisnuit): descrie stanta calculata (piesele ca extrudari de contururi exacte +
gauri, elementele de asamblare, lista de componenta, ce se deseneaza pe fiecare plansa) intr-un fisier JSON si
porneste FreeCAD cu scriptul `fc_stanta.py`, care construieste modelul 3D si desenele TechDraw (A3 / A4 cu cartus),
apoi le exporta. Rezultatul, in folderul ales:
  <nume>.FCStd                - modelul 3D complet + plansele TechDraw (se deschide si se modifica in FreeCAD)
  <nume>.step                 - ansamblul 3D (pentru alte programe CAD)
  desene_freecad.pdf          - toate plansele (ansamblu, lista de componenta, banda, placi, poansoane)
  desene_freecad\\*.dxf        - fiecare plansa ca DXF
"""
import datetime
import glob
import json
import math
import os
import subprocess
import time

import stanta_calc as sc

HERE = os.path.dirname(os.path.abspath(__file__))
FC_SCRIPT = os.path.join(HERE, "fc_stanta.py")
FC_CULORI = os.path.join(HERE, "fc_culori.py")

COL = {"baza": "#5b6670", "activa": "#b8c2cc", "ghidare": "#8fa3b5", "rigla": "#7c8a96", "presiune": "#9aa7b3",
       "poanson": "#e0a63a", "coloana": "#dfe6ec", "bucsa": "#c9a227", "banda": "#c8ccd2", "piesa": "#3fa34d",
       "piesa2": "#2b8fc4", "aruncator": "#d07a52", "desprinz": "#8e9b6a", "surub": "#3b3f45", "stift": "#c7ccd1",
       "arc": "#c0392b", "tija": "#a0a8b0", "stiftej": "#e8d36a", "pilot": "#ff8c2a"}
CONTUR_PL = ("pt", "m", "pm", "pg", "pp", "ds")     # placile cu planse de contur cotat
COLMAP = {"bi": "baza", "bs": "baza", "pt": "activa", "m": "activa", "pm": "activa", "pg": "ghidare", "rg": "rigla",
          "pr": "presiune", "pp": "ghidare", "ds": "desprinz", "ej": "aruncator"}
UPPER_PROG = {"bs", "pr", "pp"}
UPPER_COMB = {"bs", "pr", "pp", "m", "ej"}
MAX_REL3D = 12          # peste atatea deschideri, degajarea (zecimi de mm) nu se mai modeleaza in 3D


# ============================================================ FreeCAD pe calculator
def find_freecad(console=False):
    """Calea catre freecad.exe (sau freecadcmd.exe, consola) din cea mai noua versiune instalata, sau None."""
    exe = "freecadcmd.exe" if console else "freecad.exe"
    env = os.environ.get("STANTA_FREECAD")
    if env and os.path.isfile(env):
        alt = os.path.join(os.path.dirname(env), exe)
        return alt if os.path.isfile(alt) else env
    cands = []
    for root in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", ""),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        if root:
            cands += glob.glob(os.path.join(root, "FreeCAD*", "bin", exe))
    if not cands:
        return None

    def ver(p):
        nums = [int(x) for x in "".join(c if c.isdigit() else " " for c in p.split(os.sep)[-3]).split()]
        return nums or [0]
    return sorted(cands, key=ver)[-1]


# ============================================================ serializare
def _segs(segs):
    out = []
    for g in segs:
        h = {"k": g["k"], "s": [float(g["s"][0]), float(g["s"][1])], "e": [float(g["e"][0]), float(g["e"][1])]}
        if g["k"] == "A":
            h.update(c=[float(g["c"][0]), float(g["c"][1])], R=float(g["R"]), ccw=bool(g["ccw"]))
        out.append(h)
    return out


def _circ3(a, b, c):
    ax, ay = a
    bx, by = b
    cx, cy = c
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return None
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    return ux, uy, math.hypot(ax - ux, ay - uy)


def _fit_arcs(P, tol=0.003):
    """Poligon inchis (puncte) -> linii + arce (punctele unui arc din shapely stau exact pe cerc): un contur de
    crestatura scade de la ~150 de segmente la cateva elemente (desenele FreeCAD raman calculabile)."""
    n = len(P)
    if n < 6:
        return None
    # pornire dintr-un colt (schimbare mare de directie), nu din mijlocul unui arc
    def turn(i):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        u = math.atan2(b[1] - a[1], b[0] - a[0])
        v = math.atan2(c[1] - b[1], c[0] - b[0])
        return abs((v - u + math.pi) % (2 * math.pi) - math.pi)
    k0 = max(range(n), key=turn)
    Q = P[k0:] + P[:k0] + [P[k0]]
    m = len(Q) - 1
    out, i = [], 0

    def line_ok(i, j):
        (x0, y0), (x1, y1) = Q[i], Q[j]
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-9:
            return False
        return all(abs((x1 - x0) * (y0 - Q[k][1]) - (x0 - Q[k][0]) * (y1 - y0)) / L <= tol for k in range(i + 1, j))

    def arc_ok(i, j):
        if j - i < 3:
            return None
        c = _circ3(Q[i], Q[(i + j) // 2], Q[j])
        if c is None or c[2] > 1e4:
            return None
        ux, uy, R = c
        if any(abs(math.hypot(Q[k][0] - ux, Q[k][1] - uy) - R) > tol for k in range(i, j + 1)):
            return None
        sg = None
        for k in range(i, j):
            cr = (Q[k][0] - ux) * (Q[k + 1][1] - uy) - (Q[k][1] - uy) * (Q[k + 1][0] - ux)
            if sg is None:
                sg = cr > 0
            elif (cr > 0) != sg:
                return None
        # pasi mici (poligonul aproximeaza un arc, nu coarde lungi intamplator pe un cerc), total < 350 grade
        tot, steps = 0.0, []
        for k in range(i, j):
            a0 = math.atan2(Q[k][1] - uy, Q[k][0] - ux)
            a1 = math.atan2(Q[k + 1][1] - uy, Q[k + 1][0] - ux)
            st = abs((a1 - a0 + math.pi) % (2 * math.pi) - math.pi)
            if st > math.radians(12) or R * (1 - math.cos(st / 2)) > 0.012:
                return None
            steps.append(st)
            tot += st
        inner = steps[1:-1] or steps
        med = sorted(inner)[len(inner) // 2]
        if max(inner) > 3 * med + 1e-9 or tot > math.radians(350):
            return None
        return (ux, uy, R, sg)

    while i < m:
        j = i + 1
        best = ("L", j, None)
        jj = i + 1
        while jj + 1 <= m and line_ok(i, jj + 1):
            jj += 1
        if jj > j:
            best = ("L", jj, None)
        ja = None
        k = i + 3
        while k <= m:
            a = arc_ok(i, k)
            if a is None:
                break
            ja = (k, a)
            k += 1
        if ja and ja[0] > best[1]:
            best = ("A", ja[0], ja[1])
        kind, j, a = best
        s_, e_ = tuple(Q[i]), tuple(Q[j])
        if kind == "L":
            out.append({"k": "L", "s": s_, "e": e_})
        else:
            out.append({"k": "A", "s": s_, "e": e_, "c": (a[0], a[1]), "R": a[2], "ccw": bool(a[3])})
        i = j
    return out


def _clean_lines(segs):
    """Lant numai din segmente scurte (crestaturi taiate din poligoane shapely): reparat daca se autointersecteaza
    si refacut din linii + arce (altfel FreeCAD ar avea sute de fete minuscule pe placa, imposibil de desenat)."""
    from shapely.geometry import Polygon
    P = Polygon(sc.segs_pts(segs))
    if not P.is_valid:
        P = P.buffer(0)
        if P.geom_type != "Polygon":
            P = max(P.geoms, key=lambda g: g.area)
    c = list(P.exterior.coords)[:-1]
    q = [c[0]]
    for p in c[1:]:
        if math.dist(p, q[-1]) > 1e-6:
            q.append(p)
    try:
        fit = _fit_arcs(q)
    except Exception:
        fit = None
    if fit and len(fit) < len(q):
        return fit
    P = P.simplify(0.001, preserve_topology=True)
    c = list(P.exterior.coords)[:-1]
    return [{"k": "L", "s": tuple(c[i]), "e": tuple(c[(i + 1) % len(c)])} for i in range(len(c))]


def _loop(segs):
    """Contur: elementele exacte (linii + arce) si, de rezerva, poligonul (daca lantul nu se inchide in FreeCAD)."""
    if len(segs) > 24 and all(g["k"] == "L" for g in segs):
        segs = _despike(_clean_lines(segs))
    return {"segs": _segs(segs), "pts": [[round(x, 5), round(y, 5)] for x, y in sc.segs_pts(segs, 2.0)]}


def _ptloop(pts):
    """Poligon din shapely (banda, piesa) -> contur cu arce refacute, ca la crestaturi."""
    P = [tuple(map(float, q)) for q in pts]
    if len(P) > 24:
        segs = [{"k": "L", "s": P[i], "e": P[(i + 1) % len(P)]} for i in range(len(P))]
        try:
            return _loop(segs)
        except Exception:
            pass
    return {"pts": [list(q) for q in P]}


def _ploops(G):
    """Poligon / multipoligon shapely -> [(exterior, [goluri])] ca liste de puncte."""
    out = []
    for P in getattr(G, "geoms", [G]):
        if P.geom_type != "Polygon" or P.is_empty or P.area < 1e-6:
            continue
        out.append(([list(map(float, q)) for q in P.exterior.coords[:-1]],
                    [[list(map(float, q)) for q in r.coords[:-1]] for r in P.interiors]))
    return out


def _hex(c):
    c = c.lstrip("#")
    return [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def _feat_ops(f, z0, z1):
    """Gaura de prindere -> operatii de taiere (cilindri)."""
    k, x, y, d = f["kind"], f["x"], f["y"], f["d"]
    E = 1.0
    dp = f.get("dp")
    cyl = lambda dd, a, b: {"op": "cyl", "cut": True, "x": x, "y": y, "d": float(dd), "z": [a, b]}
    if k == "dowel" and dp and f["hidden"]:              # stift orb, de jos
        return [cyl(d, z0 - E, z0 + dp)]
    if k in ("thru", "dowel", "col", "bush"):
        return [cyl(d, z0 - E, z1 + E)]
    if k == "tap":
        if dp and f["hidden"]:
            return [cyl(d, z0 - E, z0 + dp)]
        if dp:
            return [cyl(d, z1 - dp, z1 + E)]
        return [cyl(d, z0 - E, z1 + E)]
    if k == "cb":
        dp = dp or (f["D"] or d) / 2
        cb = cyl(f["D"], z0 - E, z0 + dp) if f["hidden"] else cyl(f["D"], z1 - dp, z1 + E)
        return [cyl(d, z0 - E, z1 + E), cb]
    if k == "pocket":
        dp = dp or 10.0
        return [cyl(d, z0 - E, z0 + dp)] if f["hidden"] else [cyl(d, z1 - dp, z1 + E)]
    return []


def _hole_table(feats):
    """Gaurile grupate pe eticheta -> [{L, label, pts: [[x, y, 'A1'], ...]}] (aceleasi litere ca in DXF)."""
    groups = {}
    for f in feats:
        groups.setdefault(f["label"], []).append(f)
    out = []
    for gi, (lab, fs) in enumerate(groups.items()):
        L_ = chr(65 + gi)
        out.append({"L": L_, "label": lab, "kind": fs[0]["kind"],
                    "pts": [[float(f["x"]), float(f["y"]), f"{L_}{i + 1}", float(f["d"])] for i, f in enumerate(fs)]})
    return out


# ============================================================ geometria de executie a contururilor
def _despike(segs):
    """Elimina varfurile degenerate (doua linii consecutive care se intorc una peste alta)."""
    out = [dict(g) for g in segs]
    changed = True
    while changed and len(out) > 3:
        changed = False
        for i in range(len(out)):
            a, b = out[i - 1], out[i]
            if a["k"] != "L" or b["k"] != "L":
                continue
            u = (a["e"][0] - a["s"][0], a["e"][1] - a["s"][1])
            v = (b["e"][0] - b["s"][0], b["e"][1] - b["s"][1])
            lu, lv = math.hypot(*u), math.hypot(*v)
            if lu < 1e-9 or lv < 1e-9 or (u[0] * v[0] + u[1] * v[1]) / (lu * lv) > -0.995:
                continue
            nl = {"k": "L", "s": a["s"], "e": b["e"]}
            if i == 0:
                out = [nl] + out[1:-1]
            else:
                out = out[:i - 1] + [nl] + out[i + 1:]
            changed = True
            break
    return out


def _norm_segs(segs):
    if len(segs) > 24 and all(g["k"] == "L" for g in segs):
        try:
            return _despike(_clean_lines(segs))
        except Exception:
            pass
    return segs


def _axis_ang(P, c):
    """Unghiul axei principale a conturului (puncte la distante egale pe margine) [grade], sau None."""
    L = P.exterior.length
    pts = [P.exterior.interpolate(L * k / 240) for k in range(240)]
    sxx = sum((q.x - c[0]) ** 2 for q in pts)
    syy = sum((q.y - c[1]) ** 2 for q in pts)
    sxy = sum((q.x - c[0]) * (q.y - c[1]) for q in pts)
    if abs(sxx - syy) + abs(sxy) < 1e-6 * (sxx + syy):
        return None
    return math.degrees(0.5 * math.atan2(2 * sxy, sxx - syy))


def _match_rot(P1, c1, P2, c2, v1, verts2, tol):
    """Unghiul (grade) cu care P1 rotit in jurul lui c1 si mutat in c2 se suprapune peste P2, sau None."""
    from shapely import affinity
    d1 = math.dist(v1, c1)
    a1 = math.atan2(v1[1] - c1[1], v1[0] - c1[0])
    cands = []
    for w in verts2:
        if abs(math.dist(w, c2) - d1) < max(0.02, tol):
            th = math.degrees(math.atan2(w[1] - c2[1], w[0] - c2[0]) - a1)
            th = (th + 180.0) % 360.0 - 180.0
            cands.append(th)
    a1_, a2_ = _axis_ang(P1, c1), _axis_ang(P2, c2)
    if a1_ is not None and a2_ is not None:
        for d_ in (0.0, 180.0):
            cands.insert(0, (a2_ - a1_ + d_ + 180.0) % 360.0 - 180.0)
    for th in cands:
        Q = affinity.translate(affinity.rotate(P1, th, origin=c1), c2[0] - c1[0], c2[1] - c1[1])
        if Q.symmetric_difference(P2).area < tol * P2.length:
            return th
    return None


def contour_types(contours, tol=0.004, index=None):
    """Contururi (liste de elemente, coordonate fata de axa presei) -> tipurile distincte (identice prin
    translatie + rotatie), fiecare cu tabelul elementelor fata de punctul de referinta O (centrul de greutate)
    si pozitiile lui O + unghiul de rotatie pentru fiecare bucata."""
    types = []
    for segs in contours:
        _r = _ct_one(segs, types, tol)
        if index is not None:
            index.append(_r)
    out = []
    order = sorted(range(len(types)), key=lambda i: (0 if types[i].get("d") else 1, -(types[i].get("d") or 0)))
    for i in order:
        out.append({k: v for k, v in types[i].items() if not k.startswith("_") and k != "sig"})
    if index is not None:
        inv = {o: n for n, o in enumerate(order)}
        index[:] = [inv[i] if i is not None else None for i in index]
    return out


def _ct_one(segs, types, tol):
    if True:
        ci = sc.is_circle(segs)
        if ci:
            (x, y), R = ci
            d = round(2 * R, 3)
            t = next((t for t in types if t.get("d") == d), None)
            if t is None:
                t = {"d": d, "els": [], "pos": []}
                types.append(t)
            t["pos"].append([round(x, 3), round(y, 3), 0.0])
            return types.index(t)
        segs = _norm_segs(segs)
        P = sc.segs_poly(segs)
        if P.is_empty or P.area < 1e-6:
            return None
        c = (P.centroid.x, P.centroid.y)
        verts = [tuple(map(float, g["s"])) for g in segs]
        sig = (P.area, P.length)
        hit = None
        for t in types:
            if t.get("sig") is None or abs(t["sig"][0] - sig[0]) > 0.002 * sig[0] + 0.01 or \
                    abs(t["sig"][1] - sig[1]) > 0.002 * sig[1] + 0.01:
                continue
            th = _match_rot(t["_P"], t["_c"], P, c, t["_v"], verts, tol)
            if th is not None:
                hit = (t, th)
                break
        if hit:
            hit[0]["pos"].append([round(c[0], 3), round(c[1], 3), round(hit[1], 3)])
            return types.index(hit[0])
        els = []
        for g in segs:
            e = {"k": g["k"], "s": [round(g["s"][0] - c[0], 4), round(g["s"][1] - c[1], 4)],
                 "e": [round(g["e"][0] - c[0], 4), round(g["e"][1] - c[1], 4)]}
            if g["k"] == "A":
                e.update(c=[round(g["c"][0] - c[0], 4), round(g["c"][1] - c[1], 4)], R=round(g["R"], 4),
                         ccw=bool(g["ccw"]))
            els.append(e)
        x0, y0, x1, y1 = P.bounds
        types.append({"sig": sig, "els": els, "pos": [[round(c[0], 3), round(c[1], 3), 0.0]],
                      "bb": [round(x0 - c[0], 3), round(y0 - c[1], 3), round(x1 - c[0], 3), round(y1 - c[1], 3)],
                      "_P": P, "_c": c, "_v": verts[0]})
        return len(types) - 1


def _steps(grp):
    st = sorted({q["op"]["step"] for q in grp})
    return f"pasul {st[0]}" if len(st) == 1 else "pasii " + ", ".join(map(str, st))


# ============================================================ modelul
def build_model(res, name):
    """Descrierea completa a stantei pentru FreeCAD (dict serializabil JSON)."""
    con = res.get("con")
    if not con:
        raise ValueError("Stanta nu are constructia calculata (verificati erorile din calcul).")
    from shapely import affinity
    from shapely.geometry import box
    prm, s = res["prm"], res["prm"]["s"]
    comb = bool(res.get("comb"))
    upper = UPPER_COMB if comb else UPPER_PROG
    p, cx, cy = res["p"], res["cp"][0], res["cp"][1]
    Z = con["Z"]
    parts, bom = [], []
    E = 1.0

    def part(**kw):
        kw.setdefault("qty", 1)
        kw.setdefault("draw", None)
        parts.append(kw)
        return kw

    # ---------------- placile
    for pl in reversed(con["plates"]):
        z0, z1 = pl["z"]
        ops = []
        if pl["key"] == "ej":
            zm0, zm1 = Z["m"]
            ops.append({"op": "add", "loop": _loop(pl["outlines"][0]), "z": [zm0 + 1.5, zm1]})
            ops.append({"op": "add", "loop": _loop(pl["outlines"][1]), "z": [zm1, zm1 + 6.0]})
            for sg, lay, _lt in pl["items"]:
                ops.append({"op": "cut", "loop": _loop(sg), "z": [zm0, zm1 + 7.0]})
            zz = (zm0 + 1.5, zm1 + 6.0)
        else:
            n_rel = sum(1 for _sg, lay, _lt in pl["items"] if lay == "DEGAJARE")
            for sg in pl["outlines"]:
                ops.append({"op": "add", "loop": _loop(sg), "z": [z0, z1]})
            for sg, lay, _lt in pl["items"]:
                if lay == "DESCHIDERI":
                    ops.append({"op": "cut", "loop": _loop(sg), "z": [z0 - E, z1 + E]})
                elif lay == "DEGAJARE" and n_rel <= MAX_REL3D:
                    ops.append({"op": "cut", "loop": _loop(sg), "z": [z0 - E, z1 - con["h"]]})
                elif lay == "ASCUNS" and pl["key"] == "pp" and comb and con.get("pock"):
                    ops.append({"op": "cut", "loop": _loop(sg), "z": [z0 - E, z0 + con["pock"][1]]})
            zz = (z0, z1)
        for f in pl["feats"]:
            ops += _feat_ops(f, *zz)
        if pl["X"] is not None:
            dims = f"{sc.fnum(2 * pl['X'])} x {sc.fnum(2 * pl['Y'])} x {sc.fnum(pl['H'])}"
        else:
            b_ = [sc.segs_bbox(sg) for sg in pl["outlines"]]
            dims = (f"{sc.fnum(max(q[2] for q in b_) - min(q[0] for q in b_))} x "
                    f"{sc.fnum(max(q[3] for q in b_) - min(q[1] for q in b_))} x {sc.fnum(pl['H'])}")
        qty = 2 if "(2 buc" in pl["title"] else 1
        title = pl["title"].split(" (2 buc")[0]
        notes = list(pl["notes"])
        if any(lay == "DESCHIDERI" for _sg, lay, _lt in pl["items"]):
            notes.append(f"conturul exact al deschiderilor: fisierul {pl['file']} (scara 1:1, coordonate fata de axa "
                         "presei 0,0) - taiere cu fir")
        if pl["key"] != "ej" and n_rel > MAX_REL3D:
            notes.append(f"degajarea (+{sc.fnum(con['widen'], 2)} mm pe parte sub latimea h = {sc.fnum(con['h'])}) "
                         "nu este modelata in 3D (prea mica la scara desenului): vezi fisierul DXF")
        if sc.bkey(pl) in ("pt", "m", "pm"):
            notes.append(f"joc total z = {sc.fnum(res['z'], 3)} mm ({sc.fnum(res['zp'], 1)}% din s = {sc.fnum(s)}), "
                         f"pe parte j = {sc.fnum(res['j'], 3)} mm")
        notes.append("fetele de asezare rectificate, paralelism 0,01; muchiile nespecificate tesite 0,5 x 45 grade")
        hc = [f for f in pl["feats"] if f["kind"] != "mark"]
        sec_y = con.get("ysec")
        if hc and pl["key"] not in ("ej",):
            # sectiunea prin cele mai multe gauri de prindere
            cand = sorted({round(f["y"], 2) for f in hc})
            sec_y = max(cand, key=lambda y: (sum(1 for f in hc if abs(f["y"] - y) < f["d"] / 2 * 0.8), -abs(y)))
        part(id=pl["key"], name=title, mat=pl["mat"], qty=qty, dims=dims, color=_hex(COL[COLMAP.get(sc.bkey(pl), "baza")]),
             group="sus" if pl["key"] in upper else "jos", ops=ops, dxf=pl["file"],
             draw={"kind": "placa", "notes": notes, "holes": _hole_table(pl["feats"]), "sec_y": sec_y,
                   "big": max(2 * (pl["X"] or 0), 2 * (pl["Y"] or 0)) > 0})
        if sc.bkey(pl) in CONTUR_PL:
            op_ = [sg for sg, lay, _lt in pl["items"] if lay == "DESCHIDERI"]
            cts = contour_types(op_) if op_ else []
            if cts and all(t.get("d") for t in cts):      # numai gauri rotunde: in note, fara plansa de contur
                for t in cts:
                    parts[-1]["draw"]["notes"].append(
                        f"deschidere rotunda Ø{sc.fnum(t['d'], 3)} ({len(t['pos'])} buc.), centrul la " +
                        ", ".join(f"({sc.fnum(q[0], 3)}; {sc.fnum(q[1], 3)})" for q in t["pos"]) +
                        " fata de axa presei")
                op_ = []
            if op_:
                parts[-1]["draw"]["contours"] = cts
                parts[-1]["draw"]["ctitle"] = {"pt": "deschiderile de taiere (cu jocul inclus)",
                                               "m": "deschiderile matritei (cu jocul inclus)",
                                               "pm": "conturul exterior si gaurile poansonului-matrita",
                                               "pg": "gaurile de ghidare a poansoanelor",
                                               "pp": "locasurile poansoanelor (ajustaj H7)",
                                               "ds": "conturul desprinzatorului"}.get(sc.bkey(pl), "deschiderile")
                if pl.get("seg"):
                    i_, n_, xa, xb = pl["seg"]
                    parts[-1]["draw"]["cref"] = (f"segmentul {i_}/{n_}: muchia stanga la X = {sc.fnum(xa)}, muchia "
                                                 f"dreapta la X = {sc.fnum(xb)} fata de axa presei")
        bom.append([title, qty, pl["mat"], dims, pl["key"]])

    # ---------------- poansoanele (identice -> o plansa, cu numarul lor)
    zpp1 = Z["pp"][1]
    groups = {}
    idx = []
    contour_types([pu["segs"] for pu in con["punches"]], index=idx)
    for k_, pu in enumerate(con["punches"]):         # poansoane identice (si rotite) = acelasi reper
        o = pu["op"]
        key = (idx[k_] if idx[k_] is not None else f"x{k_}", bool(pu["M"]), len(pu["ej"]))
        groups.setdefault(key, []).append(pu)
    for gi, grp in enumerate(groups.values()):
        o = grp[0]["op"]
        n = len(grp)
        ids = ", ".join(q["op"]["id"] for q in grp[:6]) + (f" ... ({n} buc.)" if n > 6 else "")
        for k, pu in enumerate(grp):
            ops = [{"op": "add", "loop": _loop(pu["segs"]), "z": [zpp1 - con["Lp"], zpp1]}]
            if pu["M"]:
                dt = sc.SCREWS[pu["M"]][3]
                ops.append({"op": "cyl", "cut": True, "x": pu["at"][0], "y": pu["at"][1], "d": dt,
                            "z": [zpp1 - 2 * pu["M"], zpp1 + E]})
            for e_ in pu["ej"]:
                ops.append({"op": "cyl", "cut": True, "x": e_["x"], "y": e_["y"], "d": e_["d"],
                            "z": [zpp1 - con["Lp"] - E, zpp1 + E]})
                ops.append({"op": "cyl", "cut": True, "x": e_["x"], "y": e_["y"], "d": e_["D"],
                            "z": [zpp1 - sc.EJ_POCKET, zpp1 + E]})
            bb = sc.segs_bbox(o["punch"])
            dims = f"{sc.fnum(bb[2] - bb[0])} x {sc.fnum(bb[3] - bb[1])} x {sc.fnum(con['Lp'])}"
            draw = None
            if k == 0:
                notes = [f"{n} buc. ({ids})" if n > 1 else f"1 buc. ({o['id']})",
                         f"{sc.OP_KINDS.get(o['kind'], o['kind'])}, {_steps(grp)}; lungimea taiata "
                         f"{sc.fnum(o['L'])} mm, forta {sc.fnum(o['F'] / 1000, 1)} kN",
                         ("poanson = piesa - j" if o["kind"] in ("dec", "deci") else
                          "poanson = " + sc.contour_desc(o["punch"])) + f" (j = {sc.fnum(res['j'], 3)} pe parte)",
                         f"DREPT pe toata lungimea L = {sc.fnum(con['Lp'])} mm; ajustaj H7/m6 in portpoanson",
                         (f"sus: filet M{pu['M']} adancime {sc.fnum(2 * pu['M'])} - surub de retinere"
                          if pu["M"] else "fara surub: presat H7/n6 in portpoanson")]
                if pu["ej"]:
                    e_ = pu["ej"][0]
                    notes.append(f"aruncator cu arc: {len(pu['ej'])} x Ø{sc.fnum(e_['d'])} H7 strapuns + locas "
                                 f"Ø{sc.fnum(e_['D'])} x {sc.fnum(sc.EJ_POCKET)} de sus")
                notes.append("conturul cotat: plansele POANSOANE - CONTUR (tabelul elementelor si pozitiile); "
                             "fisierul poansoane.dxf pentru taierea cu fir; fata de lucru rectificata, muchii vii")
                draw = {"kind": "poanson", "notes": notes, "holes": [], "sec_y": None,
                        "contours": contour_types([q["segs"] for q in grp]),
                        "ctitle": "conturul poansonului (= piesa - j)" if o["kind"] in ("dec", "deci")
                        else "conturul poansonului",
                        "cref": "pozitiile = locasurile in portpoanson / placa de ghidare (fata de axa presei)"}
                bom.append([f"Poanson {ids}" if n <= 6 else f"Poanson {o['id']} (x{n})", n, sc.MATERIAL_PL["poanson"],
                            dims, f"pu{gi + 1}_1"])
            part(id=f"pu{gi + 1}_{k + 1}", name=f"Poanson {pu['op']['id']}", mat=sc.MATERIAL_PL["poanson"],
                 qty=n if k == 0 else 0, dims=dims, color=_hex(COL["poanson"]), group="sus", ops=ops,
                 dxf="poansoane.dxf", draw=draw)

    # ---------------- pilotii
    zpil = zpp1 - con["Lp"] - 1.5
    for i, pl_ in enumerate(res["pilots"]):
        x = pl_["c"][0] + (res["dec_step"] - 1) * p - cx
        y = pl_["c"][1] - cy
        d = pl_["d"]
        ops = [{"op": "cyl", "cut": False, "x": x, "y": y, "d": d, "z": [zpil + d * 0.6, zpp1]},
               {"op": "cone", "x": x, "y": y, "d0": d * 0.45, "d1": d, "z": [zpil, zpil + d * 0.6]}]
        dims = f"Ø{sc.fnum(d)} x {sc.fnum(zpp1 - zpil)}"
        draw = None
        if i == 0:
            draw = {"kind": "poanson", "holes": [], "sec_y": None,
                    "notes": [f"{len(res['pilots'])} buc.: piloti de centrare a benzii in gaurile Ø{sc.fnum(pl_['hole'])}",
                              f"Ø{sc.fnum(d)} h6, varf conic; lungime {sc.fnum(zpp1 - zpil)} mm (ies cu 1,5 mm sub "
                              "poansoane)", "presati H7/m6 in portpoanson; 1.2379 calit 58-60 HRC"]}
            bom.append(["Pilot", len(res["pilots"]), "1.2379, calit 58-60 HRC", dims, "pil1"])
        part(id=f"pil{i + 1}", name="Pilot", mat="1.2379", qty=len(res["pilots"]) if i == 0 else 0, dims=dims,
             color=_hex(COL["pilot"]), group="sus", ops=ops, draw=draw)

    # ---------------- banda (dupa cateva curse) si piesele
    n_st = res["nst"] + 2
    S = sc.sim_strip(res, n_st, 1.0, True)
    S = affinity.translate(S, -cx, -cy).intersection(box(-con["BX"] - 40, -1e4, con["BX"] + 40, 1e4))
    zs = con["Z"]["m"][0] - s if comb else con["Z"]["pt"][1]
    sops = []
    for ext, holes in _ploops(S):
        sops.append({"op": "add", "loop": _ptloop(ext), "z": [zs, zs + s]})
        for h in holes:
            sops.append({"op": "cut", "loop": _ptloop(h), "z": [zs - E, zs + s + E]})
    if sops:
        part(id="banda", name="Banda" if not res.get("blank") else "Semifabricat", mat=prm["mat"], qty=0,
             dims=f"B {sc.fnum(res['B'])} x s {sc.fnum(s)}", color=_hex(COL["banda"]), group="banda", ops=sops,
             draw={"kind": "banda", "holes": [], "sec_y": None,
                   "notes": [f"material {prm['mat']}, s = {sc.fnum(s)} mm",
                             f"latimea benzii B = {sc.fnum(res['B'])} mm, pasul p = {sc.fnum(res['p'])} mm, "
                             f"{res['nst']} {'posturi' if res['nst'] > 1 else 'post'}",
                             f"punti: intre piese a = {sc.fnum(res['a'])}, lateral b = {sc.fnum(res['b'])} mm",
                             f"forta de taiere F = {sc.fnum(res['F'] / 1000, 1)} kN, presa >= "
                             f"{sc.fnum(res['Fpresa'] / 1000, 0)} kN",
                             "banda dupa " + str(n_st) + " curse, in pozitia de lucru (axa presei = 0,0)"]})
    P = sc.segs_poly(res["outer"])
    for h in res["holes"]:
        P = P.difference(sc.segs_poly(h))
    P = affinity.translate(P, (res["dec_step"] - 1) * p - cx, -cy)
    pops = []
    for ext, holes in _ploops(P):
        pops.append({"op": "add", "loop": _ptloop(ext), "z": [zs, zs + s]})
        for h in holes:
            pops.append({"op": "cut", "loop": _ptloop(h), "z": [zs - s - 2, zs + s + 2]})
    if pops:
        part(id="piesa", name="Piesa decupata", mat=prm["mat"], qty=0, dims="", color=_hex(COL["piesa"]),
             group="banda", ops=pops)

    # ---------------- elementele de asamblare + coloanele / bucsele
    hw = [dict(h) for h in con["hw"]]
    zb0, zb1 = Z["bs"]
    for c_ in con["cols"]:
        hw.append(dict(t="column", x=c_["x"], y=c_["y"], d=c_["d"], z0=-con["Hbi"], z1=-con["Hbi"] + c_["L"],
                       what="coloana"))
        hw.append(dict(t="bush", x=c_["x"], y=c_["y"], d=c_["d"], D=c_["D"], z0=zb0 - 25, z1=zb1, what="bucsa"))
    zsplit = Z["m"][0] if comb else Z["pg"][1] + 1.0
    for h in hw:
        zc = h.get("zh", h.get("z1", h["z0"] + h["L"] / 2 if "z0" in h and "L" in h else 0.0))
        h["group"] = "sus" if (h["t"] == "bush" or (h["t"] != "column" and zc > zsplit)) else "jos"
    cnt = {}
    for h in hw:
        t = h["t"]
        if t == "screw":
            k = (f"Surub cu cap cilindric hexagon interior M{h['M']} x {h['L']}", "ISO 4762 - 10.9", f"M{h['M']} x {h['L']}")
        elif t == "dowel":
            k = (f"Stift cilindric Ø{sc.fnum(h['d'])} x {h['L']}", "ISO 8734 - calit", f"Ø{sc.fnum(h['d'])} m6 x {h['L']}")
        elif t == "spring":
            L_ = h["z1"] - h["z0"]
            k = ((f"Arc {h['what'].replace('arc ', '')} Ø{sc.fnum(h['d'])}"), "ISO 10243 / sarma arc",
                 f"Ø{sc.fnum(h['d'])} x {sc.fnum(L_)} montat")
        elif t == "shoulder":
            k = (f"Surub cu umar Ø{h['M'] + 2} / M{h['M']}", "ISO 7379", f"umar {sc.fnum(h['z1'] - h['zh'])}")
        elif t == "rod":
            k = (f"Tija de aruncare Ø{sc.fnum(h['d'])}", "C45 / 1.2842", f"Ø{sc.fnum(h['d'])} x {sc.fnum(h['z1'] - h['z0'])}")
        elif t == "ejpin":
            k = (f"Aruncator cu arc (stift cu cap) Ø{sc.fnum(h['d'])}", "1.2210 calit / ISO 8694",
                 f"Ø{sc.fnum(h['d'])} x {sc.fnum(h['z1'] - h['z0'])}")
        elif t == "column":
            k = (f"Coloana de ghidare Ø{sc.fnum(h['d'])}", "1.7131 cementat 60 HRC / ISO 9182",
                 f"Ø{sc.fnum(h['d'])} h5 x {sc.fnum(h['z1'] - h['z0'])}")
        else:
            k = (f"Bucsa de ghidare Ø{sc.fnum(h['D'])} / Ø{sc.fnum(h['d'])}", "bronz / cu bile, ISO 9448",
                 f"Ø{sc.fnum(h['D'])} x {sc.fnum(h['z1'] - h['z0'])}")
        cnt.setdefault(k, 0)
        cnt[k] += 1
    for (nm, mat, dim), q in cnt.items():
        bom.append([nm, q, mat, dim, "standard"])

    title = name or "stanta"
    kind = "combinata (1 post)" if comb else f"progresiva, {res['nst']} posturi"
    meta = dict(name=title, date=datetime.date.today().strftime("%d.%m.%Y"), s=s, mat=prm["mat"], kind=kind,
                p=res["p"], B=res["B"], F=res["F"], Fpresa=res["Fpresa"], Hinch=con["Hinch"], comb=comb,
                ysec=con.get("ysec") or 0.0, Lp=con["Lp"],
                notes=[f"Stanta {kind} - {title}", f"material {prm['mat']}, s = {sc.fnum(s)} mm, joc total "
                       f"z = {sc.fnum(res['z'], 3)} mm (j = {sc.fnum(res['j'], 3)} pe parte)",
                       f"F = {sc.fnum(res['F'] / 1000, 1)} kN, presa >= {sc.fnum(res['Fpresa'] / 1000, 0)} kN; "
                       f"inaltimea inchisa {sc.fnum(con['Hinch'])} mm",
                       "prindere pe presa cu bride; axa presei = centrul de presiune = 0,0 pe toate placile"])
    return dict(meta=meta, parts=parts, hw=hw, bom=[[i + 1] + r for i, r in enumerate(bom)])


# ============================================================ rulare
def svg_to_pdf(svgs, out_pdf):
    """Plansele SVG -> un PDF vectorial (PyMuPDF)."""
    import pymupdf
    out = pymupdf.open()
    for f in svgs:
        src = pymupdf.open(f)
        out.insert_pdf(pymupdf.open("pdf", src.convert_to_pdf()))
        src.close()
    out.set_metadata({"title": "Desene de executie - stanta", "creator": "Stanta Studio + FreeCAD"})
    out.save(out_pdf, deflate=True)
    out.close()


def open_in_freecad(fcstd, quit_after=False):
    """Deschide proiectul in FreeCAD (GUI) si aplica culorile pieselor (fc_culori.py; raman salvate in fisier).
    quit_after: numai aplica si salveaza culorile (minimizat), apoi FreeCAD se inchide."""
    fc = find_freecad()
    if not fc:
        raise RuntimeError("FreeCAD nu este instalat.")
    env = dict(os.environ, STANTA_FCSTD=os.path.abspath(fcstd))
    if quit_after:
        env["STANTA_FC_EXIT"] = "1"
    return subprocess.Popen([fc, FC_CULORI], env=env, cwd=os.path.dirname(os.path.abspath(fcstd)))


def generate(res, folder, name, log=None, timeout=1800, colors=True):
    """Scrie modelul, porneste FreeCAD pe consola (fara fereastra) si asteapta proiectul; plansele vin ca SVG
    (compuse de fc_stanta.py din geometria TechDraw) si se unesc aici intr-un PDF. -> dict(files, pages, log)."""
    say = log or (lambda m: None)
    fc = find_freecad(console=True)
    if not fc:
        raise RuntimeError("FreeCAD nu este instalat (se cauta in Program Files\\FreeCAD*\\bin\\freecadcmd.exe). "
                           "Instalati FreeCAD 1.x sau setati variabila STANTA_FREECAD.")
    folder = os.path.abspath(folder)
    os.makedirs(folder, exist_ok=True)
    say("Pregatesc modelul stantei ...")
    model = build_model(res, name)
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in (name or "stanta"))
    jpath = os.path.join(folder, "_stanta_freecad.json")
    model["meta"]["out"] = os.path.abspath(folder)
    model["meta"]["safe"] = safe
    with open(jpath, "w", encoding="utf-8") as fh:
        json.dump(model, fh)
    status = os.path.join(folder, "_freecad_stare.txt")
    if os.path.exists(status):
        os.remove(status)
    env = dict(os.environ, STANTA_JSON=jpath)
    say(f"Pornesc FreeCAD ({os.path.basename(os.path.dirname(os.path.dirname(fc)))}) ...")
    proc = subprocess.Popen([fc, FC_SCRIPT], env=env, cwd=folder,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    t0, last = time.time(), ""
    while proc.poll() is None:
        time.sleep(0.5)
        if os.path.exists(status):
            try:
                with open(status, encoding="utf-8") as fh:
                    txt = fh.read().strip().splitlines()
            except OSError:
                txt = []
            if txt and txt[-1] != last:
                last = txt[-1]
                say(last)
        if time.time() - t0 > timeout:
            proc.kill()
            raise RuntimeError("FreeCAD nu a terminat in timp util.")
    lines = open(status, encoding="utf-8").read().splitlines() if os.path.exists(status) else []
    if not lines or not lines[-1].startswith("GATA"):
        raise RuntimeError("FreeCAD s-a oprit cu eroare:\n" + "\n".join(lines[-15:]))
    # culorile pieselor (FreeCAD pe consola nu le poate salva): FreeCAD GUI minimizat, cateva secunde
    fcstd = os.path.join(folder, safe + ".FCStd")
    if colors and os.path.exists(fcstd):
        say("Aplic culorile pieselor ...")
        try:
            pc = open_in_freecad(fcstd, quit_after=True)
            try:
                pc.wait(timeout=600)
            except subprocess.TimeoutExpired:
                pc.kill()
                say("culorile nu s-au aplicat in timp util; se aplica la deschiderea din aplicatie")
        except Exception as ex:
            say(f"culorile nu s-au aplicat ({ex}); se aplica la deschiderea din aplicatie")
    # PDF-ul unic din plansele SVG (vectorial)
    pdir = os.path.join(folder, "desene_freecad")
    pages = [f for f in sorted(glob.glob(os.path.join(pdir, "*.svg"))) if not os.path.basename(f).startswith("_")]
    out_pdf = os.path.join(folder, "desene_freecad.pdf")
    say("Unesc plansele in PDF ...")
    svg_to_pdf(pages, out_pdf)
    for f in pages + glob.glob(os.path.join(pdir, "_sablon_*.svg")) + glob.glob(os.path.join(folder, "*.FCBak")):
        os.remove(f)
    files = [os.path.join(folder, safe + ".FCStd"), os.path.join(folder, safe + ".step"), out_pdf]
    files += sorted(glob.glob(os.path.join(pdir, "*.dxf")))
    os.remove(jpath)
    say(f"Gata: {len(pages)} planse, {time.time() - t0:.0f} s")
    return dict(files=[f for f in files if os.path.exists(f)], pages=len(pages), log=lines)
