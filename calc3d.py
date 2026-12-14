"""Calculele 3D pentru Atelier 3D: directivele pe o fata a piesei (Extrudare / Buzunar / Gauri / Brida in XDATA pe un
desen 2D in coordonatele fetei: Z0 = fata finita, adancimile spre Z-), operatiile automate pentru postprocesor (Fidia /
Fermat din dxf_manager), piesa tinta pentru simulatoare, sectiuni. Mutate din DXF Manager (v4.70 - v4.73)."""
import json
import math
import os

import numpy as np

import dxf_manager as dm
from dxf_manager import *  # noqa: F401,F403  (geometria, postprocesorul, tabelele de aschiere)

globals().update({k: v for k, v in vars(dm).items() if k.startswith("_") and not k.startswith("__")
                  and k not in globals()})

# ======================================================================= directive 3D (piesa tinta + operatii automate)
# Directivele se pun pe desenul 2D, pe contururi: Extrudare piesa (conturul exterior + grosimea, adaosul de planare a
# fetei si marginea semifabricatului), Buzunar (contur inchis + adancime; contururile din el fara directiva = insule),
# Gauri (cercuri: strapunse / infundate, filet, alezat H7, lamaj, tesitura). Se pastreaza in DXF ca XDATA FEAT_APPID
# (JSON) pe fiecare element al conturului. Din ele: operatiile automate (planare, buzunare, centruire, gaurire,
# alezare, lamare, tarodare, contur exterior) cu sculele din tabelul de scule si piesa TINTA trimisa simulatoarelor
# (materialul ramas / taiat in plus fata de piesa ceruta). Z0 = fata finita a piesei; adancimile se dau de la Z0.
FEAT_APPID = "DXFMGR_3D"
FEAT_NAMES = {"extr": "Extrudare piesa", "pock": "Buzunar", "gaura": "Gauri", "brida": "Brida"}
FEAT_COLOR = {"extr": "#14924a", "pock": "#2f7fd6", "gaura": "#e07000", "brida": "#d01c1c"}
FEAT_DEF = {"extr": dict(th=20.0, m=5.0, zf=1.0), "pock": dict(d=5.0),
            "gaura": dict(tip="str", d=10.0, fil="", fd=10.0, h7=False, lam=0.0, ld=0.0, tes=0.0),
            "brida": dict(L=60.0, W=25.0, H=30.0)}
TOOL_LIB_FILE = os.path.join(DATA_DIR, "scule_3d.json")
TOOL_KINDS = {"face": "Freza frontala", "mill": "Freza cilindro-frontala", "center": "Centruitor 90°",
              "drill": "Burghiu", "ream": "Alezor H7", "tap": "Tarod"}
CENTER_K = 1.0                                      # centruitor 90°: adancimea = raza
DRILL_K = 1.0 / math.tan(math.radians(59))          # burghiu 118°: varful = 0,6 x raza


def feat_get(e):
    """Directiva 3D a unui element (dict cu cheia t = extr / pock / gaura) sau None."""
    import json
    try:
        if e.has_xdata(FEAT_APPID):
            v = [t.value for t in e.get_xdata(FEAT_APPID)]
            if v and v[0] == "DIR3D":
                d = json.loads("".join(v[1:]))
                if d.get("t") in FEAT_NAMES:
                    return d
    except Exception:
        pass
    return None


def feat_set(doc, e, d):
    """Pune (d = dict) sau sterge (d = None) directiva 3D pe un element."""
    import json
    if d is None:
        if e.has_xdata(FEAT_APPID):
            e.discard_xdata(FEAT_APPID)
        return
    if FEAT_APPID not in doc.appids:
        doc.appids.new(FEAT_APPID)
    s = json.dumps(d, separators=(",", ":"))
    e.set_xdata(FEAT_APPID, [(1000, "DIR3D")] + [(1000, s[i:i + 240]) for i in range(0, len(s), 240)])


def feat_text(d):
    """Descrierea scurta a unei directive (lista din fereastra si eticheta de pe desen)."""
    if d["t"] == "extr":
        return f"grosime {ro_num(d['th'])}, margine {ro_num(d['m'])}" + (f", planare {ro_num(d['zf'])}" if d["zf"] > 0
                                                                         else "")
    if d["t"] == "pock":
        return f"adancime {ro_num(d['d'])}"
    if d["t"] == "brida":
        return f"{ro_num(d['L'])} x {ro_num(d['W'])}, inaltime {ro_num(d['H'])} peste Z0 (zona de interdictie)"
    w = ["strapunsa" if d["tip"] == "str" else f"adanc. {ro_num(d['d'])}"]
    if d.get("fil"):
        w.append(f"{d['fil']}" + ("" if d["tip"] == "str" else f" x {ro_num(d['fd'])}"))
    if d.get("h7"):
        w.append("H7")
    if d.get("lam", 0) > 0:
        w.append(f"lamaj Ø{ro_num(d['lam'])} x {ro_num(d['ld'])}")
    if d.get("tes", 0) > 0:
        w.append(f"tesit {ro_num(d['tes'])}")
    return ", ".join(w)


def _feat_label(d):
    if d["t"] == "extr":
        return f"E{ro_num(d['th'])}" + (f" +{ro_num(d['zf'])}" if d["zf"] > 0 else "")
    if d["t"] == "pock":
        return f"B{ro_num(d['d'])}"
    if d["t"] == "brida":
        return f"BRIDA H{ro_num(d['H'])}"
    t = d["fil"] if d.get("fil") else ("H7" if d.get("h7") else "")
    return (t + " " if t else "") + ("str" if d["tip"] == "str" else ro_num(d["d"]))


def feat_entities(doc):
    """[(entitate, directiva)] pentru elementele de profil cu directiva 3D (si bridele de pe stratul BRIDE)."""
    out = []
    for e in doc.modelspace():
        if is_profile_entity(e) or e.dxf.get("layer", "0").upper() == BRIDE_LAYER:
            d = feat_get(e)
            if d and (d["t"] == "brida") == (e.dxf.get("layer", "0").upper() == BRIDE_LAYER):
                out.append((e, d))
    return out




def feat_clamps(doc, z0=0.0):
    """Bridele desenului (directiva Brida pe un dreptunghi): [dict(x0, y0, x1, y1, top, ring, e)] in coordonatele
    desenului; top = Z0 + inaltimea bridei. Zona de interdictie = gabaritul (o brida rotita -> dreptunghiul ei
    incadrator)."""
    out = []
    for e in doc.modelspace():
        d = feat_get(e)
        if not d or d["t"] != "brida":
            continue
        try:
            bb = bbox.extents([e])
        except Exception:
            continue
        if not bb.has_data:
            continue
        try:
            ring = [(p[0], p[1]) for p in e.get_points("xy")] if e.dxftype() == "LWPOLYLINE" else None
        except Exception:
            ring = None
        out.append(dict(x0=round(bb.extmin.x, 4), y0=round(bb.extmin.y, 4), x1=round(bb.extmax.x, 4),
                        y1=round(bb.extmax.y, 4), top=round(z0 + float(d["H"]), 4), ring=ring, e=e))
    return out


def clamp_rect(doc, x, y, L, W, H, ang=0.0):
    """Pune o brida L (pe X) x W (pe Y) cu centrul in (x, y): dreptunghi pe stratul BRIDE cu directiva Brida."""
    if BRIDE_LAYER not in doc.layers:
        doc.layers.add(BRIDE_LAYER, color=1)
    a = math.radians(ang)
    u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    pts = [(x + u[0] * sx * L / 2 + v[0] * sy * W / 2, y + u[1] * sx * L / 2 + v[1] * sy * W / 2)
           for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    e = doc.modelspace().add_lwpolyline([(round(p[0], 6), round(p[1], 6)) for p in pts], close=True,
                                        dxfattribs={"layer": BRIDE_LAYER})
    feat_set(doc, e, dict(t="brida", L=float(L), W=float(W), H=float(H)))
    return e


def feat_blank(doc):
    """Semifabricatul din directiva Extrudare piesa (coordonatele desenului = ale programului):
    dict(x0, y0, x1, y1, th, zt = adaosul fetei) sau None."""
    if getattr(doc, "a3d_blank", None):              # Atelier 3D: semifabricatul fetei, dat direct
        return dict(doc.a3d_blank)
    ents = [(e, d) for e, d in feat_entities(doc) if d["t"] == "extr"]
    if not ents:
        return None
    d = ents[0][1]
    try:
        bb = bbox.extents([e for e, _d in ents])
    except Exception:
        return None
    if not bb.has_data:
        return None
    m = float(d.get("m", 0.0))
    return dict(x0=round(bb.extmin.x - m, 4), y0=round(bb.extmin.y - m, 4), x1=round(bb.extmax.x + m, 4),
                y1=round(bb.extmax.y + m, 4), th=round(float(d["th"]), 4), zt=round(max(float(d.get("zf", 0)), 0), 4))


def feat_collect(doc):
    """Directivele desenului cu geometria exacta: dict(extr = (segs, ring, d) / None, pock = [(segs, ring, d, insule)],
    holes = [(centru, raza, d)], warn = [...])."""
    from shapely.geometry import Polygon
    from shapely.validation import make_valid
    ents = [e for e in doc.modelspace() if is_profile_entity(e)]
    out = dict(extr=None, pock=[], holes=[], warn=[])
    cons = []
    for ch, segs, ring in exact_contours(ents):
        d = next((feat_get(e) for e in ch if feat_get(e)), None)
        try:
            poly = make_valid(Polygon(ring))
        except Exception:
            continue
        cons.append(dict(ch=ch, segs=segs, ring=ring, d=d, poly=poly))
    for c in cons:
        d = c["d"]
        if d is None:
            continue
        if d["t"] == "extr":
            if out["extr"] is None or c["poly"].area > Polygon(out["extr"][1]).area:
                if out["extr"] is not None:
                    out["warn"].append("Mai multe contururi cu Extrudare piesa: se ia cel mai mare.")
                out["extr"] = (c["segs"], c["ring"], d)
        elif d["t"] == "gaura":
            e = c["ch"][0]
            if len(c["ch"]) == 1 and e.dxftype() == "CIRCLE":
                out["holes"].append(((e.dxf.center.x, e.dxf.center.y), e.dxf.radius, d))
            else:
                out["warn"].append("Directiva Gauri pe un contur care nu e cerc - ignorata.")
    for c in cons:
        d = c["d"]
        if not d or d["t"] != "pock":
            continue
        inner = [o for o in cons if o is not c and (o["d"] is None or o["d"]["t"] == "extr")
                 and o["poly"].area < c["poly"].area and c["poly"].buffer(1e-6).contains(o["poly"])]
        isl = [o for o in inner if not any(p is not o and p["poly"].area > o["poly"].area
                                           and p["poly"].buffer(1e-6).contains(o["poly"]) for p in inner)]
        out["pock"].append((c["segs"], c["ring"], d, [(o["segs"], o["ring"]) for o in isl]))
    out["pock"].sort(key=lambda p: (p[2]["d"], -Polygon(p[1]).area))
    return out


def tool_lib_default():
    """Tabelul de scule implicit (se poate schimba in fereastra Directive 3D -> Scule)."""
    L, T = [], [1]

    def add(kind, D, mat, z=0, P=None, name=None):
        L.append(dict(T=T[0], kind=kind, D=float(D), mat=mat, z=z, P=P,
                      name=name or f"{TOOL_KINDS[kind]} Ø{ro_num(D)}"))
        T[0] += 1
    add("face", 63, "Carbura", 5)
    for D in (20, 16, 12, 10, 8, 6):
        add("mill", D, "Carbura", 4 if D >= 12 else 3)
    add("center", 16, "HSS-Co", 2)
    for D in (3.3, 4.2, 5, 5.5, 5.8, 6, 6.6, 6.8, 7.8, 8, 8.5, 9, 9.8, 10, 10.2, 11, 11.8, 12, 13, 13.5, 14, 15.5, 15.8,
              16, 17.5, 18, 19.8, 20):
        add("drill", D, "HSS-Co", 2)
    for D in (6, 8, 10, 12, 16, 20):
        add("ream", D, "Carbura", 6)
    for d in (4, 5, 6, 8, 10, 12, 16, 20):
        P = next(p for dd, p in THREAD_COARSE if abs(dd - d) < 1e-9)
        add("tap", d, "HSS-Co", 3, P, f"Tarod M{d}")
    return L


def tool_lib():
    """Tabelul de scule: scule_3d.json langa date, altfel cel implicit."""
    import json
    try:
        with open(TOOL_LIB_FILE, encoding="utf-8") as f:
            L = json.load(f)
        if isinstance(L, list) and all(isinstance(t, dict) and t.get("kind") in TOOL_KINDS for t in L):
            return L
    except Exception:
        pass
    return tool_lib_default()


def tool_lib_save(L):
    import json
    with open(TOOL_LIB_FILE, "w", encoding="utf-8") as f:
        json.dump(L, f, indent=1, ensure_ascii=True)


def _lib_find(lib, kind, D=None, tol=0.02, P=None):
    """Scula de tipul cerut cu diametrul D (si pasul P la tarozi) sau None."""
    for t in lib:
        if t["kind"] != kind:
            continue
        if D is not None and abs(t["D"] - D) > tol:
            continue
        if P is not None and abs((t.get("P") or 0) - P) > 1e-6:
            continue
        return t
    return None


def _concave_rmin(segs, poly, inside):
    """Raza minima a arcelor concave pentru freza (inside = freza in contur: centrul arcului in contur)."""
    from shapely.geometry import Point
    rs = [g["R"] for g in segs if g["k"] == "A"
          and poly.buffer(1e-6).contains(Point(g["c"])) == inside and math.dist(g["s"], g["e"]) > 1e-9]
    return min(rs) if rs else None


def _sharp_corners(segs, inside, part=None):
    """Colturi ascutite pe care freza nu le poate face (pocket: colturile convexe ale conturului). part = piesa:
    se numara doar colturile din interiorul ei (buzunar deschis: colturile din aer nu conteaza)."""
    from shapely.geometry import Point
    n = 0
    for a, b in zip(segs, segs[1:] + segs[:1]):
        if part is not None and part.exterior.distance(Point(a["e"])) < 1e-6 or \
                part is not None and not part.contains(Point(a["e"])):
            continue
        u, v = seg_dir(a, True), seg_dir(b, False)
        cr = u[0] * v[1] - u[1] * v[0]
        if abs(cr) > 0.02 and float(np.dot(u, v)) < 0.999:
            n += 1
    return n


def _seg_samples(g, n=4):
    """Puncte pe element (capete incluse)."""
    if g["k"] == "L":
        return [tuple(np.add(g["s"], np.multiply(np.subtract(g["e"], g["s"]), k / n))) for k in range(n + 1)]
    th = _arc_theta(g)
    a0 = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0])
    sg = 1 if g["ccw"] else -1
    return [(g["c"][0] + g["R"] * math.cos(a0 + sg * th * k / n), g["c"][1] + g["R"] * math.sin(a0 + sg * th * k / n))
            for k in range(n + 1)]


def pocket_open_flags(segs, part, tol=1e-3):
    """Laturile buzunarului care stau pe conturul piesei (perete de grosime zero) -> [True / False] pe element."""
    ex = part.exterior
    from shapely.geometry import Point
    return [all(ex.distance(Point(q)) <= tol for q in _seg_samples(g)) for g in segs]


def pocket_open_ext(segs, part, e):
    """Buzunar DESCHIS: laturile de pe conturul piesei se muta in afara cu e (freza iese din piesa acolo), peretii
    reali raman exacti. -> (segs noi, numar de laturi libere) sau None daca buzunarul e inchis."""
    from shapely.geometry import Polygon, Point
    from shapely.validation import make_valid
    fl = pocket_open_flags(segs, part)
    if not any(fl) or all(fl):
        return None
    eps = 1e-3

    def outward(g, q):
        if g["k"] == "L":
            d = np.subtract(g["e"], g["s"])
            n = np.array((-d[1], d[0])) / max(float(np.hypot(*d)), 1e-12)
        else:
            n = np.subtract(q, g["c"]) / g["R"]
        return n if not part.contains(Point(np.add(q, n * eps))) else -n

    def offset(g):
        if g["k"] == "L":
            mid = tuple(np.add(g["s"], g["e"]) / 2)
            n = outward(g, mid) * e
            return {"k": "L", "s": tuple(np.add(g["s"], n)), "e": tuple(np.add(g["e"], n))}
        mid = _seg_samples(g, 2)[1]
        sg = 1.0 if float(np.dot(outward(g, mid), np.subtract(mid, g["c"]))) > 0 else -1.0
        R2 = g["R"] + sg * e
        if R2 <= 1e-6:
            raise ValueError
        k = R2 / g["R"]
        f = lambda q: (g["c"][0] + (q[0] - g["c"][0]) * k, g["c"][1] + (q[1] - g["c"][1]) * k)
        return dict(g, s=f(g["s"]), e=f(g["e"]), R=R2)

    n = len(segs)
    st = next(i for i in range(n) if not fl[i])
    order = [(segs[(st + i) % n], fl[(st + i) % n]) for i in range(n)]
    out, run = [], []

    def flush():
        if not run:
            return
        offs = [offset(g) for g in run]
        out.append({"k": "L", "s": tuple(run[0]["s"]), "e": offs[0]["s"]})
        for a, b in zip(offs, offs[1:] + [None]):
            out.append(a)
            if b is not None and math.dist(a["e"], b["s"]) > 1e-9:
                out.append({"k": "L", "s": a["e"], "e": b["s"]})
        out.append({"k": "L", "s": offs[-1]["e"], "e": tuple(run[-1]["e"])})
        run.clear()
    try:
        for g, o in order:
            if o:
                run.append(g)
            else:
                flush()
                out.append(g)
        flush()
        pk = make_valid(Polygon(segs_ring(segs)))
        rest = part.difference(pk)
        npoly = Polygon(segs_ring(out))
        if npoly.is_valid and npoly.area > pk.area and npoly.intersection(rest).area < 0.01:
            return out, sum(fl)
    except (ValueError, ZeroDivisionError):
        pass
    # rezerva: zona din jurul buzunarului fara materialul ramas (poligon)
    g = make_valid(Polygon(segs_ring(segs)))
    P = g.buffer(e, join_style=2, mitre_limit=2.0).difference(part.difference(g))
    P = max(getattr(P, "geoms", [P]), key=lambda q: q.intersection(g).area if q.geom_type == "Polygon" else -1)
    ring = list(P.exterior.coords)[:-1]
    return [{"k": "L", "s": tuple(ring[i]), "e": tuple(ring[(i + 1) % len(ring)])} for i in range(len(ring))], sum(fl)


def _pick_mill(lib, region, segs, inside, kind, contours, blank=None, dmax=None):
    """Cea mai mare freza din tabel care incape si da un traseu valid -> (scula, plan, nota) sau (None, None, nota)."""
    from shapely.geometry import Polygon
    poly = Polygon(segs_ring(segs)) if segs else region
    rmin = _concave_rmin(segs, poly, inside)
    mills = sorted((t for t in lib if t["kind"] == "mill"), key=lambda t: -t["D"])
    note = ""
    for t in mills:
        D = t["D"]
        if dmax and D > dmax + 1e-9:
            continue
        if rmin is not None and D / 2 > rmin + 1e-6:
            continue
        if inside and region.buffer(-D / 2 * 1.02).is_empty:
            continue
        try:
            plan = mill_plan(kind, contours, D, 0.2, blank=blank)
        except Exception as ex:
            plan = str(ex)
        if isinstance(plan, str):
            note = plan
            continue
        return t, plan, ""
    return None, None, note or "nicio freza din tabel nu incape"


def feat_hole_elems(c, r, d, z0, bot, lib):
    """Profilul tinta al unei gauri: [(raza, z, k)] -> z(dist) = min(z - k (raza - dist)) pentru dist <= raza."""
    E, top_r = [], r
    through = d["tip"] == "str"
    zb = bot if through else z0 - d["d"]
    if d.get("fil"):
        dn, P = thread_parse(d["fil"])
        dd = thread_data(dn, P)["drill"]
        top_r = dn / 2
        if through:
            E += [(dn / 2, bot, 0.0), (dd / 2, bot, 0.0)]
        else:
            E += [(dn / 2, z0 - d["fd"], 0.0), (dd / 2, z0 - d["d"], 0.0), (dd / 2, z0 - d["d"], DRILL_K)]
    elif _lib_find(lib, "drill", r * 2) or (d.get("h7") and _lib_find(lib, "ream", r * 2)):
        E.append((r, zb, 0.0))
        if not through:
            E.append((r if not d.get("h7") else _h7_pre(lib, r * 2) / 2, zb, DRILL_K))
    else:                                               # frezata: fund plat
        E.append((r, zb, 0.0))
    if d.get("lam", 0) > 0:
        E.append((d["lam"] / 2, z0 - d["ld"], 0.0))
        top_r = max(top_r, d["lam"] / 2)
    if d.get("tes", 0) > 0:
        E.append((top_r + d["tes"], z0, CENTER_K))
    return [(round(a, 4), round(b, 4), round(k, 4)) for a, b, k in E]


def _h7_pre(lib, D):
    """Burghiul inainte de alezorul H7: cel mai mare din tabel cu D - 0,5 <= d <= D - 0,15."""
    c = [t["D"] for t in lib if t["kind"] == "drill" and D - 0.5 - 1e-9 <= t["D"] <= D - 0.15 + 1e-9]
    return max(c) if c else D - 0.2


def feat_target(doc, z0=0.0, lib=None):
    """Piesa tinta pentru simulatoare (coordonatele programului = ale desenului): top, bot, outline, pockets, holes."""
    F = feat_collect(doc)
    bl = feat_blank(doc)
    lib = lib or tool_lib()
    if F["extr"] is None and not F["pock"] and not F["holes"]:
        return None
    th = bl["th"] if bl else max([p[2]["d"] for p in F["pock"]] + [h[2].get("d", 0) for h in F["holes"]] + [10]) + 5
    bot = z0 - th
    rr = lambda ring: [[round(p[0], 4), round(p[1], 4)] for p in ring]
    return dict(top=z0, bot=round(bot, 4), outline=rr(F["extr"][1]) if F["extr"] else None,
                pockets=[dict(ring=rr(ring), holes=[rr(i[1]) for i in isl], z=round(max(z0 - d["d"], bot), 4))
                         for _s, ring, d, isl in F["pock"]],
                holes=[dict(x=round(c[0], 4), y=round(c[1], 4), e=feat_hole_elems(c, r, d, z0, bot, lib))
                       for c, r, d in F["holes"]])


def feat_target_box(tg, m=5.0):
    """Semifabricatul din gabaritul piesei tinte (fara Extrudare piesa): buzunare + gauri + m."""
    xs, ys = [], []
    for p in tg["pockets"]:
        xs += [q[0] for q in p["ring"]]
        ys += [q[1] for q in p["ring"]]
    for h in tg["holes"]:
        r = max(e[0] for e in h["e"])
        xs += [h["x"] - r, h["x"] + r]
        ys += [h["y"] - r, h["y"] + r]
    if tg.get("outline"):
        xs += [q[0] for q in tg["outline"]]
        ys += [q[1] for q in tg["outline"]]
    if not xs:
        xs, ys = [0, 100], [0, 100]
    return dict(x0=min(xs) - m, y0=min(ys) - m, x1=max(xs) + m, y1=max(ys) + m, th=round(tg["top"] - tg["bot"], 4))


def feat_ops(doc, s, mat, lib=None):
    """Operatiile automate din directive -> (lista de operatii cu cheia "label", note). s = setarile postprocesorului
    (z0, zend, smax, zs). Ordinea: planare, buzunare, centruire, gaurire, alezare, lamare / gauri frezate, tarodare,
    contur exterior."""
    from shapely.geometry import Polygon, box as sbox
    lib = lib or tool_lib()
    F = feat_collect(doc)
    notes = list(F["warn"])
    bl = feat_blank(doc)
    z0, smax = float(s.get("z0", 0.0)), s.get("smax")
    zt = bl["zt"] if bl else 0.0
    zs = max(float(s.get("zs", z0 + 25)), z0 + zt + 5)
    clamps = feat_clamps(doc, z0)
    if clamps:
        ztop = max(c["top"] for c in clamps)
        if zs < ztop + CLAMP_SAFE:
            zs = round(ztop + CLAMP_SAFE, 4)
            notes.append(f"Bride: Z de siguranta (ciclu / retragere) ridicat la {ro_num(zs)} = varful bridei "
                         f"+ {ro_num(CLAMP_SAFE)}.")
    th = bl["th"] if bl else None
    base = dict(mat=mat, origin="ORIGINEA DESENULUI (0,0)", doc_id=id(doc), o=(0.0, 0.0), piece="")
    mills, drills, groups = [], [], []

    def mill_op(label, kind, t, plan, depth, extra=None):
        c = mill_cut_data(t["mat"], mat, t["D"], t.get("z") or 3, smax)
        op = dict(base, label=label, kind=kind, tool=t["mat"], T=t["T"], D=t["D"], z=t.get("z") or 3, depth=depth,
                  vs=round(min(depth, max(0.5 * t["D"], 1.0)), 3), zs=zs, zr=zs, ra=2.0, ramp=3.0, S=c["S"], F=c["F"],
                  FA=c["FA"], plan=plan, stock_r=0.2 if kind != "face" else 0.0)
        op.update(extra or {})
        if clamps:
            op["clamps"] = [(c["x0"], c["y0"], c["x1"], c["y1"], c["top"]) for c in clamps]
        return op

    def under_clamp(c, rr):
        """Brida peste cercul (c, rr) (+ CLAMP_CLEAR)?"""
        return next((b for b in clamps if math.hypot(c[0] - min(max(c[0], b["x0"]), b["x1"]),
                                                     c[1] - min(max(c[1], b["y0"]), b["y1"])) < rr + CLAMP_CLEAR),
                    None)

    def clamp_area(geom, rr=0.0):
        """Aria zonei prelucrate `geom` (suprafata maturata de scula) care e sub bride (+ CLAMP_CLEAR)."""
        z = [sbox(b["x0"] - rr - CLAMP_CLEAR, b["y0"] - rr - CLAMP_CLEAR, b["x1"] + rr + CLAMP_CLEAR,
                  b["y1"] + rr + CLAMP_CLEAR) for b in clamps]
        return sum(geom.intersection(q).area for q in z)

    # 1. planarea fetei
    if bl and zt > 0:
        t = next(iter(sorted((x for x in lib if x["kind"] == "face"), key=lambda x: -x["D"])), None) or \
            next(iter(sorted((x for x in lib if x["kind"] == "mill"), key=lambda x: -x["D"])), None)
        if t:
            plan = dict(rect=(bl["x0"], bl["y0"], bl["x1"], bl["y1"]), step=round(0.7 * t["D"], 3))
            mills.append(mill_op(f"Planare fata Z0 (adaos {ro_num(zt)})", "face", t, plan, zt,
                                 dict(top=zt, vs=round(min(zt, 2.0), 3))))
            if clamps and clamp_area(sbox(bl["x0"], bl["y0"], bl["x1"], bl["y1"])) > 0:
                notes.append("Planare: sub bride si langa ele (raza frezei) fata ramane neplanata - mutati bridele "
                             "dupa planare.")
        else:
            notes.append("Planare: nu exista freza frontala sau cilindro-frontala in tabel.")
    # 2. buzunare (deschise = cu laturi pe conturul piesei: freza iese din piesa pe acolo)
    part = Polygon(F["extr"][1]).buffer(0) if F["extr"] else None
    for k, (segs, ring, d, isl) in enumerate(F["pock"], 1):
        depth = d["d"] if th is None else min(d["d"], th)
        t = None
        nopen = 0
        if part is not None and any(pocket_open_flags(segs, part)):
            for tt in sorted((x for x in lib if x["kind"] == "mill"), key=lambda x: -x["D"]):
                ex = pocket_open_ext(segs, part, tt["D"] / 2 + 1.0)
                if ex is None:
                    break
                s2, nopen = ex
                region = pocket_region(segs_ring(s2), [i[1] for i in isl])
                cont = [(s2, "outer")] + [(i[0], "island") for i in isl]
                t, plan, nt = _pick_mill([tt], region, s2, True, "pocket", cont)
                if t is not None:
                    segs, ring = s2, segs_ring(s2)
                    break
        if t is None:
            region = pocket_region(ring, [i[1] for i in isl])
            cont = [(segs, "outer")] + [(i[0], "island") for i in isl]
            t, plan, nt = _pick_mill(lib, region, segs, True, "pocket", cont)
            nopen = 0
        if t is None:
            notes.append(f"Buzunar {k}: {nt}")
            continue
        if nopen:
            notes.append(f"Buzunar {k} DESCHIS ({nopen} {'latura' if nopen == 1 else 'laturi'} pe conturul piesei): freza Ø{ro_num(t['D'])} iese "
                         f"pe acolo cu {ro_num(t['D'] / 2 + 1)} mm in afara piesei.")
        n = _sharp_corners(segs, True, part if nopen else None)
        if n and _concave_rmin(segs, Polygon(ring), True) is None:
            notes.append(f"Buzunar {k}: {n} colturi ascutite - raman colturi cu raza frezei R{ro_num(t['D'] / 2)}.")
        mills.append(mill_op(f"Buzunar {k} adancime {ro_num(depth)}" + (f", {len(isl)} insule" if isl else ""),
                             "pocket", t, plan, depth))
        if clamps and clamp_area(region) > 0:
            notes.append(f"Buzunar {k}: o parte e sub o brida (cu raza frezei) - acolo ramane material.")
    # 3. gauri: grupuri cu aceeasi directiva si acelasi diametru
    for c, r, d in F["holes"]:
        rr = max(r, d.get("lam", 0) / 2, 8.0 if d.get("fil") or d.get("tes", 0) > 0 else r)    # + centruitor
        if clamps and under_clamp(c, rr):
            notes.append(f"Gaura X{ro_num(round(c[0], 3))} Y{ro_num(round(c[1], 3))}: sub brida - nu se prelucreaza "
                         "(mutati brida).")
            continue
        key = (round(2 * r, 3), tuple(sorted((k, str(v)) for k, v in d.items())))
        g = next((g for g in groups if g["key"] == key), None)
        if g is None:
            g = dict(key=key, D=2 * r, d=d, pts=[])
            groups.append(g)
        g["pts"].append(c)
    seq = {"center": [], "drill": [], "ream": [], "cbore": [], "tap": []}
    for g in groups:
        D, d, pts = g["D"], g["d"], g["pts"]
        through = d["tip"] == "str"
        if through and th is None:
            notes.append(f"Gauri Ø{ro_num(D)} strapunse fara Extrudare piesa: grosimea se ia 10 mm.")
        thk = th if th is not None else 10.0
        dep = thk + 0.5 if through else d["d"]
        name = f"Ø{ro_num(D)}"
        dn = P = None
        if d.get("fil"):
            try:
                dn, P = thread_parse(d["fil"])
            except ValueError as ex:
                notes.append(f"Gauri {d['fil']}: {ex}")
                continue
            dd = thread_data(dn, P)["drill"]
            name = thread_name(dn, P)
            dep = thk + 0.5 if through else d["d"]
        elif d.get("h7"):
            dd = _h7_pre(lib, D)
            name = f"Ø{ro_num(D)} H7"
        else:
            dd = D
        drill = _lib_find(lib, "drill", dd)
        top_r = dn / 2 if dn else D / 2
        if drill is None and not dn and not d.get("h7"):     # gaura frezata (interpolare circulara) - fund plat
            from shapely.geometry import Point
            for k, c in enumerate(pts, 1):
                cs = circle_segs(c, D / 2)
                t, plan, nt = _pick_mill(lib, Point(c).buffer(D / 2, 64), cs, True, "pocket", [(cs, "outer")])
                if t is None:
                    notes.append(f"Gaura {name}: nu exista burghiu Ø{ro_num(dd)} si {nt}.")
                    break
                seq["cbore"].append(mill_op(f"Gaura {name} frezata ({k}/{len(pts)})", "pocket", t, plan, dep))
            if d.get("tes", 0) > 0:
                notes.append(f"Gauri {name} frezate: tesitura nu se face automat.")
        cen = _lib_find(lib, "center")
        if drill is not None or dn or d.get("h7"):
            if cen:
                sd = top_r + d["tes"] if d.get("tes", 0) > 0 else min(0.3 * dd, cen["D"] / 2)
                if sd > cen["D"] / 2 + 1e-9:
                    notes.append(f"Gauri {name}: tesitura {ro_num(d['tes'])} nu incape in centruitorul "
                                 f"Ø{ro_num(cen['D'])} - se centruieste doar.")
                    sd = min(0.3 * dd, cen["D"] / 2)
                seq["center"].append(("G82", cen, sd, False, pts, f"Centruire {name}", dict(simtype="center")))
            if drill is not None:
                cyc = "G83" if dep > 3 * dd else "G82"
                seq["drill"].append((cyc, drill, dep, True, pts, f"Gaurire {name} burghiu Ø{ro_num(dd)}", {}))
            else:
                notes.append(f"Gauri {name}: lipseste burghiul Ø{ro_num(dd)} din tabel.")
        if d.get("h7"):
            rm = _lib_find(lib, "ream", D)
            if rm:
                seq["ream"].append(("G85", rm, thk + 0.5 if through else d["d"], False, pts, f"Alezare {name}", {}))
            else:
                notes.append(f"Gauri {name}: lipseste alezorul Ø{ro_num(D)} H7 din tabel.")
        if d.get("lam", 0) > 0:
            for k, c in enumerate(pts, 1):
                cs = circle_segs(c, d["lam"] / 2)
                from shapely.geometry import Point
                t, plan, nt = _pick_mill(lib, Point(c).buffer(d["lam"] / 2, 64), cs, True, "pocket", [(cs, "outer")])
                if t is None:
                    notes.append(f"Lamaj Ø{ro_num(d['lam'])}: {nt}")
                    break
                seq["cbore"].append(mill_op(f"Lamaj Ø{ro_num(d['lam'])} x {ro_num(d['ld'])} ({k}/{len(pts)})",
                                            "pocket", t, plan, d["ld"]))
        if dn:
            tp = _lib_find(lib, "tap", dn, P=P)
            if tp:
                seq["tap"].append(("G84", tp, thk + 2 * P if through else d["fd"], False, pts, f"Tarodare {name}",
                                   dict(thr=name, P=P, rigid=True)))
            else:
                notes.append(f"Gauri {name}: lipseste tarodul {name} din tabel.")

    def drill_op(cyc, t, dep, tip, pts, label, extra):
        P = extra.get("P")
        c = cut_data(cyc, t["mat"], mat, t["D"], P, smax)
        op = dict(base, label=label, cycle=cyc, tool=t["mat"], T=t["T"], D=t["D"], thr="", P=None,
                  pts=[(k, round(x, 4), round(y, 4)) for k, (x, y) in enumerate(pts, 1)], zs=zs, r=2.0,
                  depth=round(dep, 4), tip=tip, H=0, peck=round(t["D"], 3) if cyc == "G83" else 0.0, S=c["S"], F=c["F"],
                  rigid=False, hole_d=[t["D"]])
        op.update(extra)
        if clamps:
            op["clamps"] = [(c["x0"], c["y0"], c["x1"], c["y1"], c["top"]) for c in clamps]
        return op

    for kind in ("center", "drill", "ream", "cbore", "tap"):
        if kind == "cbore":
            drills.extend(seq[kind])
            continue
        merged = []
        for item in seq[kind]:
            cyc, t, dep, tip, pts, label, extra = item
            m = next((m for m in merged if m[0] == cyc and m[1]["T"] == t["T"] and abs(m[2] - dep) < 1e-6
                      and m[6] == extra), None)
            if m:
                m[4].extend(pts)
                m[5].append(label.split(" ", 1)[-1])
            else:
                merged.append([cyc, t, dep, tip, list(pts), [label], extra])
        for cyc, t, dep, tip, pts, labels, extra in merged:
            lab = labels[0] + (" + " + ", ".join(labels[1:]) if len(labels) > 1 else "")
            pts = [(p[1], p[2]) for p in order_nearest([(k, x, y) for k, (x, y) in enumerate(pts)])]
            drills.append(drill_op(cyc, t, dep, tip, pts, f"{lab} ({len(pts)})", extra))
    # 4. conturul exterior (ultimul: piesa se desprinde de semifabricat)
    ext = []
    if F["extr"] is not None:
        segs, ring, d = F["extr"]
        bx = sbox(bl["x0"], bl["y0"], bl["x1"], bl["y1"]) if bl else None
        t, plan, nt = _pick_mill(lib, Polygon(ring), segs, False, "ext", [(segs, "outer")], blank=bx)
        if t is None:
            notes.append(f"Contur exterior: {nt}")
        else:
            ext.append(mill_op(f"Contur exterior grosime {ro_num(d['th'])}", "ext", t, plan, float(d["th"])))
    return mills[:1] + mills[1:] + drills + ext, notes


# ======================================================================= sectiune pe traseu (din directivele 3D)
SEC_APPID = "DXFMGR_SEC"                    # (1000 "SEC", litera, rol "path" / "geo", 1040 inversat, 1010 origine)
SEC_LAYER = "SECTIUNE"


def _line_seg_ts(p, q, sg):
    """Parametrii t in [0, 1] ai intersectiilor segmentului p-q cu un element exact {"k": L / A, ...}."""
    (x1, y1), (x2, y2) = p, q
    dx, dy = x2 - x1, y2 - y1
    out = []
    if sg["k"] == "L":
        (ax, ay), (bx, by) = sg["s"], sg["e"]
        ex, ey = bx - ax, by - ay
        den = dx * ey - dy * ex
        if abs(den) < 1e-12:
            return out
        t = ((ax - x1) * ey - (ay - y1) * ex) / den
        u = ((ax - x1) * dy - (ay - y1) * dx) / den
        if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
            out.append(min(max(t, 0.0), 1.0))
        return out
    (cx, cy), R = sg["c"], sg["R"]
    fx, fy = x1 - cx, y1 - cy
    a = dx * dx + dy * dy
    b = 2 * (fx * dx + fy * dy)
    c = fx * fx + fy * fy - R * R
    disc = b * b - 4 * a * c
    if a < 1e-18 or disc < 0:
        return out
    a_s = math.atan2(sg["s"][1] - cy, sg["s"][0] - cx)
    a_e = math.atan2(sg["e"][1] - cy, sg["e"][0] - cx)
    sw = (a_e - a_s) % (2 * math.pi) if sg.get("ccw", True) else (a_s - a_e) % (2 * math.pi)
    if sw < 1e-12:
        sw = 2 * math.pi
    for sgn in (-1, 1):
        t = (-b + sgn * math.sqrt(disc)) / (2 * a)
        if -1e-9 <= t <= 1 + 1e-9:
            ang = math.atan2(y1 + t * dy - cy, x1 + t * dx - cx)
            rel = (ang - a_s) % (2 * math.pi) if sg.get("ccw", True) else (a_s - ang) % (2 * math.pi)
            if rel <= sw + 1e-9 or rel >= 2 * math.pi - 1e-9:
                out.append(min(max(t, 0.0), 1.0))
    return out


def sec_path_pts(e):
    """Traseul sectiunii din LINE / polilinie (arcele impartite la ~0,2 mm) -> puncte [(x, y)]."""
    t = e.dxftype()
    if t == "LINE":
        return [(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]
    if t in ("LWPOLYLINE", "POLYLINE"):
        from ezdxf import path as ezpath
        pts = [(v.x, v.y) for v in ezpath.make_path(e).flattening(0.005, segments=8)]
        out = []
        for p in pts:
            if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-9:
                out.append(p)
        return out if len(out) >= 2 else None
    return None


def sec_zfun(doc, z0=0.0, lib=None):
    """(z(x, y) al piesei tinte, piesa tinta, elementele exacte ale marginilor) sau (None, None, None)."""
    from shapely.geometry import Polygon, Point
    from shapely.prepared import prep
    tg = feat_target(doc, z0, lib)
    if tg is None:
        return None, None, None
    F = feat_collect(doc)
    segs = []
    if F["extr"]:
        segs += F["extr"][0]
    for sg, _ring, _d, isl in F["pock"]:
        segs += sg
        for s_, _r in isl:
            segs += s_
    for h in tg["holes"]:
        for r in sorted({e[0] for e in h["e"]}):
            segs += circle_segs((h["x"], h["y"]), r)
    out_p = prep(Polygon(tg["outline"]).buffer(0)) if tg.get("outline") else None
    pk = [(prep(Polygon(p["ring"]).buffer(0)), [prep(Polygon(i).buffer(0)) for i in p["holes"]], p["z"])
          for p in tg["pockets"]]
    top, bot = tg["top"], tg["bot"]

    def z(x, y):
        pt = Point(x, y)
        if out_p is not None and not out_p.contains(pt):
            return bot
        v = top
        for P, I, zz in pk:
            if zz < v and P.contains(pt) and not any(i.contains(pt) for i in I):
                v = zz
        for h in tg["holes"]:
            d = math.hypot(x - h["x"], y - h["y"])
            for r, ze, k in h["e"]:
                if d <= r + 1e-9:
                    v = min(v, ze - k * (r - d))
        return max(v, bot)
    return z, tg, segs


def feat_zgrid(doc, n=110, z0=0.0, lib=None):
    """Piesa tinta pe o grila (vectorizat, pentru vizualizarea 3D): (X, Y, Z, inauntru, piesa tinta) sau None."""
    import shapely
    from shapely.geometry import Polygon
    tg = feat_target(doc, z0, lib)
    if tg is None:
        return None
    if tg.get("outline"):
        x0, y0, x1, y1 = Polygon(tg["outline"]).bounds
    else:
        b = feat_target_box(tg, 0.0)
        x0, y0, x1, y1 = b["x0"], b["y0"], b["x1"], b["y1"]
    m = 0.03 * max(x1 - x0, y1 - y0, 1.0)
    x0, y0, x1, y1 = x0 - m, y0 - m, x1 + m, y1 + m
    h = max(x1 - x0, y1 - y0) / n
    X, Y = np.meshgrid(np.linspace(x0, x1, max(2, int(round((x1 - x0) / h)) + 1)),
                       np.linspace(y0, y1, max(2, int(round((y1 - y0) / h)) + 1)))
    top, bot = tg["top"], tg["bot"]
    ins = shapely.contains_xy(Polygon(tg["outline"]).buffer(0), X, Y) if tg.get("outline") else np.ones(X.shape, bool)
    Z = np.full(X.shape, float(top))
    for p in tg["pockets"]:
        c = shapely.contains_xy(Polygon(p["ring"]).buffer(0), X, Y)
        for i in p["holes"]:
            c &= ~shapely.contains_xy(Polygon(i).buffer(0), X, Y)
        Z = np.where(c, np.minimum(Z, p["z"]), Z)
    for hh in tg["holes"]:
        d = np.hypot(X - hh["x"], Y - hh["y"])
        for r, ze, k in hh["e"]:
            Z = np.where(d <= r + 1e-9, np.minimum(Z, ze - k * (r - d)), Z)
    Z = np.maximum(Z, bot)
    Z = np.where(ins, Z, bot)
    return X, Y, Z, ins, tg


def section_profile(doc, pts, z0=0.0, lib=None, n_cone=24):
    """Profilul sectiunii pe traseu: dict(L, top, bot, runs = [[(s, z), ...] portiunile cu material, conturul de sus],
    levels = adancimile distincte). Peretii sunt exacti (intersectii cu liniile / arcele reale)."""
    zf, tg, segs = sec_zfun(doc, z0, lib)
    if zf is None:
        return None
    top, bot = tg["top"], tg["bot"]
    cones = [(h["x"], h["y"], r) for h in tg["holes"] for r, _z, k in h["e"] if k > 0]
    prof, s0 = [], 0.0
    for p, q in zip(pts[:-1], pts[1:]):
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L < 1e-12:
            continue
        ts = {0.0, 1.0}
        for sg in segs:
            ts.update(_line_seg_ts(p, q, sg))
        ts = sorted(ts)
        P = lambda t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
        for a, b in zip(ts[:-1], ts[1:]):
            if (b - a) * L < 1e-7:
                continue
            m = P((a + b) / 2)
            cone = any(math.hypot(m[0] - cx, m[1] - cy) < r for cx, cy, r in cones)
            ks = [a + (b - a) * i / n_cone for i in range(n_cone + 1)] if cone else None
            if ks:
                for t in ks:
                    t_ = min(max(t, a + 1e-9), b - 1e-9)
                    prof.append((s0 + t * L, zf(*P(t_))))
            else:
                zz = zf(*m)
                prof += [(s0 + a * L, zz), (s0 + b * L, zz)]
        s0 += L
    runs, cur = [], []
    for s, zz in prof:
        if zz > bot + 1e-6:
            cur.append((round(s, 6), round(zz, 6)))
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    levels = sorted({round(a[1], 4) for r in runs for a, b in zip(r[:-1], r[1:])       # doar funduri plate
                     if abs(a[1] - b[1]) < 1e-6 and b[0] - a[0] > 0.01 and bot + 1e-6 < a[1] < top - 1e-6},
                    reverse=True)
    from shapely.geometry import LineString, Point
    pl = LineString(pts)
    for h in tg["holes"]:                               # gauri cu varf conic: adancimea partii cilindrice
        dist = pl.distance(Point(h["x"], h["y"]))
        for r, ze, k in h["e"]:
            if k == 0 and dist < r - 1e-6 and bot + 1e-6 < ze < top - 1e-6 and round(ze, 4) not in levels:
                levels.append(round(ze, 4))
    levels.sort(reverse=True)
    return dict(L=s0, top=top, bot=bot, runs=runs, levels=levels)


def sec_polys(prof):
    """Portiunile cu material ale sectiunii ca poligoane shapely in (s, z)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    ps = []
    for r in prof["runs"]:
        ring = [(r[0][0], prof["bot"])] + r + [(r[-1][0], prof["bot"])]
        try:
            g = Polygon(ring).buffer(0)
        except Exception:
            continue
        if not g.is_empty:
            ps.append(g)
    u = unary_union(ps) if ps else None
    if u is None or u.is_empty:
        return []
    return list(u.geoms) if hasattr(u, "geoms") else [u]


def sec_orient(pts, flip=False):
    """Traseul orientat: privirea (sagetile) = stanga sensului de mers; implicit spre +Y (la traseu vertical spre -X)."""
    d = (pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1])
    n = (-d[1], d[0])
    rev = n[1] < -1e-9 or (abs(n[1]) <= 1e-9 and n[0] > 0)
    if rev != bool(flip):
        pts = pts[::-1]
    return list(pts)


def sec_tag(e, letter, role, flip=False, origin=(0.0, 0.0)):
    e.set_xdata(SEC_APPID, [(1000, "SEC"), (1000, letter), (1000, role), (1040, 1.0 if flip else 0.0),
                            (1010, (float(origin[0]), float(origin[1]), 0.0))])


def sec_info(e):
    """(litera, rol, inversat, origine) sau None."""
    try:
        if not e.has_xdata(SEC_APPID):
            return None
        x = e.get_xdata(SEC_APPID)
        if len(x) < 3 or x[0].value != "SEC":
            return None
        flip = bool(x[3].value) if len(x) > 3 else False
        o = (x[4].value[0], x[4].value[1]) if len(x) > 4 else None
        return x[1].value, x[2].value, flip, o
    except Exception:
        return None


def sec_entities(doc, letter=None, role=None):
    out = []
    for e in doc.modelspace():
        i = sec_info(e)
        if i and (letter is None or i[0] == letter) and (role is None or i[1] == role):
            out.append(e)
    return out


def sec_letters(doc):
    return sorted({sec_info(e)[0] for e in sec_entities(doc, role="path")})


def sec_default_origin(doc, pts, prof, h, scale=1.0):
    """Locul sectiunii: sub piesa (si sub sectiunile existente); traseu orizontal -> aliniata pe X cu traseul."""
    ents = [e for e in doc.modelspace() if is_profile_entity(e) or (sec_info(e) and sec_info(e)[1] == "geo")]
    ext = bbox.extents(ents) if ents else None
    xmin, ymin = (ext.extmin.x, ext.extmin.y) if ext is not None and ext.has_data else (0.0, 0.0)
    dx, dy = pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1]
    x0 = pts[0][0] if abs(dx) >= 3 * abs(dy) and dx > 0 else xmin
    th = (prof["top"] - prof["bot"]) * scale
    return (round(x0, 4), round(ymin - 6 * h - th, 4))


def build_section(doc, path_e, letter="A", flip=False, h=5.0, dov=None, origin=None, scale=1.0, z0=0.0):
    """Sectiunea pe traseul `path_e` (LINE / polilinie) din directivele 3D: conturul (gros), hasura 45°, titlul
    "A-A", linia de sectiune cu sageti si litere pe traseu, cotele adancimilor (dov = override-ul cotelor; None =
    fara cote). origin = coltul stanga-sus (s = 0, Z0) al sectiunii; None = sub piesa. Intoarce (adaugate, mesaj)
    sau (None, eroare). Traseul primeste stratul SECTIUNE si XDATA (se poate reface dupa schimbarea directivelor)."""
    from shapely.geometry import LineString
    from ezdxf.enums import TextEntityAlignment
    pts = sec_path_pts(path_e)
    if not pts:
        return None, "Traseul trebuie sa fie o linie sau o polilinie."
    pts = sec_orient(pts, flip)
    prof = section_profile(doc, pts, z0)
    if prof is None:
        return None, "Desenul nu are directive 3D (Directive 3D: Extrudare piesa, Buzunar, Gauri)."
    polys = sec_polys(prof)
    if not polys:
        return None, "Traseul nu trece prin piesa."
    if origin is None:
        origin = sec_default_origin(doc, pts, prof, h, scale)
    msp = doc.modelspace()
    if SEC_LAYER not in doc.layers:
        doc.layers.add(SEC_LAYER, color=7)
    if SEC_APPID not in doc.appids:
        doc.appids.new(SEC_APPID)
    r12 = doc.dxfversion <= "AC1009"
    ox, oy = origin
    top = prof["top"]
    X = lambda s, z: (ox + s * scale, oy + (z - top) * scale)
    added = []

    def tag(e):
        sec_tag(e, letter, "geo", flip, origin)
        added.append(e)
        return e
    at = {"layer": SEC_LAYER}
    atk = dict(at, lineweight=50) if not r12 else at
    # conturul sectiunii + hasura
    sp = max(1.0, min(4.0, (prof["top"] - prof["bot"]) * scale / 6))
    for g in polys:
        for ring in [g.exterior] + list(g.interiors):
            cs = [X(*c) for c in list(ring.coords)[:-1]]
            tag(msp.add_lwpolyline(cs, close=True, dxfattribs=atk))
        minx, miny, maxx, maxy = g.bounds
        c0 = (minx - (maxy - miny)) * scale
        k = 0
        while True:
            c = c0 + k * sp
            k += 1
            if c > maxx * scale + 1e-9:
                break
            # dreapta la 45° in coordonate de desen: X - Y = const
            ln = LineString([(c / scale, miny - 1), (c / scale + (maxy - miny + 2), maxy + 1)])
            seg = g.intersection(ln)
            for part in getattr(seg, "geoms", [seg]):
                if part.is_empty or part.geom_type != "LineString" or part.length < 1e-6:
                    continue
                (a1, b1), (a2, b2) = list(part.coords)[0], list(part.coords)[-1]
                tag(msp.add_line(X(a1, b1), X(a2, b2), dxfattribs=dict(at, color=8)))
    # titlul
    tw = prof["L"] * scale
    tag(msp.add_text(f"{letter}-{letter}", dxfattribs=dict(at, height=1.4 * h)).set_placement(
        (ox + tw / 2, oy + 1.6 * h), align=TextEntityAlignment.BOTTOM_CENTER))
    # cotele adancimilor (din Z0), in stanga
    if dov is not None:
        xl = ox + min(r[0][0] for r in prof["runs"]) * scale
        lv = list(prof["levels"]) + [prof["bot"]]
        for i, zz in enumerate(lv):
            try:
                ov_ = dict(dov, dimlfac=1.0 / scale) if scale != 1.0 else dov
                o_ = msp.add_linear_dim(base=(xl - (3 + 2.5 * i) * h, oy), p1=(xl, oy),
                                        p2=(xl, oy + (zz - top) * scale), angle=90, dimstyle="EZDXF",
                                        override=ov_, dxfattribs={"layer": "COTE"})
                o_.render()
                tag(o_.dimension)
            except Exception:
                pass
    # linia de sectiune pe plan: traseul (subtire, linie-punct), capete groase, sageti, litere
    lt = "SECTIUNE_LP"                                  # linie-punct (ISO), lungimile dupa inaltimea textului
    if lt not in doc.linetypes:
        k = h / 3.5
        doc.linetypes.add(lt, pattern=[18 * k, 12 * k, -2.5 * k, 0.0, -2.5 * k], description="Sectiune __ . __ .")
    path_e.dxf.layer = SEC_LAYER
    path_e.dxf.linetype = lt
    sec_tag(path_e, letter, "path", flip, origin)
    for P0, P1 in ((pts[0], pts[1]), (pts[-1], pts[-2])):
        L = math.hypot(P1[0] - P0[0], P1[1] - P0[1]) or 1.0
        d = ((P1[0] - P0[0]) / L, (P1[1] - P0[1]) / L)
        tag(msp.add_line(P0, (P0[0] + d[0] * 2 * h, P0[1] + d[1] * 2 * h), dxfattribs=dict(atk, linetype="CONTINUOUS")))
    for P0, P1, sgn in ((pts[0], pts[1], 1), (pts[-1], pts[-2], -1)):
        L = math.hypot(P1[0] - P0[0], P1[1] - P0[1]) or 1.0
        d = ((P1[0] - P0[0]) / L, (P1[1] - P0[1]) / L)          # spre interiorul traseului
        dd = (pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]) if sgn > 0 else (pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1])
        ln_ = math.hypot(*dd) or 1.0
        n = (-dd[1] / ln_, dd[0] / ln_)                         # privirea = stanga sensului de mers
        b = (P0[0] + d[0] * h, P0[1] + d[1] * h)
        tip = (b[0] + n[0] * 3 * h, b[1] + n[1] * 3 * h)
        tag(msp.add_line(b, (b[0] + n[0] * 2 * h, b[1] + n[1] * 2 * h), dxfattribs=at))
        q1 = (tip[0] - n[0] * h + d[0] * 0.35 * h, tip[1] - n[1] * h + d[1] * 0.35 * h)
        q2 = (tip[0] - n[0] * h - d[0] * 0.35 * h, tip[1] - n[1] * h - d[1] * 0.35 * h)
        tag(msp.add_solid([tip, q1, q2, q2], dxfattribs=at))
        lp = (tip[0] - d[0] * 1.3 * h, tip[1] - d[1] * 1.3 * h)
        tag(msp.add_text(letter, dxfattribs=dict(at, height=1.2 * h)).set_placement(
            lp, align=TextEntityAlignment.MIDDLE_CENTER))
    added = [e for e in added if e is not None]
    msg = (f"Sectiunea {letter}-{letter}: traseu {ro_num(round(prof['L'], 3))} mm, {len(polys)} portiuni de material, "
           f"grosime {ro_num(round(prof['top'] - prof['bot'], 3))}" +
           (f", adancimi {', '.join(ro_num(round(prof['top'] - z, 3)) for z in prof['levels'])}" if prof["levels"] else "") + ".")
    return added, msg




# ======================================================================= piesa din bloc (Atelier 3D)
# Blocul (semifabricatul) ocupa X 0..L, Y 0..W, Z -H..0. Fiecare fata are sistemul ei: originea = coltul stanga-jos al
# fetei FINITE vazute din afara, x spre dreapta, y in sus, z = normala spre afara (scula vine dinspre +z, adancimile
# spre z-). Fidia (vertical, 3 axe) lucreaza doar fata Sus; Fermat (orizontal, masa indexata B) fetele laterale.
FACES = {"sus": "Sus", "fata": "Fata", "dreapta": "Dreapta", "spate": "Spate", "stanga": "Stanga"}
MACHINE_FACES = {"fidia": ["sus"], "fermat": ["fata", "dreapta", "spate", "stanga"]}
MACHINE_NAMES = {"fidia": "Fidia - centru vertical (3 axe, fata Sus)",
                 "fermat": "Fermat WFT 13 - centru orizontal (4 axe: masa indexata B, fetele laterale)"}
B_DEFAULT = {"fata": 0.0, "dreapta": 90.0, "spate": 180.0, "stanga": 270.0}
OP_NAMES = {"planare": "Planare", "contur": "Contur exterior", "buzunar": "Buzunar", "canal": "Canal",
            "gauri": "Gauri", "brida": "Brida"}


def new_project(L=200.0, W=120.0, H=60.0, machine="fidia"):
    """Proiect nou: bloc L x W x H, masina, fara operatii."""
    return dict(versiune=1, nume="PIESA", masina=machine, material=PIECE_MATERIALS[0], bloc=dict(L=L, W=W, H=H),
                B=dict(B_DEFAULT), schite=[], ops=[])


def planare_of(proj):
    """Adaosul planat pe fiecare fata: {fata: mm}."""
    a = {f: 0.0 for f in FACES}
    for op in proj["ops"]:
        if op["tip"] == "planare" and not op.get("oprit"):
            a[op["fata"]] += float(op["a"])
    return a


def finished_box(proj):
    """Blocul dupa planari: (X0, X1, Y0, Y1, Z0, Z1)."""
    b, a = proj["bloc"], planare_of(proj)
    return (a["stanga"], b["L"] - a["dreapta"], a["fata"], b["W"] - a["spate"], -b["H"], -a["sus"])


def face_frame(proj, face):
    """Sistemul fetei: dict(o, ux, uy, n, w, h, depth) - o, ux, uy, n vectori numpy in coordonatele blocului."""
    X0, X1, Y0, Y1, Z0, Z1 = finished_box(proj)
    v = lambda *q: np.array(q, float)
    F = {"sus": (v(X0, Y0, Z1), v(1, 0, 0), v(0, 1, 0), X1 - X0, Y1 - Y0, Z1 - Z0),
         "fata": (v(X0, Y0, Z0), v(1, 0, 0), v(0, 0, 1), X1 - X0, Z1 - Z0, Y1 - Y0),
         "dreapta": (v(X1, Y0, Z0), v(0, 1, 0), v(0, 0, 1), Y1 - Y0, Z1 - Z0, X1 - X0),
         "spate": (v(X1, Y1, Z0), v(-1, 0, 0), v(0, 0, 1), X1 - X0, Z1 - Z0, Y1 - Y0),
         "stanga": (v(X0, Y1, Z0), v(0, -1, 0), v(0, 0, 1), Y1 - Y0, Z1 - Z0, X1 - X0)}[face]
    o, ux, uy, w, h, d = F
    return dict(o=o, ux=ux, uy=uy, n=np.cross(ux, uy), w=float(w), h=float(h), depth=float(d))


def to_world(fr, x, y, z=0.0):
    """Punct din coordonatele fetei in coordonatele blocului."""
    return fr["o"] + fr["ux"] * x + fr["uy"] * y + fr["n"] * z


def raw_face_box(proj, face):
    """Fata blocului BRUT in coordonatele fetei finite: (x0, y0, x1, y1, adaos)."""
    fr = face_frame(proj, face)
    b = proj["bloc"]
    pts = [np.array((x, y, z)) for x in (0, b["L"]) for y in (0, b["W"]) for z in (-b["H"], 0)]
    loc = [(float(np.dot(p - fr["o"], fr["ux"])), float(np.dot(p - fr["o"], fr["uy"])),
            float(np.dot(p - fr["o"], fr["n"]))) for p in pts]
    return (min(q[0] for q in loc), min(q[1] for q in loc), max(q[0] for q in loc), max(q[1] for q in loc),
            max(q[2] for q in loc))


# ---- contururi (segs exacte: {"k": "L", s, e} / {"k": "A", s, e, c, R, ccw})
def rect_segs(x, y, L, W, R=0.0):
    """Dreptunghi (colt stanga-jos x, y) cu colturi rotunjite R, CCW."""
    R = max(0.0, min(float(R), L / 2 - 1e-6, W / 2 - 1e-6))
    if R <= 1e-9:
        P = [(x, y), (x + L, y), (x + L, y + W), (x, y + W)]
        return [{"k": "L", "s": P[i], "e": P[(i + 1) % 4]} for i in range(4)]
    S = []
    cs = [(x + L - R, y + R), (x + L - R, y + W - R), (x + R, y + W - R), (x + R, y + R)]
    ang = [-90, 0, 90, 180]
    for i, (c, a0) in enumerate(zip(cs, ang)):
        p0 = (c[0] + R * math.cos(math.radians(a0)), c[1] + R * math.sin(math.radians(a0)))
        p1 = (c[0] + R * math.cos(math.radians(a0 + 90)), c[1] + R * math.sin(math.radians(a0 + 90)))
        S.append({"k": "A", "s": p0, "e": p1, "c": c, "R": R, "ccw": True})
        c2 = cs[(i + 1) % 4]
        q = (c2[0] + R * math.cos(math.radians(a0 + 90)), c2[1] + R * math.sin(math.radians(a0 + 90)))
        S.append({"k": "L", "s": p1, "e": q})
    return S


def slot_segs(x1, y1, x2, y2, b):
    """Canal drept (latimea b) intre centrele (x1, y1) si (x2, y2), CCW."""
    r = b / 2
    L = math.hypot(x2 - x1, y2 - y1)
    if L < 1e-9:
        return circle_segs((x1, y1), r)
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    nx, ny = -uy, ux
    a, bb = (x1 - nx * r, y1 - ny * r), (x2 - nx * r, y2 - ny * r)
    c, d = (x2 + nx * r, y2 + ny * r), (x1 + nx * r, y1 + ny * r)
    return [{"k": "L", "s": a, "e": bb}, {"k": "A", "s": bb, "e": c, "c": (x2, y2), "R": r, "ccw": True},
            {"k": "L", "s": c, "e": d}, {"k": "A", "s": d, "e": a, "c": (x1, y1), "R": r, "ccw": True}]


def segs_move(segs, dx=0.0, dy=0.0, rot=0.0):
    """Contur rotit cu rot grade in jurul originii, apoi mutat cu dx, dy."""
    ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    f = lambda p: (p[0] * ca - p[1] * sa + dx, p[0] * sa + p[1] * ca + dy)
    out = []
    for g in segs:
        h = dict(g, s=f(g["s"]), e=f(g["e"]))
        if g["k"] == "A":
            h["c"] = f(g["c"])
        out.append(h)
    return out


def segs_bulge_pts(segs):
    """Lant inchis -> varfuri LWPOLYLINE (x, y, 0, 0, bulge)."""
    pts = []
    for g in segs:
        b = 0.0
        if g["k"] == "A":
            th = _arc_theta(g)
            b = math.tan(th / 4) * (1 if g["ccw"] else -1)
        pts.append((g["s"][0], g["s"][1], 0, 0, b))
    return pts


def seg_circle(segs):
    """(centru, raza) daca lantul e un cerc (doua arce pe acelasi cerc), altfel None."""
    if all(g["k"] == "A" for g in segs) and len({(round(g["c"][0], 6), round(g["c"][1], 6), round(g["R"], 6))
                                                   for g in segs}) == 1:
        if abs(sum(_arc_theta(g) for g in segs) - 2 * math.pi) < 1e-6:
            return tuple(segs[0]["c"]), segs[0]["R"]
    return None


def sketch_from_dxf(path, dx=0.0, dy=0.0, rot=0.0):
    """Schita de pe o fata din fisierul DXF: dict(fisier, dx, dy, rot, contururi = [segs], cercuri = [(c, r)])
    (profilele inchise; cercurile separat, pentru gauri). Coordonatele = ale fetei (dupa mutare / rotire)."""
    doc = read_dxf(path) if "read_dxf" in globals() else __import__("ezdxf").readfile(path)
    if isinstance(doc, tuple):
        doc = doc[0]
    ents = [e for e in doc.modelspace() if is_profile_entity(e)]
    con, cer = [], []
    for _ch, segs, _ring in exact_contours(ents):
        sg = segs_move(segs, dx, dy, rot)
        c = seg_circle(sg)
        if c:
            cer.append([list(c[0]), c[1]])
        else:
            con.append(sg)
    return dict(fisier=os.path.basename(path), dx=dx, dy=dy, rot=rot, contururi=con, cercuri=cer)


def op_contours(proj, op):
    """Contururile operatiei (coordonatele fetei): [segs]."""
    t = op["tip"]
    if t == "buzunar":
        if op["forma"] == "dreptunghi":
            return [rect_segs(op["x"], op["y"], op["L"], op["W"], op.get("R", 0.0))]
        if op["forma"] == "cerc":
            return [circle_segs((op["x"], op["y"]), op["D"] / 2)]
        sk = proj["schite"][op["schita"]]
        return [sk["contururi"][i] for i in op.get("contururi", []) if i < len(sk["contururi"])]
    if t == "canal":
        return [slot_segs(op["x1"], op["y1"], op["x2"], op["y2"], op["b"])]
    if t == "contur":
        sk = proj["schite"][op["schita"]]
        i = op.get("contur", 0)
        return [sk["contururi"][i]] if i < len(sk["contururi"]) else []
    if t == "brida":
        return [rect_segs(op["x"] - op["L"] / 2, op["y"] - op["W"] / 2, op["L"], op["W"])]
    return []


def op_holes(proj, op):
    """Gaurile operatiei: [(x, y)] (coordonatele fetei)."""
    if op["tip"] != "gauri":
        return []
    if op.get("sursa") == "schita":
        sk = proj["schite"][op["schita"]]
        D = float(op["D"])
        return [tuple(c) for c, r in sk["cercuri"] if abs(2 * r - D) < 0.01 or op.get("toate_cercurile")]
    pts = []
    for ln in str(op.get("puncte", "")).replace(",", ".").splitlines():
        q = [v for v in ln.replace(";", " ").split() if v]
        if len(q) >= 2:
            pts.append((float(q[0]), float(q[1])))
    return pts


def op_hole_dir(op):
    """Directiva Gauri din parametrii operatiei."""
    return dict(t="gaura", tip="str" if op.get("strapunsa", True) else "inf", d=float(op.get("adancime", 10)),
                fil=str(op.get("filet", "") or ""), fd=float(op.get("adancime_filet", 0) or 0), h7=bool(op.get("h7")),
                lam=float(op.get("lamaj", 0) or 0), ld=float(op.get("adancime_lamaj", 0) or 0),
                tes=float(op.get("tesitura", 0) or 0))


def face_doc(proj, face):
    """Desenul 2D al fetei cu directivele (pentru operatiile automate si piesa tinta)."""
    import ezdxf
    fr = face_frame(proj, face)
    doc = ezdxf.new("R2000")
    msp = doc.modelspace()
    a = planare_of(proj)[face]
    x0, y0, x1, y1, _adaos = raw_face_box(proj, face)
    outline = None
    for op in proj["ops"]:
        if op["tip"] == "contur" and op["fata"] == face and not op.get("oprit"):
            c = op_contours(proj, op)
            outline = c[0] if c else None
    if outline:
        e = msp.add_lwpolyline(segs_bulge_pts(outline), format="xyseb", close=True)
    else:
        e = msp.add_lwpolyline([(0, 0), (fr["w"], 0), (fr["w"], fr["h"]), (0, fr["h"])], close=True)
    feat_set(doc, e, dict(t="extr", th=round(fr["depth"], 4), m=0.0, zf=round(a, 4)))
    doc.a3d_blank = dict(x0=round(x0, 4), y0=round(y0, 4), x1=round(x1, 4), y1=round(y1, 4),
                         th=round(fr["depth"], 4), zt=round(a, 4))
    for op in proj["ops"]:
        if op["fata"] != face or op.get("oprit"):
            continue
        t = op["tip"]
        if t in ("buzunar", "canal"):
            for sg in op_contours(proj, op):
                c = seg_circle(sg)
                e = msp.add_circle(c[0], c[1]) if c else msp.add_lwpolyline(segs_bulge_pts(sg), format="xyseb",
                                                                              close=True)
                feat_set(doc, e, dict(t="pock", d=float(op["adancime"])))
        elif t == "gauri":
            d = op_hole_dir(op)
            for x, y in op_holes(proj, op):
                feat_set(doc, msp.add_circle((x, y), float(op["D"]) / 2), d)
        elif t == "brida":
            clamp_rect(doc, op["x"], op["y"], op["L"], op["W"], op["H"])
    return doc


def face_ops(proj, face, settings=None, lib=None):
    """Operatiile automate ale fetei (coordonatele fetei, Z0 = fata finita) -> (ops, note, doc)."""
    doc = face_doc(proj, face)
    s = dict(z0=0.0, zend=100.0, smax=8000 if proj["masina"] == "fidia" else FERMAT_SMAX["ax"], zs=25.0)
    s.update(settings or {})
    ops, notes = feat_ops(doc, s, proj["material"], lib)
    has_outline = any(op["tip"] == "contur" and op["fata"] == face and not op.get("oprit") for op in proj["ops"])
    if not has_outline:                                # fata = dreptunghiul blocului: fara contur exterior
        ops = [op for op in ops if op.get("kind") != "ext"]
        notes = [n for n in notes if not n.startswith("Contur exterior")]
    for op in ops:
        op["piece"] = (proj["nume"], f"{proj['nume']} - fata {FACES[face]}")
        op["origin"] = f"FATA {FACES[face].upper()}: COLTUL STANGA-JOS AL FETEI FINITE, Z0 PE FATA"
    return ops, notes, doc


# ---- solidul (build123d / OpenCASCADE)
def _b3d_face(fr, segs, lift=0.0):
    """Fata plana build123d din conturul exact, pe planul fetei ridicat cu lift."""
    from build123d import Edge, Wire, Face, Vector
    P = lambda q: Vector(*to_world(fr, q[0], q[1], lift))
    E = []
    for g in segs:
        if g["k"] == "L":
            if math.dist(g["s"], g["e"]) > 1e-9:
                E.append(Edge.make_line(P(g["s"]), P(g["e"])))
        else:
            th = _arc_theta(g)
            a0 = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0])
            am = a0 + (th / 2 if g["ccw"] else -th / 2)
            m = (g["c"][0] + g["R"] * math.cos(am), g["c"][1] + g["R"] * math.sin(am))
            E.append(Edge.make_three_point_arc(P(g["s"]), P(m), P(g["e"])))
    return Face(Wire(E))


def _b3d_prism(fr, segs, depth, over=0.5):
    """Prisma din contur: de la over deasupra fetei pana la adancimea depth."""
    from build123d import extrude, Vector
    f = _b3d_face(fr, segs, over)
    return extrude(f, amount=depth + over, dir=Vector(*(-fr["n"])))


def _b3d_hole(fr, x, y, d, D, z0=0.0, thick=None):
    """Volumul unei gauri (cilindru + varf de burghiu / tesitura / lamaj) pe fata."""
    from build123d import Solid, Plane, Vector
    n = fr["n"]
    pl = lambda z: Plane(origin=Vector(*to_world(fr, x, y, z)), z_dir=Vector(*(-n)))
    E = feat_hole_elems((x, y), D / 2, d, 0.0, -(thick or fr["depth"]), tool_lib())
    vol = None
    for r, ze, k in E:
        h = -ze
        if h <= 1e-6 or r <= 1e-6:
            continue
        s = Solid.make_cylinder(r, h + 0.5, pl(0.5))
        if k > 0:
            tip = r / k
            if ze >= -1e-6:                                  # tesitura (con de la fata)
                s = Solid.make_cone(r, 0.0, tip, pl(0.0))
                s = s.fuse(Solid.make_cylinder(r, 0.5, pl(0.5)))
            else:
                s = Solid.make_cylinder(r, h + 0.5, pl(0.5)).fuse(Solid.make_cone(r, 0.0, tip, pl(-h)))
        vol = s if vol is None else vol.fuse(s)
    return vol


def build_solid(proj):
    """Piesa: blocul minus planari, contur exterior, buzunare, canale, gauri -> (solid build123d, erori)."""
    from build123d import Box, Align, Pos
    b = proj["bloc"]
    X0, X1, Y0, Y1, Z0, Z1 = finished_box(proj)
    part = Pos(X0, Y0, Z0) * Box(X1 - X0, Y1 - Y0, Z1 - Z0, align=(Align.MIN, Align.MIN, Align.MIN))
    err = []
    for k, op in enumerate(proj["ops"], 1):
        if op.get("oprit") or op["tip"] in ("planare", "brida"):
            continue
        fr = face_frame(proj, op["fata"])
        try:
            if op["tip"] == "contur":
                for sg in op_contours(proj, op):
                    part = part & _b3d_prism(fr, sg, fr["depth"] + 1)
            elif op["tip"] in ("buzunar", "canal"):
                for sg in op_contours(proj, op):
                    part = part - _b3d_prism(fr, sg, min(float(op["adancime"]), fr["depth"] + 1))
            elif op["tip"] == "gauri":
                d = op_hole_dir(op)
                for x, y in op_holes(proj, op):
                    h = _b3d_hole(fr, x, y, d, float(op["D"]))
                    if h is not None:
                        part = part - h
        except Exception as ex:
            err.append(f"Operatia {k} ({OP_NAMES[op['tip']]}): {ex}")
    return part, err


def solid_mesh(part, tol=0.05):
    """Solidul -> (varfuri Nx3, triunghiuri Mx3) pentru afisare."""
    v, t = part.tessellate(tol, 0.3)
    return np.array([(p.X, p.Y, p.Z) for p in v], float), np.array(t, int)


def solid_edges(part, step=1.0):
    """Muchiile solidului ca polilinii [Nx3] (pentru conturul negru al piesei)."""
    out = []
    for e in part.edges():
        L = e.length
        n = max(2, min(200, int(L / step) + 1)) if e.geom_type.name != "LINE" else 2
        out.append(np.array([tuple(e.position_at(u)) for u in np.linspace(0, 1, n)], float))
    return out
