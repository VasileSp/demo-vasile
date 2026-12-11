"""Stanta - proiectarea stantelor progresive de DECUPARE PLANA (cel mult 6 pasi, fara indoire).

Piesa (contur exterior + gauri) vine din desenul deschis in DXF Manager (elementele selectate sau tot desenul),
dintr-un fisier DXF / PLD sau din baza de desene. Programul calculeaza:
  - jocul la taiere  z = 0,01 * c * s * sqrt(tau_f)  (bilateral; j = z/2 pe parte);
    decupare: placa taietoare = cota piesei, poansonul micsorat cu j; perforare: poansonul = cota gaurii,
    placa taietoare marita cu j;
  - forta de taiere F = L * s * tau_f, forta de extragere Fe = ke * F, forta presei recomandata 1,3 (F + Fe);
  - centrul de presiune (centrul de greutate al muchiilor taietoare) = axa presei (prindere cu bride);
  - banda: orientarea piesei, puntile, pasul, latimea, gradul de folosire a materialului;
  - impartirea operatiilor pe cel mult 6 pasi (perforari intai, decupare la sfarsit), cutit de pas + piloti.
  - constructia (constructie): placi de baza cu coloane / bucse si margini pentru bride (fara cep), placile active,
    suruburi ISO 4762 + stifturi ISO 8734, gauri de cadere, degajare h + con alfa numai in placa taietoare,
    poansoane drepte cu surub de retinere; la combinata desprinzator cu arcuri, aruncator cu guler si tije.
Iesiri: DXF pentru fiecare placa (cu tabelul gaurilor), poansoane, planul benzii, sectiunea de ansamblu A-A
+ fisa PDF cu calculele.

Pornire: din DXF Manager (butonul Stanta de deasupra desenului) sau separat:  python stanta.py [piesa.dxf]
"""
import os
import sys
import math
import datetime

import numpy as np

if "dxf_manager" not in sys.modules and getattr(sys.modules.get("__main__"), "STORE", None) is not None:
    sys.modules["dxf_manager"] = sys.modules["__main__"]       # pornit din dxf_manager.py rulat direct
import dxf_manager as dm

MAX_STEPS = 6
# materiale: (denumire, tau_f rezistenta la forfecare [N/mm2], densitate [kg/dm3]) - valori orientative
MATERIALE = [
    ("OL37 / S235 (otel moale)", 300.0, 7.85),
    ("OL52 / S355", 400.0, 7.85),
    ("DC01 - DC04 (tabla pentru ambutisare)", 260.0, 7.85),
    ("C45 recopt", 450.0, 7.85),
    ("Inox X5CrNi18-10 (304)", 480.0, 7.90),
    ("Tabla electrotehnica (M400-50)", 360.0, 7.65),
    ("Aluminiu moale (Al 99,5)", 70.0, 2.70),
    ("AlMg3 semidur", 160.0, 2.66),
    ("Alama CuZn37", 260.0, 8.44),
    ("Cupru moale", 180.0, 8.93),
]
ALT_MATERIAL = "Alt material (tau_f scris de mana)"
# punti orientative dupa grosime: (s maxim, a = intre piese, b = lateral)
PUNTI = [(0.5, 0.8, 1.0), (1.0, 1.0, 1.2), (1.5, 1.2, 1.5), (2.0, 1.5, 1.8), (3.0, 2.0, 2.5),
         (4.0, 2.5, 3.0), (6.0, 3.0, 3.5)]
PLATE_STD = [12, 15, 18, 20, 22, 25, 28, 30, 32, 35, 40, 45, 50, 55, 60]
SIGMA_PUNCH = 1800.0            # efortul admisibil la compresiune al poansonului calit [N/mm2]
PRESS_K = 1.3                   # rezerva pentru forta presei
EJECT_GAP = 0.1                 # aruncatorul stantei combinate: mai mic cu atat (pe parte) decat deschiderea matritei


# Tutorialul pentru DXF Manager (Tutoriale / F1): se adauga in lista numai cand modulul exista.
# Format ca dxf_manager.TUTORIALS: categorie, titlu, vedere, incearca, introducere, pasi, sfat.
TUTORIAL = ("Masina", "Stanta progresiva de decupare", (-20, 90, -15, 45), [("call", "open_stanta")],
 "Stanta progresiva pentru piese plane (numai decupare si perforare, cel mult 6 pasi). Piesa este desenul "
 "curent (sau elementele selectate): conturul exterior inchis si gaurile din el.",
 [("Piesa exemplu: placuta 65 x 30 cu capat rotunjit R15, gauri Ø10, Ø6 si o gaura dreptunghiulara 10 x 6.",
   [("call", "demo_stanta")]),
  ("Butonul ⚒ Stanta (deasupra desenului, dreapta) deschide fereastra: materialul OL37, grosimea 1,5 mm. "
   "Programul calculeaza jocul, fortele, banda si pasii; planul benzii apare in dreapta.",
   [("call", "open_stanta")]),
  ("Grosimea 2 mm: jocul, fortele si placile se recalculeaza (Calculeaza).",
   [("set", "stanta_dialog", "s", "2"), ("apply", "stanta_dialog")]),
  ("Unghiul piesei pe banda fix la 0 grade (auto = cel mai bun): banda devine mai ingusta, pasul mai mare.",
   [("set", "stanta_dialog", "ang", "0"), ("apply", "stanta_dialog")]),
  ("Numar de posturi 1 = stanta COMBINATA: perforarile si decuparea la aceeasi cursa (folosita la tolele mari). "
   "Presa automata cu banda (Mossini): piesa ramane in matrita, tijele de ejectie o arunca pe transportor; "
   "presa manuala: semifabricat individual pe 3 stifturi. Butonul Simulare arata cursele.",
   [("set", "stanta_dialog", "ang", "auto"), ("set", "stanta_dialog", "posturi", "1"), ("apply", "stanta_dialog")]),
  ("Inapoi la posturi auto. Tabelul de jos arata pasul fiecarei operatii; o operatie aleasa se muta cu "
   "◀ Pas - 1 / Pas + 1 ▶, Repartizare automata reface impartirea.",
   [("set", "stanta_dialog", "posturi", "auto"), ("apply", "stanta_dialog")])],
 "Export DXF + PDF scrie intr-un subfolder stanta_<piesa>: placa_taietoare.dxf, placa_ghidare.dxf, "
 "poansoane.dxf, banda.dxf si fisa_calcul.pdf. Originea placilor este axa presei (centrul de presiune).")

MANUAL_NAME = "Manual_Stanta.pdf"
# stanta cu 1 post: presa automata cu banda (piesa ramane in matrita, tijele de ejectie -> aruncator -> transportor)
# sau presa manuala (semifabricat individual pe 3 stifturi, piesa scoasa manual, aruncator elastic)
PRESE = ["Automata, cu banda (Mossini 300 / 500)", "Manuala, semifabricat individual"]


# ============================================================ numere
def fnum(v, d=2):
    """Numar afisat cu virgula, fara zerouri la coada: 12,5 / 3 / 0,35."""
    t = f"{v:.{d}f}"
    if "." in t:
        t = t.rstrip("0").rstrip(".")
    return "0" if t in ("-0", "") else t.replace(".", ",")


def pnum(t, name="valoare"):
    """Text -> numar (accepta virgula); ridica ValueError cu mesaj."""
    try:
        return float(str(t).strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"{name}: '{t}' nu este un numar.")


def material(name):
    for m in MATERIALE:
        if m[0] == name:
            return m
    return None


def punti_auto(s):
    for smax, a, b in PUNTI:
        if s <= smax + 1e-9:
            return a, b
    return round(0.6 * s, 1), round(0.7 * s, 1)


def joc(s, tau, c=1.0):
    """Jocul bilateral z = 0,01 * c * s * sqrt(tau_f) [mm]."""
    return 0.01 * c * s * math.sqrt(tau)


# ============================================================ geometrie pe lanturi (segs ca in dxf_manager)
def _ang(p, c):
    return math.atan2(p[1] - c[1], p[0] - c[0])


def seg_len(g):
    if g["k"] == "L":
        return math.dist(g["s"], g["e"])
    return g["R"] * dm._arc_theta(g)


def segs_len(segs):
    return sum(seg_len(g) for g in segs)


def is_circle(segs):
    """(centru, raza) daca lantul este un cerc intreg, altfel None."""
    if not segs or any(g["k"] != "A" for g in segs):
        return None
    c, R = segs[0]["c"], segs[0]["R"]
    if any(math.dist(g["c"], c) > 1e-6 or abs(g["R"] - R) > 1e-6 for g in segs):
        return None
    if abs(sum(dm._arc_theta(g) for g in segs) - 2 * math.pi) > 1e-6:
        return None
    return (float(c[0]), float(c[1])), float(R)


def segs_pts(segs, deg=3.0):
    """Puncte de-a lungul lantului (pentru shapely / desen); ultimul punct al fiecarui element nu se repeta."""
    pts = []
    for g in segs:
        if g["k"] == "L":
            pts.append(tuple(g["s"]))
        else:
            a = _ang(g["s"], g["c"])
            t = dm._arc_theta(g) * (1 if g["ccw"] else -1)
            n = max(2, int(abs(math.degrees(t)) / deg) + 1)
            for k in range(n):
                u = a + t * k / n
                pts.append((g["c"][0] + g["R"] * math.cos(u), g["c"][1] + g["R"] * math.sin(u)))
    return pts


def segs_poly(segs):
    from shapely.geometry import Polygon
    p = Polygon(segs_pts(segs))
    return p if p.is_valid else p.buffer(0)


def segs_bbox(segs):
    """Gabarit EXACT (x0, y0, x1, y1): capete + punctele de cadran ale arcelor."""
    xs, ys = [], []
    for g in segs:
        for q in (g["s"], g["e"]):
            xs.append(q[0])
            ys.append(q[1])
        if g["k"] == "A":
            a0 = _ang(g["s"], g["c"])
            t = dm._arc_theta(g)
            for q in range(4):
                u = q * math.pi / 2
                d = ((u - a0) if g["ccw"] else (a0 - u)) % (2 * math.pi)
                if d <= t + 1e-12:
                    xs.append(g["c"][0] + g["R"] * math.cos(u))
                    ys.append(g["c"][1] + g["R"] * math.sin(u))
    return min(xs), min(ys), max(xs), max(ys)


def segs_xform(segs, ang=0.0, dx=0.0, dy=0.0):
    """Rotire cu ang grade in jurul originii, apoi translatie."""
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    f = lambda q: (q[0] * ca - q[1] * sa + dx, q[0] * sa + q[1] * ca + dy)
    out = []
    for g in segs:
        h = {"k": g["k"], "s": f(g["s"]), "e": f(g["e"])}
        if g["k"] == "A":
            h.update(c=f(g["c"]), R=g["R"], ccw=g["ccw"])
        out.append(h)
    return out


def segs_offset(segs, d):
    """Offset al conturului inchis: d > 0 = spre exterior. Cerc -> cerc exact."""
    ci = is_circle(segs)
    if ci:
        if ci[1] + d <= 1e-6:
            raise ValueError("offset-ul anuleaza cercul")
        return dm.circle_segs(ci[0], ci[1] + d)
    if abs(d) < 1e-12:
        return [dict(g) for g in segs]
    r = dm.offset_chain(segs, True, d)
    if isinstance(r, str):
        raise ValueError(r)
    out = []
    for g in r:
        h = {"k": g["k"], "s": tuple(g["s"]), "e": tuple(g["e"])}
        if g["k"] == "A":
            h.update(c=tuple(g["c"]), R=g["R"], ccw=g["ccw"])
        out.append(h)
    return out


def segs_centroid(segs):
    """(Sx, Sy, L): momentele statice ale muchiilor (pentru centrul de presiune). Acelasi calcul ca butonul
    Forta stantare din DXF Manager (`dm.cut_center`), si in varianta fara stanta."""
    prims = []
    for g in segs:
        if g["k"] == "L":
            prims.append(("L", g["s"], g["e"]))
        else:
            a1, a2 = math.degrees(_ang(g["s"], g["c"])), math.degrees(_ang(g["e"], g["c"]))
            if not g["ccw"]:
                a1, a2 = a2, a1
            full = math.dist(g["s"], g["e"]) < 1e-9 and dm._arc_theta(g) > math.pi
            prims.append(("A", g["c"], g["R"], a1 % 360, a2 % 360, full))
    r = dm.cut_center(prims)
    if r is None:
        return 0.0, 0.0, 0.0
    return r[0] * r[2], r[1] * r[2], r[2]


def rect_segs(x0, y0, x1, y1):
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [{"k": "L", "s": P[i], "e": P[(i + 1) % 4]} for i in range(4)]


def contour_desc(segs):
    ci = is_circle(segs)
    if ci:
        return "Ø" + fnum(2 * ci[1], 3)
    x0, y0, x1, y1 = segs_bbox(segs)
    return f"contur {fnum(x1 - x0)} x {fnum(y1 - y0)}"


# ============================================================ piesa
def piece_from_entities(ents):
    """Entitatile desenului -> dict(outer=segs, holes=[segs], area, warn=[...]) sau ValueError."""
    ents = [e for e in ents if dm.is_profile_entity(e)]
    cont = dm.exact_contours(ents)
    if not cont:
        raise ValueError("Nu exista niciun contur inchis in desen (piesa trebuie sa aiba conturul exterior "
                         "inchis).")
    items = []
    for _ch, segs, _ring in cont:
        P = segs_poly(segs)
        if P.is_empty or P.area < 1e-9:
            continue
        items.append((abs(dm.chain_area(segs)), segs, P))
    items.sort(key=lambda t: -t[0])
    A0, outer, Po = items[0]
    holes, warn, ign = [], [], 0
    for A, segs, P in items[1:]:
        if not Po.contains(P.representative_point()):
            ign += 1
            continue
        if any(h[1].contains(P.representative_point()) for h in holes):
            ign += 1                                           # insula intr-o gaura
            continue
        holes.append((segs, P, A))
    if ign:
        warn.append(f"{ign} contur(e) in afara piesei sau in interiorul unei gauri au fost ignorate.")
    area = A0 - sum(A for _s, _P, A in holes)
    return dict(outer=outer, holes=[s for s, _P, _A in holes], area=area, area_outer=A0, warn=warn)


def piece_from_doc(doc, sel=None):
    ents = list(sel) if sel else list(doc.modelspace())
    return piece_from_entities(ents)


def piece_from_file(path):
    return piece_from_doc(dm.read_dxf(path))


def demo_items():
    """Piesa exemplu (placuta cu capat rotunjit, 2 gauri rotunde si o gaura dreptunghiulara)."""
    return [("LWPOLYLINE", [(0, 0, 0), (50, 0, 1.0), (50, 30, 0), (0, 30, 0)]),
            ("CIRCLE", (50, 15), 5.0),
            ("CIRCLE", (12, 15), 3.0),
            ("LWPOLYLINE", [(23, 12, 0), (33, 12, 0), (33, 18, 0), (23, 18, 0)])]


def demo_add(msp):
    """Deseneaza piesa exemplu in spatiul model."""
    for it in demo_items():
        if it[0] == "CIRCLE":
            msp.add_circle(it[1], it[2])
        else:
            msp.add_lwpolyline(it[1], format="xyb", close=True)


def demo_doc():
    doc = dm.new_doc()
    demo_add(doc.modelspace())
    return doc


# ============================================================ banda
def _ring_edges(P):
    c = np.asarray(P.exterior.coords)
    return c[:-1, 0], c[:-1, 1], c[1:, 0], c[1:, 1]


def strip_pitch(P, a, nlines=700):
    """Pasul minim (deplasare pe X) pentru ca piesele vecine sa fie la cel putin a una de alta.
    Liniile orizontale prin piesa ingrosata cu a/2 dau intervalele interzise; se verifica exact cu shapely
    (si pentru 2 si 3 pasi: piese care se intrepatrund)."""
    from shapely import affinity
    from shapely.geometry import Polygon
    Q = Polygon(P.exterior).buffer(a / 2, quad_segs=24)
    x1, y1, x2, y2 = _ring_edges(Q)
    y0, yN = Q.bounds[1], Q.bounds[3]
    forb = []
    for y in np.linspace(y0, yN, nlines + 2)[1:-1]:
        m = ((y1 <= y) & (y2 > y)) | ((y2 <= y) & (y1 > y))
        if not m.any():
            continue
        xs = np.sort(x1[m] + (y - y1[m]) * (x2[m] - x1[m]) / (y2[m] - y1[m]))
        iv = xs.reshape(-1, 2)
        lo = iv[:, 0][:, None] - iv[:, 1][None, :]
        hi = iv[:, 1][:, None] - iv[:, 0][None, :]
        k = hi > 0
        forb += list(zip(np.maximum(lo[k], 0.0), hi[k]))
    forb.sort()
    gaps, t = [], 0.0
    for lo, hi in forb:
        if lo > t + 1e-9:
            gaps.append(t)
        t = max(t, hi)
    gaps.append(t)
    Pf = Polygon(P.exterior)
    ok = lambda t_: all(Pf.distance(affinity.translate(Pf, k * t_, 0)) >= a - 2e-3 for k in (1, 2, 3))
    for t in gaps:
        if t <= 1e-6:
            continue
        for _ in range(200):
            if ok(t):
                break
            t += 0.005
        tr = math.ceil(t * 10 - 1e-6) / 10                    # pas rotunjit in sus la 0,1 mm
        return tr if ok(tr) else round(t + 0.005, 2)
    return Pf.bounds[2] - Pf.bounds[0] + a


def layout(piece, ang, a, b, kw):
    """Asezarea pe banda pentru unghiul ang: dict(ang, p, H, W, B, eta, segs piesa rotita)."""
    outer = segs_xform(piece["outer"], ang)
    x0, y0, x1, y1 = segs_bbox(outer)
    P = segs_poly(outer)
    p = strip_pitch(P, a)
    H, W = y1 - y0, x1 - x0
    B = H + 2 * b + kw
    return dict(ang=ang, p=p, H=H, W=W, B=B, eta=piece["area"] / (p * B))


def best_angle(piece, a, b, kw, step=5):
    """Unghiul cu cel mai mic consum (p * B); la egalitate 0 si 90 de grade au prioritate."""
    best = None
    for ang in range(0, 180, step):
        L = layout(piece, ang, a, b, kw)
        key = round(L["p"] * L["B"], 3) + (0 if ang in (0, 90) else 1e-3)
        if best is None or key < best[0]:
            best = (key, L)
    return best[1]


# ============================================================ proiectul
def params_default():
    return dict(mat=MATERIALE[0][0], tau=MATERIALE[0][1], rho=MATERIALE[0][2], s=1.5, c=1.0, ke=0.07,
                a=None, b=None, ang=None, knife=True, kw=None, pilots=True, dmin=None, posturi=None,
                presa="automata", Fnom=None, coloane="diag", h=None, alfa=None)


def _opening_poly(op, k):
    from shapely import affinity
    return affinity.translate(op["die_poly"], (k - 1) * op["_p"], 0)


def _min_dist(ops, p):
    """Perechile de deschideri din placa taietoare mai apropiate decat dmin: [(op1, op2, distanta)]."""
    out = []
    for i in range(len(ops)):
        for j in range(i + 1, len(ops)):
            d = _opening_poly(ops[i], ops[i]["step"]).distance(_opening_poly(ops[j], ops[j]["step"]))
            out.append((ops[i], ops[j], d))
    return out


def auto_steps(ops, p, dmin):
    """Repartizarea automata: perforarile (cele mari intai) in primul pas in care deschiderea din placa este
    la >= dmin de celelalte; cutitul de pas in pasul 1; decuparea in pasul urmator ultimei perforari (cu pas gol
    daca e prea aproape). -> dict id -> pas."""
    placed = []
    steps = {}
    for op in ops:
        op["_p"] = p
        if op["kind"] == "cutit":
            op["step"] = 1
            placed.append(op)
            steps[op["id"]] = 1
    perf = sorted([o for o in ops if o["kind"] == "perf"], key=lambda o: -o["die_poly"].area)
    for op in perf:
        for k in range(1, MAX_STEPS):
            op["step"] = k
            if all(_opening_poly(op, k).distance(_opening_poly(q, q["step"])) >= dmin - 1e-6 for q in placed):
                break
        placed.append(op)
        steps[op["id"]] = op["step"]
    dec = [o for o in ops if o["kind"] == "dec"][0]
    k = max([o["step"] for o in perf], default=0) + 1
    while k < MAX_STEPS:
        dec["step"] = k
        if all(_opening_poly(dec, k).distance(_opening_poly(q, q["step"])) >= dmin - 1e-6 for q in placed):
            break
        k += 1
    dec["step"] = k
    steps[dec["id"]] = k
    return steps


def proiect(piece, prm, steps=None):
    """Calculul complet. prm: params_default(); steps: dict id -> pas (mutari manuale) sau None = automat.
    prm["posturi"]: None = cate trebuie (progresiva), 1 = stanta COMBINATA (perforare + decupare la aceeasi cursa,
    un singur post: poanson-matrita jos, matrita + aruncator sus, fara cutit de pas si piloti), 2..6 = decuparea
    pe ultimul post (pasi goi daca e nevoie).
    -> dict cu toate rezultatele (vezi cheile de mai jos)."""
    from shapely import affinity
    s, tau, c = prm["s"], prm["tau"], prm["c"]
    N = prm.get("posturi")
    if N is not None and not 1 <= N <= MAX_STEPS:
        raise ValueError(f"Numarul de posturi trebuie sa fie intre 1 si {MAX_STEPS} (sau auto).")
    comb = N == 1
    blank = comb and prm.get("presa") == "manuala"     # presa manuala: semifabricat individual, piesa scoasa manual
    prm = dict(prm, knife=prm["knife"] and not comb, pilots=prm["pilots"] and not comb)
    if s <= 0 or tau <= 0 or c <= 0:
        raise ValueError("Grosimea, tau_f si coeficientul c trebuie sa fie pozitive.")
    warn = list(piece.get("warn", []))
    z = joc(s, tau, c)
    j = z / 2
    a_, b_ = punti_auto(s)
    a = prm["a"] if prm["a"] is not None else a_
    b = prm["b"] if prm["b"] is not None else b_
    kw = (prm["kw"] if prm["kw"] is not None else round(max(1.5, s), 1)) if prm["knife"] else 0.0
    dmin = prm["dmin"] if prm["dmin"] is not None else (max(1.5 * s, 2.0) if comb else max(2.0 * s, 3.0))
    if blank:       # semifabricat = gabaritul piesei + b de jur imprejur, unghiul cu cel mai mic semifabricat
        def _bb(an):
            q = segs_bbox(segs_xform(piece["outer"], an))
            return math.ceil(q[2] - q[0] + 2 * b - 1e-9), math.ceil(q[3] - q[1] + 2 * b - 1e-9)
        ang = prm["ang"] if prm["ang"] is not None else min(range(0, 180), key=lambda an: (
            _bb(an)[0] * _bb(an)[1], an not in (0, 90), an))
        p, B = _bb(ang)
        H = segs_bbox(segs_xform(piece["outer"], ang))[3] - segs_bbox(segs_xform(piece["outer"], ang))[1]
    else:
        L = layout(piece, prm["ang"], a, b, kw) if prm["ang"] is not None else best_angle(piece, a, b, kw)
        ang, p, B, H = L["ang"], L["p"], L["B"], L["H"]
    # piesa rotita, cu centrul gabaritului pe X = 0 si marginea de jos la y = b (banda intre y = 0 si y = B)
    rot = segs_xform(piece["outer"], ang)
    x0, y0, x1, y1 = segs_bbox(rot)
    dx, dy = -(x0 + x1) / 2, ((B - H) / 2 if blank else b) - y0
    outer = segs_xform(rot, 0, dx, dy)
    holes = [segs_xform(h, ang, dx, dy) for h in piece["holes"]]
    W = x1 - x0
    # ---- operatiile: contur taiat, deschiderea din placa taietoare, poansonul
    ops = []
    for i, h in enumerate(holes):
        try:
            die = segs_offset(h, j)
        except ValueError as ex:
            raise ValueError(f"Gaura {i + 1}: offset-ul cu jocul nu se poate face ({ex}).")
        ops.append(dict(id=f"P{i + 1}", kind="perf", name=f"Perforare {i + 1}", cut=h, die=die, punch=h))
    try:
        dpunch = segs_offset(outer, -j)
    except ValueError as ex:
        raise ValueError(f"Poansonul de decupare: offset-ul cu jocul nu se poate face ({ex}).")
    ops.append(dict(id="D", kind="dec", name="Decupare", cut=outer, die=outer, punch=dpunch))
    if prm["knife"]:
        kr = rect_segs(-p / 2, B - kw, p / 2, B + 2.0)        # poansonul iese 2 mm peste marginea benzii
        kcut = [{"k": "L", "s": (-p / 2, B), "e": (-p / 2, B - kw)}, {"k": "L", "s": (-p / 2, B - kw), "e": (p / 2, B - kw)}]
        ops.insert(0, dict(id="C", kind="cutit", name="Cutit de pas", cut=kcut, die=segs_offset(kr, j), punch=kr,
                           cutlen=p + kw))
    for op in ops:
        op["die_poly"] = segs_poly(op["die"])
        op["_p"] = p
        op["L"] = op.get("cutlen") or segs_len(op["cut"])
        op["F"] = op["L"] * s * tau                               # [N]
        op["desc"] = contour_desc(op["cut"]) if op["kind"] != "cutit" else f"{fnum(p)} x {fnum(kw)}"
    # ---- pasii
    auto = auto_steps(ops, p, dmin)
    if steps:
        ids = {o["id"] for o in ops}
        if set(steps) != ids:
            steps = None
    st = dict(auto)
    if steps:
        st.update(steps)
    elif N and N > 1 and st["D"] < N:
        st["D"] = N                                                # decuparea pe ultimul post cerut
    if comb:
        st = {k: 1 for k in st}
    for op in ops:
        op["step"] = st[op["id"]]
    errs = []
    dec = [o for o in ops if o["kind"] == "dec"][0]
    nst = max(o["step"] for o in ops)
    if N and nst > N:
        errs.append(f"Au fost cerute {N} posturi, dar operatiile au nevoie de {nst} (peretele minim de "
                    f"{fnum(dmin)} mm intre deschideri). Alegeti mai multe posturi, micsorati peretele minim sau "
                    "mutati operatiile manual.")
    elif nst > MAX_STEPS:
        errs.append(f"Sunt necesari {nst} pasi (maxim {MAX_STEPS}). Micsorati peretele minim al placii "
                    "sau mutati operatiile manual.")
    for o in ops:
        if o["kind"] == "perf" and o["step"] >= dec["step"] and not comb:
            errs.append(f"{o['name']} este in pasul {o['step']}, dar decuparea e in pasul {dec['step']}: "
                        "perforarile trebuie facute inaintea decuparii.")
        if o["kind"] == "cutit" and o["step"] != 1:
            errs.append("Cutitul de pas trebuie sa fie in pasul 1.")
    if comb:            # pereti in poansonul-matrita: intre gaurile lui si pana la conturul lui exterior
        perf_ = [o for o in ops if o["kind"] == "perf"]
        ext_ = segs_poly(dpunch).exterior
        for o1, o2, d in _min_dist(perf_, p):
            if d < dmin - 1e-6:
                warn.append(f"Poanson-matrita: intre {o1['name']} si {o2['name']} raman {fnum(d)} mm "
                            f"(minim {fnum(dmin)} mm) - perete prea subtire.")
        for o in perf_:
            d = ext_.distance(o["die_poly"])
            if d < dmin - 1e-6:
                warn.append(f"Poanson-matrita: {o['name']} este la {fnum(d)} mm de conturul exterior "
                            f"(minim {fnum(dmin)} mm) - perete prea subtire.")
    else:
        for o1, o2, d in [t for t in _min_dist(ops, p) if t[2] < dmin - 1e-6]:
            warn.append(f"Placa taietoare: {o1['name']} (pas {o1['step']}) si {o2['name']} (pas {o2['step']}) "
                        f"sunt la {fnum(d)} mm (minim {fnum(dmin)} mm) - perete prea subtire.")
    used = sorted({o["step"] for o in ops})
    empty = [k for k in range(1, nst + 1) if k not in used]
    # ---- piloti: gaurile rotunde perforate inainte, diametrul >= max(3, 1,5 s), cele mai departate doua
    pilots = []
    if prm["pilots"]:
        cand = []
        for o in ops:
            ci = is_circle(o["cut"]) if o["kind"] == "perf" else None
            if ci and o["step"] < dec["step"] and 2 * ci[1] >= max(3.0, 1.5 * s):
                cand.append((ci, o))
        if len(cand) >= 2:
            best = max(((u, v) for i, u in enumerate(cand) for v in cand[i + 1:]),
                       key=lambda t: math.dist(t[0][0][0], t[1][0][0]))
            cand = list(best)
        for ci, o in cand[:2]:
            dp = 2 * ci[1] - max(0.04, 0.03 * s)
            pilots.append(dict(c=ci[0], d=dp, hole=2 * ci[1], op=o["id"]))
        if not pilots:
            warn.append("Nu exista gauri rotunde potrivite pentru piloti (Ø >= " + fnum(max(3.0, 1.5 * s)) +
                        " mm, perforate inaintea decuparii)" + (": pozitionarea se face doar cu cutitul de pas."
                                                                 if prm["knife"] else "."))
    if not prm["knife"] and not pilots and not comb:
        warn.append("Fara cutit de pas si fara piloti: banda trebuie oprita cu un opritor fix.")
    # ---- forte si centrul de presiune (in coordonatele benzii)
    F = sum(o["F"] for o in ops)
    Fe = prm["ke"] * F
    Fa = prm["ke"] * dec["F"] if comb else 0.0                      # aruncarea piesei din matrita (combinata)
    Fa_in = Fa if blank else 0.0        # aruncator elastic (presa manuala) -> se aduna; rigid (tije) -> la revenire
    Sx = Sy = Lt = 0.0
    for o in ops:
        ex, ey, el = segs_centroid(segs_xform(o["cut"], 0, (o["step"] - 1) * p, 0))
        Sx, Sy, Lt = Sx + ex, Sy + ey, Lt + el
    cp = (Sx / Lt, Sy / Lt)
    # ---- placa taietoare: grosimea H = cbrt(0,1 F), marginea >= 1,5 H, centrata pe axa presei (cp)
    Hd = next((h for h in PLATE_STD if h >= max(12.0, (0.1 * F) ** (1 / 3))), PLATE_STD[-1])
    m = max(1.5 * Hd, 20.0)
    polys = [affinity.translate(o["die_poly"], (o["step"] - 1) * p, 0) for o in ops]
    bx0 = min(P.bounds[0] for P in polys)
    bx1 = max(P.bounds[2] for P in polys)
    by0, by1 = min(0.0, min(P.bounds[1] for P in polys)), max(B, max(P.bounds[3] for P in polys))
    hx = max(cp[0] - bx0, bx1 - cp[0]) + m
    hy = max(cp[1] - by0, by1 - cp[1]) + m
    PLx, PLy = 5 * math.ceil(2 * hx / 5 - 1e-9), 5 * math.ceil(2 * hy / 5 - 1e-9)
    Hg = next((h for h in PLATE_STD if h >= 0.8 * Hd), PLATE_STD[-1])
    # ---- verificarea poansoanelor la compresiune
    for o in ops:
        A = segs_poly(o["punch"]).area
        o["sigma"] = o["F"] / A if A > 0 else float("inf")
        if o["sigma"] > SIGMA_PUNCH:
            warn.append(f"{o['name']}: efort in poanson {fnum(o['sigma'], 0)} N/mm2 > {fnum(SIGMA_PUNCH, 0)} "
                        "N/mm2 - poanson prea subtire pentru grosimea data.")
    for i, h in enumerate(holes):                                  # perete subtire in piesa
        d = segs_poly(h).exterior.distance(segs_poly(outer).exterior)
        if d < s:
            warn.append(f"Gaura {i + 1} este la {fnum(d)} mm de marginea piesei (< s = {fnum(s)} mm): "
                        "piesa se poate deforma la decupare.")
    mass = p * B * s * prm.get("rho", 7.85) * 1e-6                # kg de banda / semifabricat pe piesa
    Fpresa = PRESS_K * (F + Fe + Fa_in)
    if prm.get("Fnom") and Fpresa > prm["Fnom"] * 1000:
        warn.append(f"Forta recomandata {fnum(Fpresa / 1000, 1)} kN depaseste forta nominala a presei "
                    f"({fnum(prm['Fnom'], 1)} kN).")
    pins = [(-p / 4, -3.0), (p / 4, -3.0), (-p / 2 - 3.0, B / 2)] if blank else []   # stifturi Ø6 de asezare
    res = dict(prm=dict(prm), piece=piece, z=z, j=j, a=a, b=b, kw=kw, dmin=dmin, ang=ang, p=p, B=B, H=H, W=W,
                eta=piece["area"] / (p * B), ops=ops, auto=auto, nst=nst, empty=empty, errs=errs, warn=warn,
                pilots=pilots, F=F, Fe=Fe, Fpresa=Fpresa, Fa=Fa, Fa_in=Fa_in, comb=comb, blank=blank, pins=pins, posturi=N, cp=cp, Hd=Hd, m=m, PLx=PLx, PLy=PLy,
                Hg=Hg, mass=mass, outer=outer, holes=holes, dec_step=dec["step"])
    try:
        res["con"] = constructie(res)
        warn.extend(res["con"]["warn"])
    except Exception as ex:                                       # constructia nu blocheaza calculul de baza
        res["con"] = None
        warn.append(f"Constructia stantei (placi, prinderi) nu s-a putut calcula: {ex}")
    return res


# ============================================================ desen (matplotlib)
KIND_COLOR = {"perf": "#1f77b4", "dec": "#2ca02c", "cutit": "#d62728"}


def strip_outline(res):
    """Conturul benzii in planul benzii: lista de puncte (cu treapta cutitului de pas)."""
    p, B, kw, W, b = res["p"], res["B"], res["kw"], res["W"], res["b"]
    if res.get("blank"):
        return [(-p / 2, 0), (p / 2, 0), (p / 2, B), (-p / 2, B)]
    xa = -p - W / 2 - b
    xb = res["nst"] * p + W / 2 + p / 2                      # + o pozitie dupa ultimul pas (scheletul)
    if kw > 0:
        return [(xa, 0), (xb, 0), (xb, B - kw), (-p / 2, B - kw), (-p / 2, B), (xa, B)]
    return [(xa, 0), (xb, 0), (xb, B), (xa, B)]


def draw_plan(ax, res, title=True):
    """Planul benzii: la fiecare pas, contururile taiate pana acolo (umplute), axele pasilor, pilotii, centrul
    de presiune."""
    from matplotlib.patches import Polygon as MPoly
    ax.clear()
    ax.set_aspect("equal")
    ax.axis("off")
    p, B = res["p"], res["B"]
    o = strip_outline(res)
    ax.add_patch(MPoly(o, closed=True, fc="#f4ecd8", ec="#555", lw=1.2, zorder=1))
    for k in range(1, res["nst"] + 1):
        x = (k - 1) * p
        ax.plot([x, x], [-4, B + 4], color="#999", lw=0.6, ls=(0, (6, 3, 1, 3)), zorder=2)
        ax.text(x, -6, f"Pas {k}", ha="center", va="top", fontsize=8, color="#333")
        for op in res["ops"]:
            if op["step"] <= k:
                pts = segs_pts(segs_xform(op["cut"] if op["kind"] != "cutit" else op["punch"], 0, x, 0))
                if op["kind"] == "cutit":
                    if op["step"] != k:
                        continue
                    pts = [(q[0], min(q[1], B)) for q in pts]
                new = op["step"] == k
                ax.add_patch(MPoly(pts, closed=True, fc="white" if not new else KIND_COLOR[op["kind"]],
                                   alpha=1.0 if not new else 0.55, ec=KIND_COLOR[op["kind"]], lw=1.0, zorder=3))
    xs_ = res["nst"] * p                                         # scheletul de deseu dupa ultimul pas
    for op in res["ops"]:
        if op["kind"] != "cutit" and not res.get("blank"):
            ax.add_patch(MPoly(segs_pts(segs_xform(op["cut"], 0, xs_, 0)), closed=True, fc="white",
                               ec="#888", lw=0.8, zorder=3))
    if not res.get("blank"):
        ax.text(xs_, -6, "deseu", ha="center", va="top", fontsize=8, color="#666")
    for q in res.get("pins", []):
        ax.add_patch(__import__("matplotlib.patches", fromlist=["Circle"]).Circle(q, 3.0, fc="#555", zorder=5))
    if res["kw"] and not res.get("blank"):                       # treapta de oprire din rigla de spate
        from matplotlib.patches import Rectangle as _R
        ax.add_patch(_R((p / 2, B - res["kw"]), 2.5 * p, res["kw"] + 3, fc="#555", ec="k", lw=0.8, zorder=4))
        ax.annotate("opritor (treapta in rigla)", (p / 2, B + 1), (p / 2 + 4, B + 5), fontsize=7, color="#333",
                    arrowprops=dict(arrowstyle="->", lw=0.7), zorder=6)
    xd = (res["dec_step"] - 1) * p
    for pl in res["pilots"]:
        ax.plot([pl["c"][0] + xd], [pl["c"][1]], "o", ms=5, mfc="#ff7f0e", mec="k", zorder=5)
    ax.plot([res["cp"][0]], [res["cp"][1]], "+", ms=14, mew=2, color="#c00", zorder=6)
    ax.text(res["cp"][0], res["cp"][1] + 2, " CP", color="#c00", fontsize=8, zorder=6)
    if title and res.get("blank"):
        ax.set_title(f"Semifabricat {fnum(p)} x {fnum(B)} mm (presa manuala, 3 stifturi), unghi "
                     f"{fnum(res['ang'])}°, folosire {fnum(100 * res['eta'], 1)}%", fontsize=9)
    elif title:
        ax.set_title(f"Banda B = {fnum(B)} mm, pas p = {fnum(p)} mm, unghi {fnum(res['ang'])}°, "
                     f"folosire {fnum(100 * res['eta'], 1)}%", fontsize=9)
    xs, ys = zip(*o)
    ax.set_xlim(min(xs) - 5, max(xs) + 5)
    ax.set_ylim(-12, B + 8)


# ============================================================ export DXF
def _add_segs(msp, segs, layer):
    ci = is_circle(segs)
    if ci:
        msp.add_circle(ci[0], ci[1], dxfattribs={"layer": layer})
        return
    for g in segs:
        if g["k"] == "L":
            if math.dist(g["s"], g["e"]) > 1e-9:
                msp.add_line(g["s"], g["e"], dxfattribs={"layer": layer})
        else:
            a1, a2 = math.degrees(_ang(g["s"], g["c"])), math.degrees(_ang(g["e"], g["c"]))
            if not g["ccw"]:
                a1, a2 = a2, a1
            msp.add_arc(g["c"], g["R"], a1 % 360, a2 % 360, dxfattribs={"layer": layer})


def _new_doc():
    doc = dm.new_doc()
    for name, col in (("CONTUR", 7), ("PLACA", 7), ("DESCHIDERI", 4), ("POANSON", 3), ("PILOTI", 30),
                      ("AXE", 1), ("TEXT", 2), ("CANAL", 8), ("BANDA", 8)):
        if name not in doc.layers:
            doc.layers.add(name, color=col)
    return doc


def _text(msp, txt, x, y, h=2.5, layer="TEXT", align=None):
    t = msp.add_text(txt, height=h, dxfattribs={"layer": layer})
    from ezdxf.enums import TextEntityAlignment
    t.set_placement((x, y), align=align or TextEntityAlignment.LEFT)
    return t


def _dim(msp, p1, p2, base, angle=0):
    d = msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=angle, dimstyle="EZDXF",
                           override=dm.dim_override(h=2.5, dec=2, strip_zeros=True))
    d.render()


def _plate_doc(res, which):
    """Placa taietoare ('die') sau placa de ghidare ('guide'); originea = axa presei (centrul de presiune)."""
    doc = _new_doc()
    msp = doc.modelspace()
    cx, cy = res["cp"]
    X, Y = res["PLx"] / 2, res["PLy"] / 2
    msp.add_lwpolyline([(-X, -Y), (X, -Y), (X, Y), (-X, Y)], close=True, dxfattribs={"layer": "PLACA"})
    p = res["p"]
    for o in res["ops"]:
        if res.get("comb") and o["kind"] != "dec":
            continue                          # combinata: in matrita doar deschiderea piesei (aruncatorul e in ea)
        segs = o["die"] if which == "die" else o["punch"]
        _add_segs(msp, segs_xform(segs, 0, (o["step"] - 1) * p - cx, -cy), "DESCHIDERI")
    if which == "guide":
        for pl in res["pilots"]:
            q = (pl["c"][0] + (res["dec_step"] - 1) * p - cx, pl["c"][1] - cy)
            msp.add_circle(q, pl["d"] / 2, dxfattribs={"layer": "PILOTI"})
        g = 0.25                                                  # jocul benzii intre riglele de ghidare
        xa, xb = -X, X
        msp.add_line((xa, -cy - g), (xb, -cy - g), dxfattribs={"layer": "CANAL", "linetype": "DASHED"})
        if res["kw"] > 0:
            xs = p / 2 - cx
            msp.add_line((xa, res["B"] - cy + g), (xs, res["B"] - cy + g), dxfattribs={"layer": "CANAL", "linetype": "DASHED"})
            msp.add_line((xs, res["B"] - cy + g), (xs, res["B"] - res["kw"] - cy + g), dxfattribs={"layer": "CANAL", "linetype": "DASHED"})
            msp.add_line((xs, res["B"] - res["kw"] - cy + g), (xb, res["B"] - res["kw"] - cy + g), dxfattribs={"layer": "CANAL", "linetype": "DASHED"})
        else:
            msp.add_line((xa, res["B"] - cy + g), (xb, res["B"] - cy + g), dxfattribs={"layer": "CANAL", "linetype": "DASHED"})
    msp.add_line((-6, 0), (6, 0), dxfattribs={"layer": "AXE"})
    msp.add_line((0, -6), (0, 6), dxfattribs={"layer": "AXE"})
    _text(msp, "axa presei (CP)", 2, 2, 2.0)
    _dim(msp, (-X, -Y), (X, -Y), (0, -Y - 10))
    _dim(msp, (X, -Y), (X, Y), (X + 10, 0), angle=90)
    if which == "die" and res.get("comb"):
        t = (f"MATRITA (sus) {fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hd'])}   deschiderea = cota piesei   "
             f"margine min. {fnum(res['m'])}   in ea aruncatorul si poansoanele de perforare")
    elif which == "die":
        t = (f"PLACA TAIETOARE {fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hd'])}   "
             f"joc z = {fnum(res['z'], 3)} (j = {fnum(res['j'], 3)} pe parte)   margine min. {fnum(res['m'])}")
    else:
        t = (f"PLACA DE GHIDARE {fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hg'])}   "
             "deschideri = cota poansoanelor (ajustaj H7/h6)   canal banda punctat")
    _text(msp, t, -X, Y + 6, 3.0)
    return doc


def _part_doc(res, kind):
    """Stanta combinata: 'pm' = poansonul-matrita (jos: exterior = piesa - j, gauri = gaura + j) sau
    'ej' = aruncatorul (sus: exterior = piesa - EJECT_GAP, gauri = cota poansoanelor). Originea = axa presei."""
    doc = _new_doc()
    msp = doc.modelspace()
    cx, cy = res["cp"]
    dec = [o for o in res["ops"] if o["kind"] == "dec"][0]
    perf = [o for o in res["ops"] if o["kind"] == "perf"]
    if kind == "pm":
        ext, holes = dec["punch"], [o["die"] for o in perf]
        t = (f"POANSON-MATRITA (jos): exterior = piesa - j ({fnum(res['j'], 3)} pe parte), gauri = gaura + j "
             f"(deseurile cad prin ele, cu degajare sub muchie)   perete minim {fnum(res['dmin'])}")
    else:
        ext, holes = segs_offset(dec["cut"], -EJECT_GAP), [o["punch"] for o in perf]
        t = (f"ARUNCATOR (sus, in matrita): exterior = piesa - {fnum(EJECT_GAP, 2)} pe parte, gauri = cota "
             "poansoanelor de perforare (ghidare); " +
             ("ELASTIC (arcuri / cauciuc) - presa manuala" if res.get("blank") else
              "RIGID, actionat de tijele de ejectie ale presei la revenire"))
    for segs in [ext] + holes:
        _add_segs(msp, segs_xform(segs, 0, -cx, -cy), "CONTUR")
    msp.add_line((-6, 0), (6, 0), dxfattribs={"layer": "AXE"})
    msp.add_line((0, -6), (0, 6), dxfattribs={"layer": "AXE"})
    x0, y0, x1, y1 = segs_bbox(segs_xform(ext, 0, -cx, -cy))
    _dim(msp, (x0, y0), (x1, y0), ((x0 + x1) / 2, y0 - 10))
    _dim(msp, (x1, y0), (x1, y1), (x1 + 10, (y0 + y1) / 2), angle=90)
    _text(msp, t, x0, y1 + 8, 2.5)
    return doc


def _strip_doc(res):
    doc = _new_doc()
    msp = doc.modelspace()
    p, B = res["p"], res["B"]
    msp.add_lwpolyline(strip_outline(res), close=True, dxfattribs={"layer": "BANDA"})
    for k in range(1, res["nst"] + 1):
        x = (k - 1) * p
        msp.add_line((x, -4), (x, B + 4), dxfattribs={"layer": "AXE"})
        _text(msp, f"Pas {k}", x - 4, -9, 2.5)
        for op in res["ops"]:
            if op["kind"] == "cutit":
                if op["step"] == k:
                    _add_segs(msp, segs_xform(op["cut"], 0, x, 0), "CONTUR")
                continue
            if op["step"] <= k:
                _add_segs(msp, segs_xform(op["cut"], 0, x, 0), "CONTUR")
    for op in res["ops"]:                                        # scheletul de deseu dupa ultimul pas
        if op["kind"] != "cutit" and not res.get("blank"):
            _add_segs(msp, segs_xform(op["cut"], 0, res["nst"] * p, 0), "CONTUR")
    for q in res.get("pins", []):
        msp.add_circle(q, 3.0, dxfattribs={"layer": "PILOTI"})
    xd = (res["dec_step"] - 1) * p
    for pl in res["pilots"]:
        msp.add_circle((pl["c"][0] + xd, pl["c"][1]), pl["d"] / 2, dxfattribs={"layer": "PILOTI"})
    cx, cy = res["cp"]
    msp.add_line((cx - 5, cy), (cx + 5, cy), dxfattribs={"layer": "AXE"})
    msp.add_line((cx, cy - 5), (cx, cy + 5), dxfattribs={"layer": "AXE"})
    _text(msp, "CP", cx + 1, cy + 1, 2.0)
    if res.get("blank"):
        _dim(msp, (-p / 2, B), (p / 2, B), (0, B + 8))
    else:
        _dim(msp, (0, B), (p, B), (p / 2, B + 8))
    o = strip_outline(res)
    _dim(msp, (o[0][0], 0), (o[0][0], B), (o[0][0] - 8, B / 2), angle=90)
    _text(msp, (f"SEMIFABRICAT {fnum(p)} x {fnum(B)} (presa manuala; 3 stifturi Ø6 de asezare)  " if res.get("blank")
                else f"BANDA B = {fnum(B)}  pas p = {fnum(p)}  ") + f"  punti a = {fnum(res['a'])}, b = {fnum(res['b'])}  "
               f"s = {fnum(res['prm']['s'])}  folosire {fnum(100 * res['eta'], 1)}%", o[0][0], B + 16, 3.0)
    return doc


def _punch_doc(res):
    """Poansoanele asezate unul langa altul, fiecare cu eticheta (pas, cota, pozitia fata de axa presei)."""
    doc = _new_doc()
    msp = doc.modelspace()
    cx, cy = res["cp"]
    p, x = res["p"], 0.0
    for o in res["ops"]:
        if res.get("comb") and o["kind"] == "dec":
            continue                                   # combinata: poansonul de decupare = poanson_matrita.dxf
        x0, y0, x1, y1 = segs_bbox(o["punch"])
        dx, dy = x - x0, -y0
        _add_segs(msp, segs_xform(o["punch"], 0, dx, dy), "POANSON")
        if o["kind"] == "dec":
            for pl in res["pilots"]:
                msp.add_circle((pl["c"][0] + dx, pl["c"][1] + dy), pl["d"] / 2, dxfattribs={"layer": "PILOTI"})
        mx, my = (x0 + x1) / 2 + (o["step"] - 1) * p - cx, (y0 + y1) / 2 - cy
        con = res.get("con")
        pu = next((q for q in con["punches"] if q["op"] is o), None) if con else None
        lines = [f"{o['id']} {o['name']} - pas {o['step']}",
                 "poanson " + (contour_desc(o["punch"]) if o["kind"] != "dec" else
                               f"= piesa - j ({fnum(res['j'], 3)} pe parte)"),
                 f"centru X {fnum(mx)} Y {fnum(my)} fata de axa presei"]
        if con:
            lines.append(f"DREPT pe toata lungimea L = {fnum(con['Lp'])}, {MATERIAL_PL['poanson']}")
            if pu and pu["M"]:
                lx, ly = pu["at"][0] - (o["step"] - 1) * p + cx + dx, pu["at"][1] + cy + dy
                msp.add_circle((lx, ly), SCREWS[pu["M"]][3] / 2, dxfattribs={"layer": "PILOTI"})
                msp.add_arc((lx, ly), pu["M"] / 2, 0, 270, dxfattribs={"layer": "PILOTI"})
                lines.append(f"sus: filet M{pu['M']} adanc {fnum(2 * pu['M'])} la X {fnum(pu['at'][0])} "
                             f"Y {fnum(pu['at'][1])} (surub de retinere)")
            else:
                lines.append("presat H7/n6 in portpoanson (fara surub)")
        for i, t in enumerate(lines):
            _text(msp, t, x, -6 - 4 * i, 2.2)
        x += max(x1 - x0, 45.0) + 15
    return doc


def plan_png(res, path, dpi=150):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    fig = Figure(figsize=(10, 3.6))
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0.01, 0.02, 0.98, 0.88])
    draw_plan(ax, res)
    fig.savefig(path, dpi=dpi)


def die_png(res, path, dpi=150):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.patches import Polygon as MPoly, Rectangle
    fig = Figure(figsize=(7, 7 * res["PLy"] / res["PLx"] + 0.4))
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0.02, 0.02, 0.96, 0.9])
    ax.set_aspect("equal")
    ax.axis("off")
    X, Y = res["PLx"] / 2, res["PLy"] / 2
    ax.add_patch(Rectangle((-X, -Y), 2 * X, 2 * Y, fc="#e8e8e8", ec="k"))
    cx, cy = res["cp"]
    for o in res["ops"]:
        pts = segs_pts(segs_xform(o["die"], 0, (o["step"] - 1) * res["p"] - cx, -cy))
        ax.add_patch(MPoly(pts, closed=True, fc="white", ec=KIND_COLOR[o["kind"]], lw=1.2))
    ax.plot([0], [0], "+", ms=16, mew=2, color="#c00")
    ax.set_xlim(-X - 3, X + 3)
    ax.set_ylim(-Y - 3, Y + 3)
    ax.set_title(("Matrita (verde) si gaurile poansonului-matrita (albastru) " if res.get("comb") else "Placa taietoare ") +
                 f"{fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hd'])} mm "
                 "(+ = axa presei)", fontsize=9)
    fig.savefig(path, dpi=dpi)


# ============================================================ constructia stantei (placi, prinderi, coloane, degajare)
# surub ISO 4762 M: (gaura de trecere, lamaj Ø, adancime lamaj, burghiu pentru filet)
SCREWS = {4: (4.5, 8.0, 4.5, 3.3), 5: (5.5, 10.0, 5.5, 4.2), 6: (6.6, 11.0, 6.5, 5.0), 8: (9.0, 15.0, 8.5, 6.8),
          10: (11.0, 18.0, 10.5, 8.5), 12: (13.5, 20.0, 12.5, 10.2), 16: (17.5, 26.0, 16.5, 14.0)}
SCREW_L = [10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 180, 200]
DOWEL_L = [12, 16, 20, 24, 30, 36, 40, 45, 50, 60, 70, 80, 90, 100, 120]
COLUMNS = [(125, 20, 32), (200, 25, 38), (315, 32, 48), (1e9, 40, 58)]   # latura max placa -> Ø coloana, Ø bucsa
BASE_H = [(220, 30), (320, 35), (450, 40), (1e9, 50)]                    # latura max placa de baza -> grosime
COLOANE = [("diag", "2 coloane pe diagonala"), ("spate", "2 coloane in spate"), ("4", "4 coloane")]
SPRINGS = [(500, 16), (800, 20), (1300, 25), (2100, 32), (3300, 40), (5000, 50)]   # arc ISO 10243 rosu: forta la ~25%
CLEAR_UP = 8.0        # portpoanson - placa de ghidare la punctul mort inferior [mm]
PENETR = 1.0          # patrunderea poansonului in placa taietoare / a poansonului-matrita in matrita [mm]
SPRING_SPACE = 30.0   # stanta combinata: spatiul arcurilor sub desprinzator [mm]
MATERIAL_PL = {"baza": "S355 (OL52)", "taietoare": "1.2379, calit 58-60 HRC", "ghidare": "C45",
               "rigle": "C45", "portpoanson": "C45", "presiune": "1.2842, calit 54-58 HRC",
               "poanson": "1.2379, calit 58-62 HRC", "aruncator": "1.2842, calit 54-58 HRC", "desprinzator": "C45"}


def land_auto(s):
    """Inaltimea portiunii cilindrice (latime de taiere) h din placa taietoare, dupa grosimea tablei."""
    return next(h for lim, h in ((1.0, 3.0), (2.0, 4.0), (3.0, 5.0), (5.0, 6.0), (1e9, 8.0)) if s <= lim + 1e-9)


def alfa_auto(s):
    """Unghiul de degajare (conul de sub latime) [grade]."""
    return 0.5 if s <= 2 else (1.0 if s <= 4 else 1.5)


def screw_size(L):
    return next(M for lim, M in ((100, 6), (200, 8), (320, 10), (500, 12), (1e9, 16)) if L <= lim)


def _std_len(v, table):
    return next((x for x in table if x >= v - 1e-9), table[-1])


def _union(geoms):
    from shapely.ops import unary_union
    from shapely.geometry import GeometryCollection
    g = [x for x in geoms if x is not None and not x.is_empty]
    return unary_union(g) if g else GeometryCollection()


def _poly_segs(poly):
    """Poligon shapely -> lant de linii (exteriorul)."""
    c = list(poly.exterior.coords)
    return [{"k": "L", "s": tuple(c[i]), "e": tuple(c[i + 1])} for i in range(len(c) - 1)]


def _offset_any(segs, d):
    try:
        return segs_offset(segs, d)
    except ValueError:
        return _poly_segs(segs_poly(segs).buffer(d, join_style=2))


def _r05(v):
    return round(v * 2) / 2


def place_ring(X, Y, e, targets, forb, clear, mind, taken=()):
    """Gauri pe conturul dreptunghiului +-(X-e), +-(Y-e) (daca nu se poate, putin mai spre interior): pentru fiecare
    tinta, cel mai apropiat punct aflat la >= clear de forb si la >= mind de gaurile deja puse (si de taken).
    -> (puncte, cate nu s-au gasit)."""
    from shapely.geometry import Point, Polygon
    out, miss = [], 0
    for tx, ty in targets:
        found = None
        for ee in (e, e + 4, e + 8, e + 12):
            if X - ee < 2 or Y - ee < 2:
                break
            ring = Polygon([(-X + ee, -Y + ee), (X - ee, -Y + ee), (X - ee, Y - ee), (-X + ee, Y - ee)]).exterior
            L = ring.length
            t0 = ring.project(Point(tx, ty))
            for k in range(0, int(L / 2) + 1):
                for sg in ((1, -1) if k else (1,)):
                    q = ring.interpolate((t0 + sg * k) % L)
                    q = (_r05(q.x), _r05(q.y))
                    if (forb.is_empty or Point(q).distance(forb) >= clear - 0.3) and \
                            all(math.dist(q, o) >= mind - 1e-9 for o in out + list(taken)):
                        found = q
                        break
                if found:
                    break
            if found:
                break
        if found:
            out.append(found)
        else:
            miss += 1
    return out, miss


def place_region(region, n, mind):
    """Cel mult n puncte in regiune (shapely), cat mai departate intre ele (si de centru, primul)."""
    from shapely.geometry import Point
    from shapely.prepared import prep
    if region.is_empty:
        return []
    x0, y0, x1, y1 = region.bounds
    step = max(0.5, max(x1 - x0, y1 - y0) / 150)
    P = prep(region)
    pts = [(x, y) for x in np.arange(x0, x1 + 1e-9, step) for y in np.arange(y0, y1 + 1e-9, step)
           if P.contains(Point(x, y))]
    if not pts:
        return []
    A = np.array(pts)
    c = A.mean(0)
    out = [A[int(np.argmax(((A - c) ** 2).sum(1)))]]
    d = ((A - out[0]) ** 2).sum(1)
    while len(out) < n:
        i = int(np.argmax(d))
        if d[i] < mind ** 2:
            break
        out.append(A[i])
        d = np.minimum(d, ((A - A[i]) ** 2).sum(1))
    return [(_r05(float(x)), _r05(float(y))) for x, y in out]


def _corner_targets(X, Y, e, n):
    t = [(-X + e, -Y + e), (X - e, -Y + e), (X - e, Y - e), (-X + e, Y - e)]
    if n >= 6:
        t += [(0, -Y + e), (0, Y - e)] if X >= Y else [(-X + e, 0), (X - e, 0)]
    return t[:n]


def _H(kind, x, y, d, label, D=None, hidden=False, letter=""):
    return dict(kind=kind, x=x, y=y, d=d, D=D, label=label, hidden=hidden, letter=letter)


def constructie(res):
    """Constructia completa a stantei: placile (dimensiuni, grosimi, cotele z), gaurile de prindere (suruburi
    ISO 4762, stifturi ISO 8734), coloanele si bucsele, gaurile de cadere din placa de baza, degajarea (latime h +
    con alfa) numai in placa taietoare (la combinata: in gaurile poansonului-matrita), poansoane drepte retinute
    cu surub de sus. Prindere pe presa cu bride (fara cep): originea = axa presei = centrul de presiune.
    -> dict (plates, punches, cols, screws, heights, warn, ...)."""
    from shapely.geometry import Polygon, Point, box
    prm, s = res["prm"], res["prm"]["s"]
    comb, p = res.get("comb"), res["p"]
    cx, cy = res["cp"]
    X, Y = res["PLx"] / 2, res["PLy"] / 2
    Lmax = max(res["PLx"], res["PLy"])
    Hd, Hg = res["Hd"], res["Hg"]
    warn = []
    h = prm.get("h") or land_auto(s)
    al = prm.get("alfa") if prm.get("alfa") is not None else alfa_auto(s)
    if h > Hd - 5:
        warn.append(f"Latimea de taiere h = {fnum(h)} mm este prea mare pentru placa de {fnum(Hd)} mm.")
    if not 0 <= al <= 5:
        warn.append(f"Unghiul de degajare {fnum(al)} grade este neobisnuit (uzual 0,5 - 1,5).")
    widen = max(0.0, Hd - h) * math.tan(math.radians(al))       # cat se largeste deschiderea la fata de jos
    M = screw_size(Lmax)
    dthru, dcb, kcb, dtap = SCREWS[M]
    dw = M                                                       # stifturi cilindrice Ø = M
    e = math.ceil(max(dcb / 2 + 5, 1.6 * M) * 2) / 2              # distanta gaurilor de la marginea placii
    clear = max(dcb / 2 + 3, 1.5 * M)
    mind = 2.5 * M
    nscr = 4 if Lmax <= 220 else 6
    Dc, Db = next((c_, b_) for lim, c_, b_ in COLUMNS if Lmax <= lim)
    ec = Db / 2 + 6
    BX = 5 * math.ceil((X + ec + Db / 2 + 12) / 5)
    BY = 5 * math.ceil((Y + ec + Db / 2 + 12) / 5)
    Hb = next(hb for lim, hb in BASE_H if max(2 * BX, 2 * BY) <= lim)
    arr = prm.get("coloane") or "diag"
    corners = {"diag": [(-1, -1), (1, 1)], "spate": [(-1, 1), (1, 1)],
               "4": [(-1, -1), (1, -1), (1, 1), (-1, 1)]}.get(arr, [(-1, -1), (1, 1)])
    cols = []
    for i, (sx, sy) in enumerate(corners):
        d_ = Dc + (2 if arr != "4" and i == 1 else 0)            # diametre diferite: montaj intr-un singur fel
        xx = sx * (X + ec) - (5 if arr == "4" and i == 2 else 0)  # la 4 coloane: una deplasata 5 mm
        cols.append(dict(x=xx, y=sy * (Y + ec), d=d_, D=Db + (d_ - Dc)))

    def xy(segs, o):
        return segs_xform(segs, 0, (o["step"] - 1) * p - cx, -cy)

    ops = res["ops"]
    perf = [o for o in ops if o["kind"] == "perf"]
    dec = [o for o in ops if o["kind"] == "dec"][0]
    plates, punches, notes = [], [], []

    # ---- poansoanele: drepte pe toata lungimea, retinute de sus cu un surub in capatul lor
    from shapely.ops import polylabel
    pil = [Point(pl["c"][0] + (res["dec_step"] - 1) * p - cx, pl["c"][1] - cy).buffer(pl["d"] / 2 + 2)
           for pl in res["pilots"]]
    for o in ops:
        if comb and o["kind"] == "dec":
            continue                                             # combinata: poansonul de decupare = poansonul-matrita
        seg = xy(o["punch"], o)
        P = segs_poly(seg)
        Pz = P.difference(_union(pil)) if o["kind"] == "dec" and pil else P
        try:
            q = polylabel(Pz if Pz.geom_type == "Polygon" else max(Pz.geoms, key=lambda g: g.area), tolerance=0.05)
            r = Pz.exterior.distance(q) if Pz.geom_type == "Polygon" else P.exterior.distance(q)
            for g in getattr(Pz, "interiors", []):
                r = min(r, Polygon(g).exterior.distance(q))
        except Exception:
            q, r = None, 0.0
        Mr = max([m_ for m_ in (4, 5, 6, 8, 10, 12) if m_ <= r], default=None)
        punches.append(dict(op=o, segs=seg, poly=P, M=Mr, at=(_r05(q.x), _r05(q.y)) if (q is not None and Mr) else None))

    # ---- cotele pe verticala (z = 0 = fata de sus a placii de baza inferioare), la punctul mort inferior
    Hp = _std_len(max(15.0, 0.7 * Hd), PLATE_STD)
    Hpr = 8.0 if res["F"] < 150e3 else 10.0
    Z = {}
    if comb:
        Hds = _std_len(max(12.0, 0.5 * Hd), PLATE_STD)
        Hpm = SPRING_SPACE + Hds
        Z["pm"] = (0.0, Hpm)
        zm = Hpm - PENETR
        Z["ds"] = (zm - s - Hds, zm - s)                          # desprinzatorul apasat (repaus: 1 mm peste poanson-matrita)
        Z["m"] = (zm, zm + Hd)
        Z["pp"] = (zm + Hd, zm + Hd + Hp)
        Lp = Hd + Hp                                              # poansoane de perforare: varful in fata matritei
    else:
        Hr = float(math.ceil(s + 3.0))
        Z["pt"] = (0.0, Hd)
        Z["rg"] = (Hd, Hd + Hr)
        Z["pg"] = (Hd + Hr, Hd + Hr + Hg)
        z0 = Hd + Hr + Hg + CLEAR_UP
        Z["pp"] = (z0, z0 + Hp)
        Lp = Hp + CLEAR_UP + Hg + Hr + PENETR
    Z["pr"] = (Z["pp"][1], Z["pp"][1] + Hpr)
    Z["bs"] = (Z["pr"][1], Z["pr"][1] + Hb)
    Z["bi"] = (-Hb, 0.0)
    Hinch = Z["bs"][1] + Hb
    Lcol = Hinch - 3.0
    for c_ in cols:
        c_["L"] = Lcol

    def plate(key, file, title, mat, H, zk, outlines, items, feats, extra=None, sec=None, Xh=None, Yh=None):
        plates.append(dict(key=key, file=file, title=title, mat=mat, H=H, z=Z[zk], outlines=outlines, items=items,
                           feats=feats, notes=extra or [], sec=sec, X=Xh, Y=Yh))

    rectP = rect_segs(-X, -Y, X, Y)
    rectB = rect_segs(-BX, -BY, BX, BY)
    bride = [rect_segs(-X, Y + 4, X, BY - 3), rect_segs(-X, -BY + 3, X, -Y - 4)]
    col_feats_i = [_H("col", c_["x"], c_["y"], c_["d"], f"Ø{fnum(c_['d'])} H7 coloana (presata)") for c_ in cols]
    col_feats_s = [_H("bush", c_["x"], c_["y"], c_["D"], f"Ø{fnum(c_['D'])} H7 bucsa de ghidare (coloana Ø{fnum(c_['d'])})")
                   for c_ in cols]

    # ---- suruburile de retinere a poansoanelor (prin placa de baza sus si placa de presiune)
    ret_bs, ret_pr = [], []
    for pu in punches:
        if pu["M"]:
            t_, D_, k_, _ = SCREWS[pu["M"]]
            ret_bs.append(_H("cb", pu["at"][0], pu["at"][1], t_, f"Ø{fnum(t_)} / lamaj Ø{fnum(D_)} x {fnum(k_)} "
                             f"(sus) - surub M{pu['M']} retinere poanson", D=D_))
            ret_pr.append(_H("thru", pu["at"][0], pu["at"][1], t_, f"Ø{fnum(t_)} - surub M{pu['M']} retinere poanson"))
    thin = [pu["op"]["name"] for pu in punches if not pu["M"]]
    if thin:
        warn.append(", ".join(thin) + (" sunt prea subtiri" if len(thin) > 1 else " este prea subtire") +
                    " pentru un surub de retinere (M4 cere minim Ø8 inscris): presate H7/n6 in portpoanson - "
                    "verificati sa nu fie smulse la extragere (sau lipite / stift transversal).")

    def scr_len(clamp, eng):
        return _std_len(clamp + eng, SCREW_L)

    slug_pi = []                                                  # gaurile de cadere din placa de baza inferioara
    if comb:
        # ================= STANTA COMBINATA
        widen = max(0.0, Hpm - h) * math.tan(math.radians(al))   # conul merge pe toata inaltimea poansonului-matrita
        mat_seg = xy(dec["die"], dec)                             # deschiderea matritei = piesa (dreapta, aruncatorul)
        ej_seg = _offset_any(xy(dec["cut"], dec), -EJECT_GAP)
        col_seg = _offset_any(ej_seg, 3.0)                        # gulerul aruncatorului
        pock_seg = _offset_any(col_seg, 0.5)                      # buzunarul gulerului in portpoanson
        pm_seg = xy(dec["punch"], dec)
        pm_holes = [xy(o["die"], o) for o in perf]
        pm_rel = [_offset_any(sg, widen) for sg in pm_holes]
        slug_pi = [_offset_any(sg, widen + 1.0) for sg in pm_holes]
        punch_holes = [pu["segs"] for pu in punches]
        # -- sus: matrita + portpoanson + placa de presiune + placa de baza, suruburi de sus filetate in matrita
        forbU = _union([segs_poly(pock_seg).buffer(1.0)] + [segs_poly(sg) for sg in punch_holes])
        su, m1 = place_ring(X, Y, e, _corner_targets(X, Y, e, nscr), forbU, clear, mind)
        du, m2 = place_ring(X, Y, e, [(-X + e + 3 * M, -Y + e), (X - e - 3 * M, Y - e)], forbU, clear, mind, su)
        # -- tijele de aruncare (prin placa de baza, placa de presiune, portpoanson) pe gulerul aruncatorului
        Fa = res["Fa"]
        dr = 8.0 if Fa < 8e3 else 10.0
        regE = segs_poly(ej_seg).buffer(-(dr / 2 + 2)).difference(
            _union([segs_poly(sg).buffer(dr / 2 + 2) for sg in punch_holes]))
        nr = 3 if segs_poly(ej_seg).area > 3000 else 2
        rods = place_region(regE, nr, 3 * dr)
        if len(rods) < 2:
            warn.append("Aruncatorul este prea mic pentru doua tije de aruncare: verificati manual.")
        # -- jos: poansonul-matrita prins de jos pe placa de baza (suruburi filetate in el)
        Mpm = next((m_ for m_ in (10, 8, 6, 5) if m_ <= M), 6)
        regPM = None
        for m_ in (Mpm, 8, 6, 5, 4):
            if m_ > Mpm:
                continue
            w_ = m_ / 2 + max(3.0, 0.6 * m_)
            regPM = segs_poly(pm_seg).buffer(-w_).difference(_union([segs_poly(sg).buffer(w_) for sg in pm_rel]))
            pts_ = place_region(regPM, 6, 2 * m_)
            if len(pts_) >= 4:
                Mpm = m_
                break
        else:
            pts_ = place_region(regPM, 4, 2 * Mpm) if regPM is not None else []
        # cele mai departate puncte -> suruburi; urmatoarele -> stifturi (2 suruburi + 2 stifturi la piese mici)
        nsc = 4 if len(pts_) >= 6 else 2
        spm, dpm = pts_[:nsc], pts_[nsc:nsc + 2]
        if len(dpm) < 2:
            warn.append("Poansonul-matrita nu are loc pentru doua stifturi de centrare: verificati manual.")
        if len(spm) < 2:
            warn.append("Poansonul-matrita nu are loc pentru doua suruburi de prindere: verificati manual.")
        t2, D2, k2, dt2 = SCREWS[Mpm]
        # -- desprinzatorul elastic: arcuri + suruburi cu umar (limitare cursa)
        ds_open = _offset_any(pm_seg, 0.1)
        forbD = segs_poly(ds_open)
        plateR = box(-X, -Y, X, Y)
        sp, dsp, ns, Fs = [], None, 0, 0.0
        for cap, d_ in reversed(SPRINGS):                      # arcul cel mai mare care incape (cele mai putine arcuri)
            n_ = max(4, math.ceil(1.25 * res["Fe"] / cap))
            if n_ > 16:
                continue
            reg = plateR.buffer(-(d_ / 2 + 3)).difference(forbD.buffer(d_ / 2 + 3))
            pts_ = place_region(reg, n_, d_ + 6)
            if len(pts_) >= n_:
                sp, dsp, ns, Fs = pts_, d_, n_, 1.25 * res["Fe"] / n_
                break
        if not sp:
            dsp, ns = 16, 4
            Fs = 1.25 * res["Fe"] / ns
            warn.append("Arcurile desprinzatorului nu incap in jurul poansonului-matrita: mariti placa sau folositi "
                        "un tampon elastic (poliuretan).")
        Mu = 8 if Lmax <= 220 else 10                              # surub cu umar ISO 7379, Ø umar = Mu + 2
        regL = plateR.buffer(-(Mu + 4)).difference(_union([forbD.buffer(Mu + 4)] +
                                                          [Point(q).buffer(dsp / 2 + Mu + 4) for q in sp]))
        lim_ = place_region(regL, 4, 3 * Mu)
        m3 = 0
        m4 = 4 - len(lim_)
        if m1 or m2 or m3 or m4:
            warn.append("Nu s-au putut pune toate gaurile de prindere (placa prea mica / deschideri prea aproape de "
                        "margine): verificati desenele.")
        L_up = scr_len(Hb - kcb + Hpr + Hp, 1.5 * M)
        Ld_up = _std_len(Hb + Hpr + Hp + 1.5 * dw, DOWEL_L)
        # placi
        f_scr_bs = [_H("cb", *q, dthru, f"Ø{fnum(dthru)} / lamaj Ø{fnum(dcb)} x {fnum(kcb)} (sus) - surub M{M} x {L_up}",
                       D=dcb) for q in su]
        f_dow = [_H("dowel", *q, dw, f"Ø{fnum(dw)} H7 - stift ISO 8734 Ø{fnum(dw)} x {Ld_up}") for q in du]
        f_rod = [_H("thru", *q, dr + 0.5, f"Ø{fnum(dr + 0.5)} - tija de aruncare Ø{fnum(dr)}") for q in rods]
        plate("bs", "placa_baza_sup.dxf", "PLACA DE BAZA SUPERIOARA", MATERIAL_PL["baza"], Hb, "bs", [rectB],
              bride and [(sg, "BRIDE", "DASHED") for sg in bride], f_scr_bs + f_dow + f_rod + ret_bs + col_feats_s,
              ["prindere pe culisoul presei cu bride pe marginile hasurate punctat (fara cep)",
               "tijele de aruncare: " + ("lovite de traversa de aruncare a presei la revenire" if not res.get("blank")
                                         else "apasate de un tampon elastic (arcuri / cauciuc) prins deasupra")],
              Xh=BX, Yh=BY)
        plate("pr", "placa_presiune.dxf", "PLACA DE PRESIUNE", MATERIAL_PL["presiune"], Hpr, "pr", [rectP], [],
              [_H("thru", *q, dthru, f"Ø{fnum(dthru)} - surub M{M}") for q in su] + f_dow + f_rod + ret_pr, Xh=X, Yh=Y)
        plate("pp", "portpoanson.dxf", "PORTPOANSON", MATERIAL_PL["portpoanson"], Hp, "pp", [rectP],
              [(sg, "DESCHIDERI", None) for sg in punch_holes] + [(pock_seg, "ASCUNS", "DASHED")],
              [_H("thru", *q, dthru, f"Ø{fnum(dthru)} - surub M{M}") for q in su] + f_dow + f_rod,
              [f"poansoane presate H7/m6 (deschideri = cota poansoanelor)",
               f"buzunar pentru gulerul aruncatorului (de jos), adancime {fnum(6 + s + PENETR + 1)} mm (punctat)"],
              sec=dict(holes=_union([segs_poly(sg) for sg in punch_holes] + [segs_poly(pock_seg)])), Xh=X, Yh=Y)
        plate("m", "matrita.dxf", "MATRITA (sus)", MATERIAL_PL["taietoare"], Hd, "m", [rectP],
              [(mat_seg, "DESCHIDERI", None)],
              [_H("tap", *q, dtap, f"M{M} - filet strapuns (suruburile de sus)", D=M) for q in su] + f_dow,
              ["deschiderea = cota piesei, DREAPTA pe toata inaltimea (in ea culiseaza aruncatorul)"],
              sec=dict(holes=segs_poly(mat_seg)), Xh=X, Yh=Y)
        plate("ej", "aruncator.dxf", "ARUNCATOR (in matrita)", MATERIAL_PL["aruncator"], Hd + 0.5 + 6, "m",
              [ej_seg, col_seg], [(sg, "DESCHIDERI", None) for sg in punch_holes],
              [_H("mark", *q, dr, f"asezarea tijei de aruncare Ø{fnum(dr)}") for q in rods],
              [f"corp = piesa - {fnum(EJECT_GAP, 2)} pe parte, inaltime {fnum(Hd + 0.5)} (iese 0,5 mm din matrita in "
               "repaus); guler +3 mm pe parte, grosime 6 mm (opritor pe fata de sus a matritei)",
               "gaurile = cota poansoanelor de perforare (le ghideaza)",
               ("RIGID: lovit prin tije de traversa presei la revenire" if not res.get("blank") else
                "ELASTIC: tijele apasate de un tampon elastic - forta Fa se aduna la forta presei")])
        f_pm_t = [_H("tap", *q, dt2, f"M{Mpm} - filet adancime {fnum(2 * Mpm)} (de jos)", D=Mpm, hidden=True) for q in spm]
        Ld_pm = _std_len(Hb + 1.5 * Mpm, DOWEL_L)
        f_pm_d = [_H("dowel", *q, Mpm, f"Ø{fnum(Mpm)} H7 - stift ISO 8734 Ø{fnum(Mpm)} x {Ld_pm}") for q in dpm]
        plate("pm", "poanson_matrita.dxf", "POANSON-MATRITA (jos)", MATERIAL_PL["poanson"], Hpm, "pm",
              [pm_seg], [(sg, "DESCHIDERI", None) for sg in pm_holes] + [(sg, "DEGAJARE", "DASHED") for sg in pm_rel],
              f_pm_t + f_pm_d,
              [f"exterior = piesa - j, DREPT pe toata inaltimea {fnum(Hpm)} mm",
               f"gaurile = gaura + j: latime h = {fnum(h)} mm, apoi con {fnum(al, 2)} grade (punctat = fata de jos, "
               f"+{fnum(widen, 2)} mm pe parte)"],
              sec=dict(holes=_union([segs_poly(sg) for sg in pm_holes]), outline=segs_poly(pm_seg)))
        f_sp = [_H("pocket", *q, dsp + 1, f"Ø{fnum(dsp + 1)} x 10 adanc (de jos) - arc ISO 10243 Ø{fnum(dsp)}",
                   hidden=True) for q in sp]
        t3, D3, k3, dt3 = SCREWS[Mu]
        f_lim = [_H("tap", *q, dt3, f"M{Mu} - filet adancime {fnum(1.5 * Mu)} (de jos) - surub cu umar ISO 7379",
                    D=Mu, hidden=True) for q in lim_]
        plate("ds", "desprinzator.dxf", "DESPRINZATOR (elastic, jos)", MATERIAL_PL["desprinzator"], Hds, "ds",
              [rectP], [(ds_open, "DESCHIDERI", None)], f_sp + f_lim,
              [f"deschiderea = poansonul-matrita + 0,1 pe parte; in repaus fata de sus e cu 1 mm peste poansonul-matrita",
               f"{len(sp)} arcuri Ø{fnum(dsp)}: forta pe arc la precomprimare >= {fnum(Fs, 0)} N "
               f"(Fe = {fnum(res['Fe'] / 1000, 2)} kN, rezerva 25%) - alegeti arcul din catalog"],
              sec=dict(holes=segs_poly(ds_open)), Xh=X, Yh=Y)
        f_bi = ([_H("cb", *q, t2, f"Ø{fnum(t2)} / lamaj Ø{fnum(D2)} x {fnum(k2)} (jos) - surub M{Mpm} x "
                    f"{scr_len(Hb - k2, 2 * Mpm)}", D=D2, hidden=True) for q in spm] +
                [_H("dowel", *q, Mpm, f"Ø{fnum(Mpm)} H7 - stift poanson-matrita") for q in dpm] +
                [_H("cb", *q, Mu + 2.5, f"Ø{fnum(Mu + 2.5)} / lamaj Ø{fnum(D3 + 4)} x {fnum(k3 + 2)} (jos) - surub cu "
                    f"umar Ø{fnum(Mu + 2)} / M{Mu}", D=D3 + 4, hidden=True) for q in lim_] + col_feats_i)
        plate("bi", "placa_baza_inf.dxf", "PLACA DE BAZA INFERIOARA", MATERIAL_PL["baza"], Hb, "bi", [rectB],
              [(sg, "DESCHIDERI", None) for sg in slug_pi] + [(sg, "BRIDE", "DASHED") for sg in bride] +
              [(pm_seg, "ASCUNS", "DASHED")], f_bi,
              ["gaurile de cadere a deseurilor = gaura din poansonul-matrita + " + fnum(widen + 1.0, 2) + " mm pe parte",
               "arcurile desprinzatorului se sprijina pe fata de sus; prindere pe masa presei cu bride (punctat)"],
              sec=dict(holes=_union([segs_poly(sg) for sg in slug_pi])), Xh=BX, Yh=BY)
        screws = [("Suruburi sus (placa de baza - presiune - portpoanson - matrita)",
                   f"{len(su)} x M{M} x {L_up} ISO 4762, filetate in matrita; stifturi {len(du)} x Ø{fnum(dw)} x {Ld_up}"),
                  ("Prinderea poansonului-matrita", f"{len(spm)} x M{Mpm} x {scr_len(Hb - k2, 2 * Mpm)} ISO 4762 de "
                   f"jos; stifturi {len(dpm)} x Ø{fnum(Mpm)} x {Ld_pm}"),
                  ("Desprinzator", f"{len(sp)} arcuri Ø{fnum(dsp)} ISO 10243 (>= {fnum(Fs, 0)} N fiecare la "
                   f"precomprimare); {len(lim_)} suruburi cu umar Ø{fnum(Mu + 2)} / M{Mu} ISO 7379"),
                  ("Tije de aruncare", f"{len(rods)} x Ø{fnum(dr)}")]
    else:
        # ================= STANTA PROGRESIVA
        die_segs = [(o, xy(o["die"], o)) for o in ops]
        rel = [_offset_any(sg, widen) for _, sg in die_segs]
        slug_pi = [_offset_any(sg, widen + 1.0) for _, sg in die_segs]
        g = 0.25
        yb0, yb1 = -cy - g, res["B"] - cy + g
        xs = p / 2 - cx              # treapta de oprire = capatul de iesire al cutitului de pas
        kw = res["kw"]
        band = box(-X - 1, yb0, X + 1, yb1)
        forbL = _union([segs_poly(sg) for sg in slug_pi] + [band])
        sl, m1 = place_ring(X, Y, e, _corner_targets(X, Y, e, nscr), forbL, clear, mind)
        dl, m2 = place_ring(X, Y, e, [(-X + e + 3 * M, -Y + e), (X - e - 3 * M, Y - e)], forbL, clear, mind, sl)
        forbU = _union([pu["poly"] for pu in punches])
        su, m3 = place_ring(X, Y, e, _corner_targets(X, Y, e, nscr), forbU, clear, mind)
        du, m4 = place_ring(X, Y, e, [(-X + e + 3 * M, -Y + e), (X - e - 3 * M, Y - e)], forbU, clear, mind, su)
        if m1 or m2 or m3 or m4:
            warn.append("Nu s-au putut pune toate gaurile de prindere (placa prea mica / deschideri prea aproape de "
                        "margine): verificati desenele.")
        if min(Y + yb0, Y - yb1) < dcb + 4:
            warn.append(f"Riglele de ghidare au sub {fnum(dcb + 4)} mm latime: suruburile M{M} abia incap - "
                        "mariti marginea placii.")
        L_lo = scr_len(Hg - kcb + Hr + Hd, 1.5 * M)
        Ld_lo = _std_len(Hg + Hr + Hd + 1.5 * dw, DOWEL_L)
        L_up = scr_len(Hb - kcb + Hpr, min(1.5 * M, Hp - 2))
        Ld_up = _std_len(Hb + Hpr + min(Hp, 1.5 * dw), DOWEL_L)
        # rigle: fata / spate (spatele are treapta dupa cutitul de pas)
        front = rect_segs(-X, -Y, X, yb0)
        if kw > 0 and -X < xs < X:
            yk = res["B"] - kw - cy + g
            back = [{"k": "L", "s": a_, "e": b_} for a_, b_ in zip(
                [(-X, yb1), (xs, yb1), (xs, yk), (X, yk), (X, Y), (-X, Y)],
                [(xs, yb1), (xs, yk), (X, yk), (X, Y), (-X, Y), (-X, yb1)])]
        else:
            back = rect_segs(-X, yb1, X, Y)
        f_scr_pg = [_H("cb", *q, dthru, f"Ø{fnum(dthru)} / lamaj Ø{fnum(dcb)} x {fnum(kcb)} (sus) - surub M{M} x {L_lo}",
                       D=dcb) for q in sl]
        f_thr_l = [_H("thru", *q, dthru, f"Ø{fnum(dthru)} - surub M{M}") for q in sl]
        f_dow_l = [_H("dowel", *q, dw, f"Ø{fnum(dw)} H7 - stift ISO 8734 Ø{fnum(dw)} x {Ld_lo}") for q in dl]
        f_scr_bs = [_H("cb", *q, dthru, f"Ø{fnum(dthru)} / lamaj Ø{fnum(dcb)} x {fnum(kcb)} (sus) - surub M{M} x {L_up}",
                       D=dcb) for q in su]
        f_dow_u = [_H("dowel", *q, dw, f"Ø{fnum(dw)} H7 - stift ISO 8734 Ø{fnum(dw)} x {Ld_up}") for q in du]
        punch_segs = [pu["segs"] for pu in punches]
        plate("bs", "placa_baza_sup.dxf", "PLACA DE BAZA SUPERIOARA", MATERIAL_PL["baza"], Hb, "bs", [rectB],
              [(sg, "BRIDE", "DASHED") for sg in bride], f_scr_bs + f_dow_u + ret_bs + col_feats_s,
              ["prindere pe culisoul presei cu bride pe marginile punctate (fara cep); axa presei = 0,0"],
              Xh=BX, Yh=BY)
        plate("pr", "placa_presiune.dxf", "PLACA DE PRESIUNE", MATERIAL_PL["presiune"], Hpr, "pr", [rectP],
              [(sg, "ASCUNS", "DASHED") for sg in punch_segs],
              [_H("thru", *q, dthru, f"Ø{fnum(dthru)} - surub M{M}") for q in su] + f_dow_u + ret_pr,
              ["preia apasarea poansoanelor (punctat = capetele lor)"], Xh=X, Yh=Y)
        plate("pp", "portpoanson.dxf", "PORTPOANSON", MATERIAL_PL["portpoanson"], Hp, "pp", [rectP],
              [(sg, "DESCHIDERI", None) for sg in punch_segs],
              [_H("tap", *q, dtap, f"M{M} - filet strapuns (suruburile de sus)", D=M) for q in su] + f_dow_u,
              ["poansoane drepte presate H7/m6 (deschideri = cota poansoanelor)"],
              sec=dict(holes=_union([pu["poly"] for pu in punches])), Xh=X, Yh=Y)
        guide_items = [(sg, "DESCHIDERI", None) for sg in punch_segs] + [
            (rect_segs(-X, yb0, X, yb1), "CANAL", "DASHED")]
        plate("pg", "placa_ghidare.dxf", "PLACA DE GHIDARE (fixa)", MATERIAL_PL["ghidare"], Hg, "pg", [rectP],
              guide_items, f_scr_pg + f_dow_l,
              ["deschideri = cota poansoanelor (ajustaj H7/h6); punctat = canalul benzii (in rigle)"],
              sec=dict(holes=_union([pu["poly"] for pu in punches])), Xh=X, Yh=Y)
        plate("rg", "rigle.dxf", f"RIGLE DE GHIDARE A BENZII (2 buc.)", MATERIAL_PL["rigle"], Hr, "rg", [front, back],
              [], f_thr_l + f_dow_l,
              [f"canalul benzii: latime B + 2 x {fnum(g, 2)} = {fnum(res['B'] + 2 * g)} mm, inaltime {fnum(Hr)} mm" +
               (f"; OPRITOR: treapta de {fnum(kw)} mm in rigla de spate la X = {fnum(xs)} (capatul de iesire al "
                "cutitului de pas): umarul taiat de cutit se opreste in ea dupa fiecare avans, la pornire se opreste "
                "tot aici capatul benzii" if kw > 0 else "")],
              sec=dict(outline=_union([segs_poly(front), segs_poly(back)])))
        plate("pt", "placa_taietoare.dxf", "PLACA TAIETOARE", MATERIAL_PL["taietoare"], Hd, "pt", [rectP],
              [(sg, "DESCHIDERI", None) for _, sg in die_segs] + [(sg, "DEGAJARE", "DASHED") for sg in rel],
              f_thr_l + f_dow_l,
              [f"deschideri = cu jocul inclus; latime de taiere h = {fnum(h)} mm, apoi con de degajare "
               f"{fnum(al, 2)} grade pana jos (punctat = fata de jos, +{fnum(widen, 2)} mm pe parte)"],
              sec=dict(holes=_union([segs_poly(sg) for _, sg in die_segs])), Xh=X, Yh=Y)
        plate("bi", "placa_baza_inf.dxf", "PLACA DE BAZA INFERIOARA", MATERIAL_PL["baza"], Hb, "bi", [rectB],
              [(sg, "DESCHIDERI", None) for sg in slug_pi] + [(sg, "BRIDE", "DASHED") for sg in bride],
              [_H("tap", *q, dtap, f"M{M} - filet strapuns (suruburile placii taietoare)", D=M) for q in sl] +
              [_H("dowel", *q, dw, f"Ø{fnum(dw)} H7 - stift placa taietoare") for q in dl] + col_feats_i,
              ["gaurile de cadere = deschiderea placii taietoare + " + fnum(widen + 1.0, 2) + " mm pe parte",
               "prindere pe masa presei cu bride pe marginile punctate"],
              sec=dict(holes=_union([segs_poly(sg) for sg in slug_pi])), Xh=BX, Yh=BY)
        screws = [("Suruburi jos (ghidare - rigle - placa taietoare - baza)",
                   f"{len(sl)} x M{M} x {L_lo} ISO 4762, filetate in placa de baza; stifturi {len(dl)} x Ø{fnum(dw)} x {Ld_lo}"),
                  ("Suruburi sus (baza - presiune - portpoanson)",
                   f"{len(su)} x M{M} x {L_up} ISO 4762, filetate in portpoanson; stifturi {len(du)} x Ø{fnum(dw)} x {Ld_up}")]
    # ordinea placilor de jos in sus (pentru sectiune / fisa)
    order = ["bi", "pm", "ds", "pt", "rg", "pg", "m", "pp", "pr", "bs"]
    plates.sort(key=lambda q: order.index(q["key"]) if q["key"] in order else 99)
    ret_txt = "; ".join(f"{pu['op']['id']}: M{pu['M']}" if pu["M"] else f"{pu['op']['id']}: presat"
                        for pu in punches)
    Cmin = PENETR + s + 1.0
    Cmax = (PENETR + Hr + Hg - 3.0) if not comb else None
    con = dict(plates=plates, punches=punches, cols=cols, Dc=Dc, Db=Db, BX=BX, BY=BY, Hb=Hb, Hp=Hp, Hpr=Hpr,
                Hr=(Z["rg"][1] - Z["rg"][0]) if "rg" in Z else 0.0, Z=Z, Hinch=Hinch, Lp=Lp, Lcol=Lcol, h=h,
                alfa=al, widen=widen, M=M, screws=screws, ret_txt=ret_txt, Cmin=Cmin, Cmax=Cmax, warn=warn,
                arr=arr, slug=slug_pi, Hrel=Z["pm"][1] if comb else Hd)
    con["ysec"] = _sec_y(con)
    return con


# ---------------------------------------------------------------- desenele placilor
def _con_layers(doc):
    for name, col, lt in (("DEGAJARE", 6, "DASHED"), ("ASCUNS", 8, "DASHED"), ("BRIDE", 8, "DASHED"),
                          ("GAURI", 5, None), ("FILET", 3, None), ("LAMAJ", 5, None), ("HASURA", 8, None),
                          ("SECTIUNE", 7, None), ("SURUBURI", 3, None), ("COLOANE", 4, None)):
        if name not in doc.layers:
            doc.layers.add(name, color=col)


def _seg_lt(msp, segs, layer, lt=None):
    n0 = len(msp)
    _add_segs(msp, segs, layer)
    if lt:
        for e_ in list(msp)[n0:]:
            e_.dxf.linetype = lt


def _feat_draw(msp, f):
    x, y = f["x"], f["y"]
    lt = {"linetype": "DASHED"} if f["hidden"] else {}
    k = f["kind"]
    if k == "tap":
        msp.add_circle((x, y), f["d"] / 2, dxfattribs={"layer": "GAURI", **lt})
        msp.add_arc((x, y), f["D"] / 2, 0, 270, dxfattribs={"layer": "FILET", **lt})
    elif k == "cb":
        msp.add_circle((x, y), f["d"] / 2, dxfattribs={"layer": "GAURI"})
        msp.add_circle((x, y), f["D"] / 2, dxfattribs={"layer": "LAMAJ", **lt})
    elif k == "mark":
        msp.add_circle((x, y), f["d"] / 2, dxfattribs={"layer": "ASCUNS", "linetype": "DASHED"})
    else:
        msp.add_circle((x, y), f["d"] / 2, dxfattribs={"layer": "COLOANE" if k in ("col", "bush") else "GAURI", **lt})
        if k == "dowel":
            r = f["d"] / 2 + 1.5
            msp.add_line((x - r, y), (x + r, y), dxfattribs={"layer": "AXE"})
            msp.add_line((x, y - r), (x, y + r), dxfattribs={"layer": "AXE"})


def plate_doc(pl, res, con):
    """DXF-ul unei placi: conturul, deschiderile, gaurile (cu litere) + tabelul cu pozitiile (fata de axa presei)."""
    doc = _new_doc()
    _con_layers(doc)
    msp = doc.modelspace()
    for sg in pl["outlines"]:
        _seg_lt(msp, sg, "PLACA")
    for sg, layer, lt in pl["items"]:
        _seg_lt(msp, sg, layer, lt)
    groups = {}
    for f in pl["feats"]:
        groups.setdefault(f["label"], []).append(f)
    x0, y0, x1, y1 = (min(segs_bbox(sg)[i] for sg in pl["outlines"]) if i < 2 else
                      max(segs_bbox(sg)[i] for sg in pl["outlines"]) for i in range(4))
    th = max(2.0, min(3.5, (x1 - x0) / 70))
    for gi, (lab, fs) in enumerate(groups.items()):
        L_ = chr(65 + gi)
        for i, f in enumerate(fs):
            _feat_draw(msp, f)
            _text(msp, f"{L_}{i + 1}", f["x"] + f["d"] / 2 + 0.6, f["y"] + 0.6, th * 0.6)
    msp.add_line((-6, 0), (6, 0), dxfattribs={"layer": "AXE"})
    msp.add_line((0, -6), (0, 6), dxfattribs={"layer": "AXE"})
    _text(msp, "axa presei", 1.5, 1.5, th * 0.6)
    _dim(msp, (x0, y0), (x1, y0), ((x0 + x1) / 2, y0 - 12))
    _dim(msp, (x1, y0), (x1, y1), (x1 + 12, (y0 + y1) / 2), angle=90)
    _text(msp, f"{pl['title']}   {fnum(x1 - x0)} x {fnum(y1 - y0)} x {fnum(pl['H'])} mm   material {pl['mat']}",
          x0, y1 + 8 + 2 * th, th * 1.2)
    yy = y0 - 22
    for n_ in pl["notes"]:
        _text(msp, n_, x0, yy, th * 0.8)
        yy -= th * 1.6
    yy -= th * 0.6
    for gi, (lab, fs) in enumerate(groups.items()):
        L_ = chr(65 + gi)
        _text(msp, f"{L_}: {len(fs)} x {lab}", x0, yy, th * 0.8)
        yy -= th * 1.4
        pos = [f"{L_}{i + 1} ({fnum(f['x'])}; {fnum(f['y'])})" for i, f in enumerate(fs)]
        for k in range(0, len(pos), 4):
            _text(msp, "     " + "   ".join(pos[k:k + 4]), x0, yy, th * 0.7)
            yy -= th * 1.3
    if pl["key"] in ("pt", "pm"):
        Hr_ = con.get("Hrel") or res["Hd"]
        S_ = max(2.0, min(4.0, math.floor(2 * (y1 - y0) / Hr_) / 2))
        _relief_detail(msp, x1 + 40, y1 - 15 - S_ * Hr_, con, res, S=S_)
    if pl["key"] == "pt" and con.get("ysec") is not None:
        ys = con["ysec"]
        msp.add_line((x0 - 8, ys), (x1 + 3, ys), dxfattribs={"layer": "AXE", "linetype": "DASHDOT"})
        _text(msp, "A", x0 - 12, ys + 1, th * 1.2)
        _text(msp, "A", x1 + 3.5, ys + 1, th * 1.2)
    return doc


def _relief_detail(msp, x0, y0, con, res, S=4.0):
    """Detaliul degajarii (scara S:1, unghiul desenat exagerat): latimea h dreapta, apoi conul alfa."""
    Hd = con.get("Hrel") or res["Hd"]
    h, al = con["h"], con["alfa"]
    ad = max(al, 6.0)
    H = Hd * S
    w = 18.0
    xe = x0 + 22                                 # muchia taietoare (deschiderea la stanga ei)
    top, bot = y0 + H, y0
    xl = xe + (Hd - h) * S * math.tan(math.radians(ad))
    pts = [(xe, top), (x0 + 22 + w + 25, top), (x0 + 22 + w + 25, bot), (xl, bot), (xe, top - h * S)]
    for a_, b_ in zip(pts, pts[1:] + pts[:1]):
        msp.add_line(a_, b_, dxfattribs={"layer": "SECTIUNE"})
    hp = msp.add_hatch(color=8, dxfattribs={"layer": "HASURA"})
    hp.set_pattern_fill("ANSI31", scale=1.2)
    hp.paths.add_polyline_path(pts, is_closed=True)
    msp.add_line((xe, top - h * S), (xe, bot), dxfattribs={"layer": "AXE", "linetype": "DASHED"})
    _text(msp, f"DETALIU DEGAJARE (scara {fnum(S, 0)}:1, unghi desenat exagerat)", x0, top + 8, 3.0)
    xr = x0 + 22 + w + 25 + 4
    msp.add_line((xe, top - h * S), (xr - 1, top - h * S), dxfattribs={"layer": "TEXT"})
    _text(msp, f"h = {fnum(h)} mm (latime de taiere, dreapta)", xr, top - h * S / 2 - 1, 2.5)
    _text(msp, f"alfa = {fnum(al, 2)} grade (con pana la fata de jos)", xr, bot + (H - h * S) / 2, 2.5)
    _text(msp, f"la fata de jos: +{fnum(con['widen'], 2)} mm pe parte", x0, bot - 6, 2.5)
    _text(msp, "muchia taietoare", xe - 20, top + 2.5, 2.2)


# ---------------------------------------------------------------- sectiunea de ansamblu
def _cut_x(geom, y):
    """Intervalele (xa, xb) in care dreapta y = const taie geometria."""
    from shapely.geometry import LineString
    if geom is None or geom.is_empty:
        return []
    I = geom.intersection(LineString([(-1e5, y), (1e5, y)]))
    out = []
    for g in getattr(I, "geoms", [I]):
        if not g.is_empty and g.geom_type == "LineString":
            xs = [c_[0] for c_ in g.coords]
            out.append((min(xs), max(xs)))
    return sorted(out)


def _sec_y(con):
    """Linia sectiunii A-A: cea care taie cele mai multe poansoane (la egalitate, cea mai apropiata de axa)."""
    polys = [pu["poly"] for pu in con["punches"]]
    pm = [pl for pl in con["plates"] if pl["key"] == "pm"]
    if pm:
        polys.append(pm[0]["sec"]["outline"])
    y0 = min(P.bounds[1] for P in polys)
    y1 = max(P.bounds[3] for P in polys)
    best, key = 0.0, None
    for y in np.arange(y0 + 0.5, y1, 0.5):
        k = (sum(1 for P in polys if _cut_x(P, y)), -abs(y))
        if key is None or k > key:
            best, key = float(y), k
    return _r05(best)


def _hatch_rect(msp, x0, x1, z0, z1, ang=0.0, scale=1.5, color=8):
    if x1 - x0 < 1e-6 or z1 - z0 < 1e-6:
        return
    pts = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    for a_, b_ in zip(pts, pts[1:] + pts[:1]):
        msp.add_line(a_, b_, dxfattribs={"layer": "SECTIUNE"})
    hp = msp.add_hatch(color=color, dxfattribs={"layer": "HASURA"})
    hp.set_pattern_fill("ANSI31", scale=scale, angle=ang)
    hp.paths.add_polyline_path(pts, is_closed=True)


def section_doc(res, con):
    """Sectiunea de ansamblu A-A (plan vertical prin y = ysec), stanta inchisa (punctul mort inferior).
    Coloanele si cate un surub de fiecare fel sunt rabatute in planul sectiunii."""
    from shapely.geometry import box
    doc = _new_doc()
    _con_layers(doc)
    msp = doc.modelspace()
    y = con["ysec"]
    ang = 0.0
    BX = con["BX"]
    lab = []
    for pl in con["plates"]:
        if pl["key"] == "ej":
            continue
        z0, z1 = pl["z"]
        if pl.get("sec") and pl["sec"].get("outline") is not None:
            shape = pl["sec"]["outline"]
        else:
            Xh = pl["X"] if pl["X"] is not None else res["PLx"] / 2
            Yh = pl["Y"] if pl["Y"] is not None else res["PLy"] / 2
            shape = box(-Xh, -Yh, Xh, Yh)
        holes = (pl.get("sec") or {}).get("holes")
        if holes is not None and not holes.is_empty:
            shape = shape.difference(holes)
        for xa, xb in _cut_x(shape, y):
            _hatch_rect(msp, xa, xb, z0, z1, ang)
        ang = 90.0 - ang
        lab.append((pl["title"].split(" (")[0], (z0 + z1) / 2))
    # aruncatorul (combinata): corp in matrita + guler
    if res.get("comb"):
        ej = [pl for pl in con["plates"] if pl["key"] == "ej"][0]
        zm0, zm1 = con["Z"]["m"]
        body = segs_poly(ej["outlines"][0])
        colr = segs_poly(ej["outlines"][1])
        holes = _union([segs_poly(sg) for sg, _, _ in ej["items"]])
        for xa, xb in _cut_x(body.difference(holes), y):
            _hatch_rect(msp, xa, xb, zm0 + 1.5, zm1, 45.0, 0.8, 9)
        for xa, xb in _cut_x(colr.difference(holes), y):
            _hatch_rect(msp, xa, xb, zm1, zm1 + 6.0, 45.0, 0.8, 9)
        lab.append(("ARUNCATOR", zm1 - 3))
    # poansoanele (drepte), varful la punctul mort inferior
    zpp1 = con["Z"]["pp"][1]
    for pu in con["punches"]:
        for xa, xb in _cut_x(pu["poly"], y):
            _hatch_rect(msp, xa, xb, zpp1 - con["Lp"], zpp1, 0.0, 0.6, 3)
    if res.get("comb"):
        pmz = con["Z"]["pm"]
        s = res["prm"]["s"]
        pm = [q for q in con["plates"] if q["key"] == "pm"][0]
        for xa, xb in _cut_x(pm["sec"]["outline"].difference(pm["sec"]["holes"]), y):
            msp.add_lwpolyline([(xa, pmz[1]), (xb, pmz[1]), (xb, pmz[1] + s), (xa, pmz[1] + s)], close=True,
                               dxfattribs={"layer": "BANDA"})
        zf = con["Z"]["m"][0]
        msp.add_line((-BX - 25, zf - s), (BX + 25, zf - s), dxfattribs={"layer": "BANDA"})
        _text(msp, "banda / semifabricat (piesa decupata ramane in matrita)", -BX - 25, zf - s - 4, 2.2)
    else:
        zs = con["Z"]["pt"][1]
        s = res["prm"]["s"]
        msp.add_line((-BX - 25, zs + s), (BX + 25, zs + s), dxfattribs={"layer": "BANDA"})
        _text(msp, "banda", -BX - 25, zs + s + 1, 2.2)
    # coloanele si bucsele (rabatute)
    zb0 = con["Z"]["bs"][0]
    zb1 = con["Z"]["bs"][1]
    for c_ in con["cols"]:
        x = c_["x"]
        msp.add_lwpolyline([(x - c_["d"] / 2, -con["Hb"]), (x + c_["d"] / 2, -con["Hb"]),
                            (x + c_["d"] / 2, -con["Hb"] + c_["L"]), (x - c_["d"] / 2, -con["Hb"] + c_["L"])],
                           close=True, dxfattribs={"layer": "COLOANE"})
        _hatch_rect(msp, x - c_["D"] / 2, x - c_["d"] / 2, zb0, zb1, 45.0, 0.6, 4)
        _hatch_rect(msp, x + c_["d"] / 2, x + c_["D"] / 2, zb0, zb1, 45.0, 0.6, 4)
    # cate un surub de prindere (rabatut): capul in lamaj
    M = con["M"]
    _, dcb, kcb, _ = SCREWS[M]
    Z = con["Z"]
    if res.get("comb"):
        runs = [("bs", Z["bs"][1], Z["m"][1] - 1.5 * M)]
    else:
        runs = [("bs", Z["bs"][1], Z["pp"][1] - min(1.5 * M, con["Hp"] - 2)), ("pg", Z["pg"][1], -1.5 * M)]
    for key_top, zt, zb in runs:
        pl = [q for q in con["plates"] if q["key"] == key_top][0]
        cb = [f for f in pl["feats"] if f["kind"] == "cb" and f"surub M{M} x" in f["label"]]
        if not cb:
            continue
        x = cb[0]["x"]
        msp.add_lwpolyline([(x - dcb / 2 + 1, zt - kcb + 0.5), (x + dcb / 2 - 1, zt - kcb + 0.5),
                            (x + dcb / 2 - 1, zt - 0.5), (x - dcb / 2 + 1, zt - 0.5)], close=True,
                           dxfattribs={"layer": "SURUBURI"})
        msp.add_lwpolyline([(x - M / 2, zb), (x + M / 2, zb), (x + M / 2, zt - kcb + 0.5), (x - M / 2, zt - kcb + 0.5)],
                           close=True, dxfattribs={"layer": "SURUBURI"})
    # etichete, cota inaltimii inchise
    xl = BX + 12
    for t_, z in lab:
        msp.add_line((BX - 4, z), (xl - 1, z), dxfattribs={"layer": "TEXT"})
        _text(msp, t_, xl, z - 1.2, 2.6)
    zt = con["Z"]["bs"][1]
    _dim(msp, (-BX, -con["Hb"]), (-BX, zt), (-BX - 14, zt / 2), angle=90)
    _text(msp, f"SECTIUNEA A-A (y = {fnum(y)} fata de axa presei) - stanta inchisa, punctul mort inferior; coloanele "
               "si suruburile rabatute in planul sectiunii", -BX, zt + 12, 3.2)
    lines = [f"inaltimea inchisa {fnum(con['Hinch'])} mm; poansoane drepte L = {fnum(con['Lp'])} mm; coloane "
             f"Ø{fnum(con['Dc'])} x {fnum(con['Lcol'])}",
             f"degajare in placa {'(gaurile poansonului-matrita)' if res.get('comb') else 'taietoare'}: h = "
             f"{fnum(con['h'])} mm, alfa = {fnum(con['alfa'], 2)} grade (vezi detaliul)"]
    if con["Cmax"]:
        lines.append(f"cursa presei: minim {fnum(con['Cmin'])} mm (banda libera), maxim {fnum(con['Cmax'])} mm "
                     "(poansoanele raman ghidate in placa de ghidare)")
    for i, t_ in enumerate(lines):
        _text(msp, t_, -BX, -con["Hb"] - 12 - 5 * i, 2.8)
    _relief_detail(msp, BX + 70, -con["Hb"], con, res, S=3.0)
    return doc


def doc_png(doc, path, w_in=10.0, dpi=130):
    """Desen DXF -> PNG (fond alb), pentru fisa PDF / manual."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from ezdxf.addons.drawing import RenderContext, Frontend
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy
    from ezdxf import bbox
    ext = bbox.extents(doc.modelspace(), fast=True)
    r = (ext.size.y / ext.size.x) if ext.has_data and ext.size.x > 0 else 0.6
    fig = Figure(figsize=(w_in, max(2.0, w_in * r)))
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(doc.modelspace(), finalize=True)
    fig.savefig(path, dpi=dpi, facecolor="white")
    return path



# ============================================================ fisa PDF
def stop_text(res):
    """Cine opreste avansul benzii."""
    if res.get("blank"):
        return "semifabricatul se aseaza pe 3 stifturi (nu avanseaza)"
    if res["kw"]:
        return (f"treapta din rigla de spate, la capatul de iesire al cutitului de pas (X = +p/2 = {fnum(res['p'] / 2)} "
                "fata de axa pasului 1): dupa fiecare cursa umarul taiat de cutit avanseaza un pas si se opreste in ea; "
                "la pornire capatul benzii se opreste tot acolo. Pilotii fac centrarea fina." if res["pilots"] else
                f"treapta din rigla de spate, la capatul de iesire al cutitului de pas (X = +p/2 = {fnum(res['p'] / 2)}); "
                "la pornire capatul benzii se opreste tot acolo")
    return ("NU exista opritor in stanta: pasul il da alimentatorul presei (avans p la fiecare cursa)" +
            ("; pilotii fac centrarea fina" if res["pilots"] else ""))


def report_rows(res):
    """Tabelele fisei (folosite si in fereastra): lista (titlu, [randuri])."""
    prm, s = res["prm"], res["prm"]["s"]
    pc = res["piece"]
    x0, y0, x1, y1 = segs_bbox(pc["outer"])
    T = []
    comb = res.get("comb")
    T.append(("Date de intrare", [
        ("Tipul stantei", ("COMBINATA - un singur post (perforare + decupare la aceeasi cursa); " +
                           ("presa manuala: semifabricat individual, piesa scoasa manual" if res.get("blank") else
                            "presa automata cu banda (ex. Mossini 300 / 500)")) if comb else
         f"progresiva - {res['nst']} posturi" + (" (cerute)" if res.get("posturi") else " (calculate)")),
        ("Material", prm["mat"]),
        ("Rezistenta la forfecare tau_f", fnum(prm["tau"], 1) + " N/mm2"),
        ("Grosime s", fnum(s, 3) + " mm"),
        ("Piesa: gabarit", f"{fnum(x1 - x0)} x {fnum(y1 - y0)} mm, {len(pc['holes'])} gauri"),
        ("Piesa: arie neta", fnum(pc["area"]) + " mm2")]))
    T.append(("Jocul la taiere", [
        ("Formula", "z = 0,01 x c x s x sqrt(tau_f)   (joc bilateral)"),
        ("Coeficient c", fnum(prm["c"], 2)),
        ("Joc bilateral z", fnum(res["z"], 3) + f" mm  ({fnum(100 * res['z'] / s, 1)}% din s)"),
        ("Joc pe parte j", fnum(res["j"], 3) + " mm"),
        ("Decupare", "matrita (sus) = cota piesei; poansonul-matrita (jos) = piesa - j pe parte" if comb else
         "placa taietoare = cota piesei; poansonul = piesa - j pe parte"),
        ("Perforare", "poansonul (sus) = cota gaurii; gaura din poansonul-matrita = gaura + j pe parte" if comb else
         "poansonul = cota gaurii; placa taietoare = gaura + j pe parte")]))
    rows = []
    for o in res["ops"]:
        if o["kind"] == "perf" and is_circle(o["cut"]):
            d = 2 * is_circle(o["cut"])[1]
            dims = (f"poanson Ø{fnum(d, 3)} / " + ("in poanson-matrita" if comb else "placa") +
                    f" Ø{fnum(d + res['z'], 3)}")
        elif o["kind"] == "dec":
            dims = (f"matrita = piesa / poanson-matrita = piesa - {fnum(res['j'], 3)}" if comb else
                    f"placa = piesa / poanson = piesa - {fnum(res['j'], 3)}")
        elif o["kind"] == "cutit":
            dims = f"poanson {fnum(res['p'])} x {fnum(res['kw'] + 2)} / placa + {fnum(res['j'], 3)}"
        else:
            dims = f"poanson = gaura / placa = gaura + {fnum(res['j'], 3)}"
        rows.append((f"{o['id']} {o['name']}", f"pas {o['step']}; {o['desc']}; L = {fnum(o['L'])} mm; "
                                               f"F = {fnum(o['F'] / 1000, 2)} kN; {dims}"))
    T.append(("Operatii (pas, contur, lungime taiata, forta, cote)", rows))
    T.append(("Forte", [
        ("Forta de taiere F = L x s x tau_f", fnum(res["F"] / 1000, 2) + " kN"),
        ("Forta de extragere Fe = ke x F", f"{fnum(res['Fe'] / 1000, 2)} kN  (ke = {fnum(prm['ke'], 3)})"),
    ] + ([("Forta aruncatorului Fa = ke x F decupare", f"{fnum(res['Fa'] / 1000, 2)} kN - " + (
        "aruncator ELASTIC (arcuri / cauciuc): se comprima la taiere, se aduna la forta presei" if res["Fa_in"] else
        "aruncator RIGID: tijele de ejectie ale presei il lovesc la revenire, nu se aduna la forta de taiere"))]
          if comb else []) + [
        ("Forta totala F + Fe" + (" + Fa" if res["Fa_in"] else ""), fnum((res["F"] + res["Fe"] + res["Fa_in"]) / 1000, 2) + " kN"),
        (f"Presa recomandata {fnum(PRESS_K, 1)} x (F + Fe" + (" + Fa)" if res["Fa_in"] else ")"),
         f"{fnum(res['Fpresa'] / 1000, 1)} kN  (~{fnum(res['Fpresa'] / 9806.65, 1)} tf)")]))
    if res.get("blank"):
        T.append(("Semifabricat (presa manuala)", [
            ("Orientarea piesei", fnum(res["ang"]) + " grade" + (" (cel mai mic semifabricat)" if prm["ang"] is None else "")),
            ("Semifabricat", f"{fnum(res['p'])} x {fnum(res['B'])} mm (gabaritul piesei + b = {fnum(res['b'])} mm "
                             "de jur imprejur, rotunjit la 1 mm)"),
            ("Folosirea materialului", fnum(100 * res["eta"], 1) + " %"),
            ("Material pe piesa", f"{fnum(res['mass'] * 1000, 1)} kg / 1000 piese"),
            ("Asezare", "3 stifturi Ø6: doua pe latura lunga, unul pe latura scurta (pe planul semifabricatului)"),
            ("Ciclu", "se pune semifabricatul pe stifturi, o cursa, piesa se scoate manual din matrita (aruncatorul "
                      "elastic o impinge afara la revenire), rama de deseu se scoate")]))
    else:
        T.append(("Banda", [
        ("Orientarea piesei", fnum(res["ang"]) + " grade" + (" (aleasa automat)" if prm["ang"] is None else "")),
        ("Punte intre piese a / laterala b", f"{fnum(res['a'])} / {fnum(res['b'])} mm"),
        ("Pasul p", fnum(res["p"]) + " mm"),
        ("Latimea benzii B", fnum(res["B"]) + " mm" + (f" (cu cutit de pas {fnum(res['kw'])} mm)" if res["kw"] else "")),
        ("Folosirea materialului", fnum(100 * res["eta"], 1) + " %"),
        ("Banda pe piesa", f"{fnum(res['p'] * res['B'], 1)} mm2;  {fnum(res['mass'] * 1000, 1)} kg / 1000 piese"),
        ("Numar de pasi", str(res["nst"]) + (f" (pas gol: {', '.join(map(str, res['empty']))})" if res["empty"] else "")),
        ("Piloti", "; ".join(f"Ø{fnum(pl['d'], 3)} in gaura Ø{fnum(pl['hole'], 3)} ({pl['op']})"
                             for pl in res["pilots"]) or "-"),
        ("Cutit de pas", f"latime {fnum(res['kw'])} mm, pasul 1" if res["kw"] else "-"),
        ("Oprirea benzii", stop_text(res))] + ([("Evacuarea piesei", "piesa taiata ramane sus in matrita; la revenire tijele de "
                                   "ejectie ale presei lovesc aruncatorul si piesa cade pe banda transportoare")]
                                 if comb else [])))
    if comb:
        T.append(("Centrul de presiune si piesele active", [
            ("Centrul de presiune (axa presei)", f"X = {fnum(res['cp'][0])}, Y = {fnum(res['cp'][1])} mm "
                                                  "(fata de axa postului si marginea benzii)"),
            ("Matrita (sus)", f"{fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hd'])} mm, deschiderea = piesa "
                              "(H = cbrt(0,1 F), centrata pe axa presei)"),
            ("Margine minima deschidere - margine placa", fnum(res["m"]) + " mm (1,5 H, minim 20)"),
            ("Poanson-matrita (jos)", "exterior = piesa - j; gaurile = gaura + j (deseurile cad prin ele)"),
            ("Perete minim in poansonul-matrita", fnum(res["dmin"]) + " mm (intre gauri si pana la exterior)"),
            ("Aruncator (sus, in matrita)", f"exterior = piesa - {fnum(EJECT_GAP, 2)} mm; gaurile = cota "
                                            "poansoanelor de perforare (le ghideaza)"),
            ("Desprinzator (jos)", "elastic, in jurul poansonului-matrita: scoate banda de pe el"),
            ("Efort maxim in poansoane", fnum(max(o["sigma"] for o in res["ops"]), 0) +
             f" N/mm2 (admisibil {fnum(SIGMA_PUNCH, 0)})")]))
        return T + _con_rows(res)
    T.append(("Centrul de presiune si placile", [
        ("Centrul de presiune (axa presei)", f"X = {fnum(res['cp'][0])}, Y = {fnum(res['cp'][1])} mm "
                                              "(fata de axa pasului 1 si marginea benzii)"),
        ("Placa taietoare", f"{fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hd'])} mm "
                            "(H = cbrt(0,1 F), centrata pe axa presei)"),
        ("Margine minima deschidere - margine placa", fnum(res["m"]) + " mm (1,5 H, minim 20)"),
        ("Perete minim intre deschideri", fnum(res["dmin"]) + " mm"),
        ("Placa de ghidare", f"{fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hg'])} mm"),
        ("Efort maxim in poansoane", fnum(max(o["sigma"] for o in res["ops"]), 0) +
         f" N/mm2 (admisibil {fnum(SIGMA_PUNCH, 0)})")]))
    return T + _con_rows(res)


def _con_rows(res):
    """Tabelele constructiei (placi, prinderi, coloane, degajare, inaltimi)."""
    con = res.get("con")
    if not con:
        return []
    rows = [("Prinderea pe presa", "cu bride pe placile de baza (fara cep); axa presei = centrul de presiune = 0,0 "
                                   "pe toate placile"),
            ("Bloc de ghidare", f"{len(con['cols'])} coloane ({dict(COLOANE)[con['arr']]}): " +
             ", ".join(f"Ø{fnum(c_['d'])}" for c_ in con["cols"]) + f" x {fnum(con['Lcol'])} mm, bucse Ø{fnum(con['Db'])}"
             + (" (diametre diferite: se monteaza intr-un singur fel)" if con["arr"] != "4" else
                " (o coloana deplasata 5 mm: se monteaza intr-un singur fel)"))]
    for pl in reversed(con["plates"]):
        if pl["X"] is not None:
            dims = f"{fnum(2 * pl['X'])} x {fnum(2 * pl['Y'])} x {fnum(pl['H'])} mm"
        elif pl["key"] == "rg":
            dims = " si ".join(f"{fnum(q[2] - q[0])} x {fnum(q[3] - q[1])}" for q in map(segs_bbox, pl["outlines"])) +                    f" x {fnum(pl['H'])} mm"
        else:
            b_ = [segs_bbox(sg) for sg in pl["outlines"]]
            dims = (f"{fnum(max(q[2] for q in b_) - min(q[0] for q in b_))} x "
                    f"{fnum(max(q[3] for q in b_) - min(q[1] for q in b_))} x {fnum(pl['H'])} mm")
        rows.append((pl["title"].capitalize(), f"{dims}; {pl['mat']}; {len(pl['feats'])} gauri ({pl['file']})"))
    rows += con["screws"]
    rows += [("Degajare (numai in " + ("gaurile poansonului-matrita)" if res.get("comb") else "placa taietoare)"),
              f"latime de taiere h = {fnum(con['h'])} mm dreapta, apoi con {fnum(con['alfa'], 2)} grade: la fata de jos "
              f"deschiderea e mai mare cu {fnum(con['widen'], 2)} mm pe parte; gaurile de cadere din placa de baza "
              f"= deschiderea + {fnum(con['widen'] + 1, 2)} mm pe parte"),
             ("Poansoane", f"drepte pe toata lungimea, L = {fnum(con['Lp'])} mm, {MATERIAL_PL['poanson']}; retinere "
                           f"cu surub de sus (prin placa de baza si placa de presiune): {con['ret_txt']}"),
             ("Inaltimea stantei inchise", fnum(con["Hinch"]) + " mm (punctul mort inferior)")]
    if con["Cmax"]:
        rows.append(("Cursa presei", f"minim {fnum(con['Cmin'])} mm (banda se elibereaza), maxim {fnum(con['Cmax'])} mm "
                                     "(poansoanele raman in placa de ghidare)"))
    return [("Constructia stantei", rows)]


def write_pdf(res, path, name, files=()):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, Image
    fn, fb = dm._register_fonts()
    st = ParagraphStyle("n", fontName=fn, fontSize=9, leading=11.5)
    sh = ParagraphStyle("h", fontName=fb, fontSize=11, leading=14, spaceBefore=6, spaceAfter=3,
                        textColor=colors.HexColor("#123c69"))
    stt = ParagraphStyle("t", fontName=fb, fontSize=15, leading=19)
    kind_ = "combinata (un post)" if res.get("comb") else "progresiva"
    out = [Paragraph(f"Fisa de calcul - stanta {kind_} de decupare: {name}", stt),
           Paragraph(datetime.date.today().strftime("%d.%m.%Y") + " - DXF Manager / Stanta", st), Spacer(1, 4 * mm)]
    for title, rows in report_rows(res):
        out.append(Paragraph(title, sh))
        data = [[Paragraph(a, st), Paragraph(b, st)] for a, b in rows]
        t = Table(data, colWidths=[62 * mm, 116 * mm])
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
                               ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef2f7")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        out.append(t)
    if res["errs"] or res["warn"]:
        out.append(Paragraph("Atentie", sh))
        for w in res["errs"] + res["warn"]:
            out.append(Paragraph("- " + w, st))
    folder = os.path.dirname(path)
    p1, p2 = os.path.join(folder, "_plan_banda.png"), os.path.join(folder, "_placa.png")
    plan_png(res, p1)
    die_png(res, p2)
    out.append(Paragraph("Planul benzii", sh))
    out.append(Image(p1, width=180 * mm, height=180 * mm * 3.6 / 10))
    from PIL import Image as PI
    con = res.get("con")
    imgs = [p1, p2]
    if con:
        p3, p4 = os.path.join(folder, "_sectiune.png"), os.path.join(folder, "_placa_det.png")
        doc_png(section_doc(res, con), p3)
        key = "pm" if res.get("comb") else "pt"
        doc_png(plate_doc([q for q in con["plates"] if q["key"] == key][0], res, con), p4)
        imgs += [p3, p4]
        for t_, f_ in (("Sectiunea de ansamblu A-A", p3),
                       ("Poansonul-matrita (gauri, degajare)" if res.get("comb") else
                        "Placa taietoare (gauri de prindere, degajare)", p4)):
            out.append(Paragraph(t_, sh))
            w, h = PI.open(f_).size
            hh = min(200 * mm, 180 * mm * h / w)
            out.append(Image(f_, width=hh * w / h, height=hh))
    else:
        out.append(Paragraph("Matrita si poansonul-matrita" if res.get("comb") else
                             "Placa taietoare (deschideri cu jocul inclus)", sh))
        w, h = PI.open(p2).size
        hh = min(120 * mm, 180 * mm * h / w)
        out.append(Image(p2, width=hh * w / h, height=hh))
    if files:
        out.append(Paragraph("Fisiere", sh))
        for f in files:
            out.append(Paragraph(os.path.basename(f), st))
    SimpleDocTemplate(path, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm,
                      bottomMargin=14 * mm, title="Fisa stanta " + name).build(out)
    for f in imgs:
        try:
            os.remove(f)
        except OSError:
            pass


def export_all(res, folder, name="piesa"):
    """Scrie in folder planul benzii / semifabricatul, fiecare placa (cu gaurile de prindere), poansoanele,
    sectiunea de ansamblu si fisa_calcul.pdf. -> lista fisierelor."""
    os.makedirs(folder, exist_ok=True)
    files = []
    con = res.get("con")
    parts = [("semifabricat.dxf" if res.get("blank") else "banda.dxf", _strip_doc(res))]
    if con:
        parts += [(pl["file"], plate_doc(pl, res, con)) for pl in reversed(con["plates"])]
        parts += [("poansoane.dxf", _punch_doc(res)), ("sectiune.dxf", section_doc(res, con))]
    elif res.get("comb"):
        parts += [("matrita.dxf", _plate_doc(res, "die")), ("poanson_matrita.dxf", _part_doc(res, "pm")),
                  ("aruncator.dxf", _part_doc(res, "ej")), ("poansoane.dxf", _punch_doc(res))]
    else:
        parts += [("placa_taietoare.dxf", _plate_doc(res, "die")), ("placa_ghidare.dxf", _plate_doc(res, "guide")),
                  ("poansoane.dxf", _punch_doc(res))]
    for fname, doc in parts:
        f = os.path.join(folder, fname)
        doc.saveas(f)
        files.append(f)
    pdf = os.path.join(folder, "fisa_calcul.pdf")
    write_pdf(res, pdf, name, files)
    return files + [pdf]


# ============================================================ fereastra
def _tk():
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog
    return tk, ttk, messagebox, filedialog


class DbChooser:
    """Alegerea unui desen din baza de desene (desene.db) -> calea fisierului sau None."""

    @staticmethod
    def ask(parent):
        tk, ttk, messagebox, _fd = _tk()
        import sqlite3
        if not os.path.exists(dm.DB_PATH):
            messagebox.showinfo("Stanta", "Baza de desene nu exista.", parent=parent)
            return None
        con = sqlite3.connect(dm.DB_PATH)
        rows = con.execute("SELECT cod, denumire, fisier FROM desene ORDER BY cod").fetchall()
        con.close()
        w = tk.Toplevel(parent)
        w.title("Desen din baza")
        w.transient(parent)
        q = tk.StringVar()
        ttk.Entry(w, textvariable=q).pack(fill="x", padx=6, pady=4)
        tv = ttk.Treeview(w, columns=("c", "d"), show="headings", height=16)
        tv.heading("c", text="Cod")
        tv.heading("d", text="Denumire")
        tv.column("c", width=140)
        tv.column("d", width=320)
        tv.pack(fill="both", expand=True, padx=6)
        out = {}

        def fill(*_):
            tv.delete(*tv.get_children())
            t = q.get().lower()
            for r in rows:
                if t in (r[0] + " " + r[1]).lower():
                    tv.insert("", "end", iid=r[2], values=(r[0], r[1]))

        def ok(*_):
            s = tv.selection()
            if s:
                out["f"] = os.path.join(dm.STORE, s[0])
            w.destroy()
        q.trace_add("write", fill)
        fill()
        tv.bind("<Double-1>", ok)
        ttk.Button(w, text="Alege", command=ok).pack(pady=4)
        w.grab_set()
        parent.wait_window(w)
        return out.get("f")


class StantaWindow:
    """Fereastra Stanta (Toplevel). app = DXF Manager (sau None cand programul ruleaza separat)."""

    def __init__(self, master, app=None, piece=None, name="piesa"):
        tk, ttk, messagebox, filedialog = _tk()
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        self.tk_, self.mb, self.fd = tk, messagebox, filedialog
        self.app = app
        self.win = w = tk.Toplevel(master)
        w.title("Stanta progresiva - decupare plana (max 6 pasi)")
        w.geometry("1280x800")
        self.piece, self.name, self.res, self.manual = piece, name, None, None
        pr = params_default()
        self.v = {
            "mat": tk.StringVar(value=pr["mat"]), "tau": tk.StringVar(value=fnum(pr["tau"])),
            "s": tk.StringVar(value=fnum(pr["s"])), "c": tk.StringVar(value=fnum(pr["c"])),
            "ke": tk.StringVar(value=fnum(pr["ke"], 3)), "a": tk.StringVar(value="auto"),
            "b": tk.StringVar(value="auto"), "ang": tk.StringVar(value="auto"),
            "knife": tk.BooleanVar(value=True), "kw": tk.StringVar(value="auto"),
            "pilots": tk.BooleanVar(value=True), "dmin": tk.StringVar(value="auto"),
            "posturi": tk.StringVar(value="auto"), "presa": tk.StringVar(value=PRESE[0]),
            "Fnom": tk.StringVar(value=""), "coloane": tk.StringVar(value=COLOANE[0][1]),
            "h": tk.StringVar(value="auto"), "alfa": tk.StringVar(value="auto")}
        left = ttk.Frame(w, padding=6)
        left.pack(side="left", fill="y")
        right = ttk.Frame(w, padding=(0, 6, 6, 6))
        right.pack(side="left", fill="both", expand=True)
        # ---- piesa
        g = ttk.LabelFrame(left, text="1. Piesa", padding=4)
        g.pack(fill="x")
        self.lbl_piece = ttk.Label(g, text="-", wraplength=300, justify="left")
        self.lbl_piece.pack(anchor="w")
        bf = ttk.Frame(g)
        bf.pack(fill="x", pady=(3, 0))
        if app is not None:
            ttk.Button(bf, text="Din desenul curent", command=self.from_app).pack(side="left")
        ttk.Button(bf, text="Fisier DXF...", command=self.from_file).pack(side="left", padx=3)
        ttk.Button(bf, text="Din baza...", command=self.from_db).pack(side="left")
        # ---- material
        g = ttk.LabelFrame(left, text="2. Material si grosime", padding=4)
        g.pack(fill="x", pady=4)
        self.cb_mat = ttk.Combobox(g, textvariable=self.v["mat"], width=38, state="readonly",
                                   values=[m[0] for m in MATERIALE] + [ALT_MATERIAL])
        self.cb_mat.grid(row=0, column=0, columnspan=2, sticky="we")
        self.cb_mat.bind("<<ComboboxSelected>>", self.on_mat)
        self.e_tau = self._row(g, 1, "tau_f [N/mm2]", "tau")
        self.e_tau.configure(state="readonly")
        self._row(g, 2, "Grosime s [mm]", "s")
        self._row(g, 3, "Coeficient joc c (1 - 1,5)", "c")
        self._row(g, 4, "Extragere ke (0,02 - 0,12)", "ke")
        # ---- banda
        g = ttk.LabelFrame(left, text="3. Banda (auto = calculat)", padding=4)
        g.pack(fill="x")
        self._row(g, 0, "Punte intre piese a [mm]", "a")
        self._row(g, 1, "Punte laterala b [mm]", "b")
        self._row(g, 2, "Unghi piesa [grade]", "ang")
        ttk.Checkbutton(g, text="Cutit de pas, latime [mm]", variable=self.v["knife"]).grid(row=3, column=0, sticky="w")
        ttk.Entry(g, textvariable=self.v["kw"], width=9).grid(row=3, column=1, sticky="w")
        ttk.Checkbutton(g, text="Piloti in gaurile perforate", variable=self.v["pilots"]).grid(row=4, column=0, columnspan=2, sticky="w")
        self._row(g, 5, "Perete minim in placa [mm]", "dmin")
        ttk.Label(g, text="Numar de posturi (1 = combinata)").grid(row=6, column=0, sticky="w")
        cb_ = ttk.Combobox(g, textvariable=self.v["posturi"], width=7, state="readonly",
                           values=["auto"] + [str(k) for k in range(1, MAX_STEPS + 1)])
        cb_.grid(row=6, column=1, sticky="w", padx=3, pady=1)
        ttk.Label(g, text="Presa (pentru 1 post)").grid(row=7, column=0, sticky="w")
        cp_ = ttk.Combobox(g, textvariable=self.v["presa"], width=24, state="readonly", values=PRESE)
        cp_.grid(row=8, column=0, columnspan=2, sticky="we", pady=1)
        cp_.bind("<<ComboboxSelected>>", lambda e: self.apply())
        self._row(g, 9, "Forta nominala presa [kN]", "Fnom")
        cb_.bind("<<ComboboxSelected>>", lambda e: (setattr(self, "manual", None), self.apply()))
        # ---- constructie
        g = ttk.LabelFrame(left, text="4. Constructie (prindere cu bride)", padding=4)
        g.pack(fill="x", pady=(4, 0))
        ttk.Label(g, text="Coloane").grid(row=0, column=0, sticky="w")
        cc_ = ttk.Combobox(g, textvariable=self.v["coloane"], width=22, state="readonly", values=[c[1] for c in COLOANE])
        cc_.grid(row=0, column=1, sticky="w", padx=3, pady=1)
        cc_.bind("<<ComboboxSelected>>", lambda e: self.apply())
        self._row(g, 1, "Latime de taiere h [mm]", "h")
        self._row(g, 2, "Unghi degajare alfa [grade]", "alfa")
        bf = ttk.Frame(left)
        bf.pack(fill="x", pady=6)
        ttk.Button(bf, text="Calculeaza", command=self.apply).pack(side="left")
        ttk.Button(bf, text="Export DXF + PDF...", command=self.export).pack(side="left", padx=4)
        ttk.Button(bf, text="Simulare", command=self.open_sim).pack(side="left", padx=(0, 4))
        ttk.Button(bf, text="Manual", command=self.open_manual).pack(side="left")
        # ---- rezultate (text)
        self.txt = tk.Text(left, width=46, height=18, wrap="word", font=("Segoe UI", 9))
        self.txt.pack(fill="both", expand=True)
        self.txt.tag_configure("h", font=("Segoe UI", 9, "bold"), foreground="#123c69")
        self.txt.tag_configure("w", foreground="#b00000")
        # ---- dreapta: planul benzii + operatiile
        self.fig = Figure(figsize=(8, 3.6), facecolor="white")
        self.ax = self.fig.add_axes([0.01, 0.02, 0.98, 0.9])
        self.ax.axis("off")
        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        g = ttk.LabelFrame(right, text="5. Operatii pe pasi (alegeti un rand si mutati-l cu butoanele)", padding=4)
        g.pack(fill="x")
        cols = ("op", "contur", "L", "F", "pas")
        self.tv = ttk.Treeview(g, columns=cols, show="headings", height=7)
        for c_, t_, w_ in zip(cols, ("Operatie", "Contur", "Lungime [mm]", "Forta [kN]", "Pas"),
                              (200, 200, 110, 110, 60)):
            self.tv.heading(c_, text=t_)
            self.tv.column(c_, width=w_, anchor="w" if c_ in ("op", "contur") else "e")
        self.tv.pack(side="left", fill="x", expand=True)
        bf = ttk.Frame(g)
        bf.pack(side="left", padx=6)
        ttk.Button(bf, text="◀ Pas - 1", command=lambda: self.move(-1)).pack(fill="x")
        ttk.Button(bf, text="Pas + 1 ▶", command=lambda: self.move(1)).pack(fill="x", pady=3)
        ttk.Button(bf, text="Repartizare automata", command=self.auto).pack(fill="x")
        w.protocol("WM_DELETE_WINDOW", self.close)
        if self.piece is None and app is not None and getattr(app, "doc", None) is not None:
            self.from_app(quiet=True)
        self.show_piece()
        if self.piece is not None:
            self.apply(quiet=True)

    # ---- tk ajutatoare
    def _row(self, g, r, text, key):
        ttk = _tk()[1]
        ttk.Label(g, text=text).grid(row=r, column=0, sticky="w")
        e = ttk.Entry(g, textvariable=self.v[key], width=9)
        e.grid(row=r, column=1, sticky="w", padx=3, pady=1)
        return e

    def winfo_exists(self):
        try:
            return bool(self.win.winfo_exists())
        except Exception:
            return False

    def destroy(self):
        self.close()

    def lift(self):
        self.win.lift()

    def close(self):
        try:
            self.win.destroy()
        except Exception:
            pass
        if self.app is not None and getattr(self.app, "stanta_dialog", None) is self:
            self.app.stanta_dialog = None

    # ---- piesa
    def set_piece(self, piece, name):
        self.piece, self.name, self.manual = piece, name, None
        self.show_piece()
        self.apply(quiet=True)

    def show_piece(self):
        if self.piece is None:
            self.lbl_piece.configure(text="Nicio piesa. Alegeti sursa piesei.")
            return
        x0, y0, x1, y1 = segs_bbox(self.piece["outer"])
        self.lbl_piece.configure(text=f"{self.name}: {fnum(x1 - x0)} x {fnum(y1 - y0)} mm, "
                                      f"{len(self.piece['holes'])} gauri, arie {fnum(self.piece['area'], 1)} mm2")

    def from_app(self, quiet=False):
        a = self.app
        if a is None or getattr(a, "doc", None) is None:
            if not quiet:
                self.mb.showinfo("Stanta", "Nu este deschis niciun desen in DXF Manager.", parent=self.win)
            return
        sel = [e for e in getattr(a, "sel", []) if e.is_alive] if getattr(a, "sel", None) else None
        try:
            pc = piece_from_doc(a.doc, sel or None)
        except ValueError as ex:
            if not quiet:
                self.mb.showerror("Stanta", str(ex), parent=self.win)
            return
        name = os.path.splitext(os.path.basename(getattr(a, "doc_path", None) or "piesa"))[0] or "piesa"
        self.set_piece(pc, name)

    def _load(self, path):
        try:
            pc = piece_from_file(path)
        except Exception as ex:
            self.mb.showerror("Stanta", f"Piesa nu se poate citi:\n{ex}", parent=self.win)
            return
        self.set_piece(pc, os.path.splitext(os.path.basename(path))[0])

    def from_file(self):
        f = self.fd.askopenfilename(parent=self.win, title="Piesa", filetypes=[("Desene", "*.dxf *.pld"), ("Toate", "*.*")])
        if f:
            self._load(f)

    def from_db(self):
        f = DbChooser.ask(self.win)
        if f:
            self._load(f)

    def on_mat(self, *_):
        m = material(self.v["mat"].get())
        if m:
            self.v["tau"].set(fnum(m[1]))
            self.e_tau.configure(state="readonly")
        else:
            self.e_tau.configure(state="normal")
            self.e_tau.focus_set()

    # ---- calcul
    def params(self):
        v = self.v
        pr = params_default()
        m = material(v["mat"].get())
        pr["mat"] = v["mat"].get()
        pr["tau"] = m[1] if m else pnum(v["tau"].get(), "tau_f")
        pr["rho"] = m[2] if m else 7.85
        pr["s"] = pnum(v["s"].get(), "Grosimea")
        pr["c"] = pnum(v["c"].get(), "Coeficientul c")
        pr["ke"] = pnum(v["ke"].get(), "ke")
        opt = lambda k, n: None if v[k].get().strip().lower() in ("", "auto") else pnum(v[k].get(), n)
        pr["a"], pr["b"], pr["ang"] = opt("a", "Puntea a"), opt("b", "Puntea b"), opt("ang", "Unghiul")
        pr["kw"], pr["dmin"] = opt("kw", "Latimea cutitului"), opt("dmin", "Peretele minim")
        pr["presa"] = "manuala" if v["presa"].get() == PRESE[1] else "automata"
        pr["Fnom"] = opt("Fnom", "Forta nominala a presei")
        n_ = opt("posturi", "Numarul de posturi")
        pr["posturi"] = int(n_) if n_ is not None else None
        pr["knife"], pr["pilots"] = bool(v["knife"].get()), bool(v["pilots"].get())
        pr["coloane"] = next((k for k, t in COLOANE if t == v["coloane"].get()), "diag")
        pr["h"], pr["alfa"] = opt("h", "Latimea de taiere h"), opt("alfa", "Unghiul de degajare")
        return pr

    def apply(self, quiet=False):
        if self.piece is None:
            if not quiet:
                self.mb.showinfo("Stanta", "Alegeti intai piesa.", parent=self.win)
            return None
        try:
            self.res = proiect(self.piece, self.params(), self.manual)
        except ValueError as ex:
            self.res = None
            if not quiet:
                self.mb.showerror("Stanta", str(ex), parent=self.win)
            return None
        self.show()
        return self.res

    def show(self):
        r = self.res
        draw_plan(self.ax, r)
        self.canvas.draw_idle()
        sel = self.tv.selection()
        self.tv.delete(*self.tv.get_children())
        for o in r["ops"]:
            self.tv.insert("", "end", iid=o["id"], values=(f"{o['id']} {o['name']}", o["desc"], fnum(o["L"]),
                                                           fnum(o["F"] / 1000), o["step"]))
        if sel and self.tv.exists(sel[0]):
            self.tv.selection_set(sel[0])
        t = self.txt
        t.configure(state="normal")
        t.delete("1.0", "end")
        for w_ in r["errs"]:
            t.insert("end", "EROARE: " + w_ + "\n", "w")
        for title, rows in report_rows(r):
            if title.startswith("Operatii"):
                continue
            t.insert("end", title + "\n", "h")
            for a_, b_ in rows:
                t.insert("end", f"  {a_}: {b_}\n")
        for w_ in r["warn"]:
            t.insert("end", "Atentie: " + w_ + "\n", "w")
        t.configure(state="disabled")

    def open_sim(self):
        """Fereastra Simulare pentru stanta calculata."""
        if self.res is None and self.apply() is None:
            return None
        if self.res["errs"]:
            self.mb.showerror("Stanta", "Corectati intai erorile:\n" + "\n".join(self.res["errs"]), parent=self.win)
            return None
        if getattr(self, "sim", None) is not None and self.sim.winfo_exists():
            self.sim.close()
        self.sim = SimWindow(self.win, self.res)
        return self.sim

    def move(self, d, oid=None):
        if self.res is None:
            return
        if self.res.get("comb"):
            self.mb.showinfo("Stanta", "Stanta combinata (un singur post): toate operatiile sunt la aceeasi "
                                       "cursa.", parent=self.win)
            return
        oid = oid or (self.tv.selection()[0] if self.tv.selection() else None)
        if oid is None:
            self.mb.showinfo("Stanta", "Alegeti o operatie din tabel.", parent=self.win)
            return
        st = {o["id"]: o["step"] for o in self.res["ops"]}
        st[oid] = min(MAX_STEPS, max(1, st[oid] + d))
        dec = [o["id"] for o in self.res["ops"] if o["kind"] == "dec"][0]
        if oid != dec and st[oid] >= st[dec]:               # perforarea trece de decupare: decuparea coboara
            st[dec] = min(MAX_STEPS, st[oid] + 1)
        self.manual = st
        self.apply()
        if self.tv.exists(oid):
            self.tv.selection_set(oid)

    def open_manual(self):
        """Manualul stantei (Manual_Stanta.pdf langa program sau in folderul manual)."""
        for d in (dm.BASE, os.path.join(dm.BASE, "manual")):
            f = os.path.join(d, MANUAL_NAME)
            if os.path.isfile(f):
                os.startfile(f)
                return f
        self.mb.showinfo("Stanta", MANUAL_NAME + " nu a fost gasit langa program.", parent=self.win)
        return None

    def auto(self):
        self.manual = None
        self.apply()

    def export(self, folder=None, ask=True):
        if self.res is None and self.apply() is None:
            return None
        if self.res["errs"]:
            self.mb.showerror("Stanta", "Corectati intai erorile:\n" + "\n".join(self.res["errs"]), parent=self.win)
            return None
        if folder is None:
            base = os.path.join(dm.BASE, "export")
            folder = self.fd.askdirectory(parent=self.win, initialdir=base if os.path.isdir(base) else dm.BASE,
                                          title="Folderul pentru stanta (se creeaza un subfolder)")
            if not folder:
                return None
            folder = os.path.join(folder, "stanta_" + self.name)
        try:
            files = export_all(self.res, folder, self.name)
        except Exception as ex:
            self.mb.showerror("Stanta", f"Exportul a esuat:\n{ex}", parent=self.win)
            return None
        if ask:
            if self.mb.askyesno("Stanta", "Fisiere scrise in\n" + folder + "\n\n" +
                                "\n".join(os.path.basename(f) for f in files) + "\n\nDeschid fisa PDF?",
                                parent=self.win):
                try:
                    os.startfile(files[-1])
                except Exception:
                    pass
        return files



# ============================================================ simulare
def sim_stroke(res, n):
    """Cursa n (1, 2, ...): operatiile care taie (banda a ajuns la postul lor), forta, centrul de presiune al
    cursei si excentricitatea lui fata de axa presei, piesele gata. -> dict."""
    p = res["p"]
    act = [o for o in res["ops"] if o["step"] <= n]
    F = sum(o["F"] for o in act)
    Sx = Sy = Lt = 0.0
    for o in act:
        ex, ey, el = segs_centroid(segs_xform(o["cut"], 0, (o["step"] - 1) * p, 0))
        Sx, Sy, Lt = Sx + ex, Sy + ey, Lt + el
    cp = (Sx / Lt, Sy / Lt) if Lt else res["cp"]
    return dict(n=n, ops=act, F=F, cp=cp, ecc=math.dist(cp, res["cp"]),
                pieces=max(0, n - res["dec_step"] + 1), full=len(act) == len(res["ops"]))


def _unit_x(res, n, i, feed):
    """Pozitia X a piesei i (0 = prima din banda) la cursa n; feed 0..1 = avansul benzii inaintea cursei."""
    return -i * res["p"] + (n - 2 + feed) * res["p"]


def sim_strip(res, n, feed=1.0, cut=True):
    """Banda (shapely) la cursa n: dupa avans (feed = 1) si, daca cut, dupa coborarea poansoanelor."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    from shapely import affinity
    p, B, W, a, kw = res["p"], res["B"], res["W"], res["a"], res["kw"]
    if res.get("blank"):            # presa manuala: un semifabricat pe cursa, impins pe stifturi (feed)
        dxb = (feed - 1.0) * (p + 30)
        S = box(-p / 2 + dxb, 0, p / 2 + dxb, B)
        if cut:
            S = S.difference(unary_union([affinity.translate(segs_poly(o["cut"]), dxb, 0) for o in res["ops"]]))
        return S
    xl = _unit_x(res, n, 0, feed) + W / 2 + a
    x_tail = -2 * p - W - 5 * a - p * 2
    S = box(x_tail, 0, xl, B)
    holes = []
    for i in range(n):
        k = n - i - (0 if cut else 1)                       # posturile trecute (cu taiere) ale piesei i
        if k < 1:
            continue
        x = _unit_x(res, n, i, feed)
        for o in res["ops"]:
            if o["step"] > k:
                continue
            if o["kind"] == "cutit":
                holes.append(box(x - p / 2, B - kw, x + p / 2, B + 1))
            else:
                from shapely import affinity
                holes.append(affinity.translate(segs_poly(o["cut"]), x, 0))
    return S.difference(unary_union(holes)) if holes else S


def _geom_patch(G, **kw):
    """Poligon shapely (si cu goluri / multipoligon) -> PathPatch matplotlib."""
    from matplotlib.path import Path
    from matplotlib.patches import PathPatch
    verts, codes = [], []
    polys = getattr(G, "geoms", [G])
    for P in polys:
        if P.is_empty:
            continue
        for ring in [P.exterior] + list(P.interiors):
            c = list(ring.coords)
            verts += c
            codes += [Path.MOVETO] + [Path.LINETO] * (len(c) - 2) + [Path.CLOSEPOLY]
    return PathPatch(Path(verts, codes), **kw)


def draw_sim(ax, axf, res, n, feed=1.0, cut=True, drop=0.0):
    """Un cadru al simularii: matrita cu posturile, banda la cursa n, poansoanele care taie (rosu) si piesa care
    cade; jos forta pe fiecare cursa."""
    from matplotlib.patches import Polygon as MPoly, Rectangle
    p, B, W, b = res["p"], res["B"], res["W"], res["b"]
    nst = res["nst"]
    ax.clear()
    ax.set_aspect("equal")
    ax.axis("off")
    blank, comb = res.get("blank"), res.get("comb")
    x0, x1 = (-p - 20, p + 20) if blank else (-p - W / 2 - b, (nst - 1) * p + W / 2 + p)
    if comb and not blank:
        x1 += W + 30                                           # loc pentru banda transportoare
    ax.add_patch(Rectangle((-p / 2 - W / 2, -6), (nst - 1) * p + W + p, B + 12, fc="#dfe3e8", ec="#9aa4ae", zorder=0))
    st = sim_stroke(res, n)
    for k in range(1, nst + 1):
        ax.text((k - 1) * p, -9, f"Post {k}", ha="center", va="top", fontsize=8, color="#333")
    if not (blank and cut and drop >= 0.7):                    # presa manuala: rama de deseu se scoate la sfarsit
        ax.add_patch(_geom_patch(sim_strip(res, n, feed, cut), fc="#e9d9a6", ec="#6b5a2b", lw=1.0, zorder=2))
    for q in res.get("pins", []):
        ax.add_patch(__import__("matplotlib.patches", fromlist=["Circle"]).Circle(q, 3.0, fc="#444", zorder=3))
    if comb and not blank:                                      # banda transportoare spre evacuare
        ax.add_patch(Rectangle((W / 2 + 4, -B - 22), x1 - W / 2 - 4, 6, fc="#7d8790", ec="#444", zorder=1))
        ax.text(x1 - 2, -B - 24, "banda transportoare -> evacuare", ha="right", va="top", fontsize=7, color="#333")
    hot = cut and feed >= 1.0
    for o in res["ops"]:
        segs = o["punch"]
        pts = segs_pts(segs_xform(segs, 0, (o["step"] - 1) * p, 0))
        if o["kind"] == "cutit":
            pts = [(q[0], min(q[1], B + 1)) for q in pts]
        on = hot and o in st["ops"]
        ax.add_patch(MPoly(pts, closed=True, fc="#e8452c" if on else "none", alpha=0.55 if on else 1.0,
                           ec="#b22" if on else "#555", lw=1.2 if on else 0.7, ls="-" if on else (0, (4, 3)), zorder=4))
    if cut and n >= res["dec_step"] and drop > 0:
        from shapely import affinity
        P = segs_poly(res["outer"])
        for h in res["holes"]:
            P = P.difference(segs_poly(h))
        xd = (res["dec_step"] - 1) * p
        if blank:                                   # presa manuala: piesa scoasa cu mana
            P, lab = affinity.translate(P, xd - drop * (p * 0.9 + 10), -drop * (B + 18)), "piesa scoasa manual"
        elif comb:                                  # Mossini: ramane sus, apoi tijele -> aruncator -> transportor
            if drop <= 0.5:
                P, lab = affinity.translate(P, xd, 0), "piesa ramasa sus in matrita"
            else:
                u = (drop - 0.5) * 2
                P, lab = affinity.translate(P, xd + u * (x1 - W / 2 - xd - 4) * 0.6, -u * (B + 16)),                     "tijele de ejectie -> aruncatorul o arunca pe banda"
        else:                                       # progresiva: cade prin placa taietoare
            P, lab = affinity.translate(P, xd, -drop * (B + 20)), "piesa cade prin placa"
        ax.add_patch(_geom_patch(P, fc="#3fa34d", ec="#1e5e27", alpha=0.85, zorder=5))
        bx = P.bounds
        ax.text((bx[0] + bx[2]) / 2, bx[1] - 1, lab, ha="center", va="top", fontsize=7, color="#1e5e27", zorder=6)
    ax.plot([res["cp"][0]], [res["cp"][1]], "+", ms=14, mew=2, color="#c00", zorder=6)
    if hot:
        ax.plot([st["cp"][0]], [st["cp"][1]], "x", ms=9, mew=2, color="#06c", zorder=6)
    ax.set_xlim(x0, x1)
    ax.set_ylim(-B - 26, B + 10)
    ax.set_title(f"Cursa {n}: {len(st['ops'])} din {len(res['ops'])} operatii taie, F = {fnum(st['F'] / 1000, 1)} kN, "
                 f"excentricitate {fnum(st['ecc'], 1)} mm (+ axa presei, x cursa), piese gata {st['pieces']}", fontsize=9)
    if axf is not None:
        axf.clear()
        N = max(n, nst + 1)
        xs = list(range(1, N + 1))
        Fs = [sim_stroke(res, k)["F"] / 1000 for k in xs]
        axf.bar(xs, Fs, color=["#e8452c" if k == n else "#8fa9c6" for k in xs])
        axf.axhline(res["Fpresa"] / 1000, color="#c00", lw=1, ls="--")
        axf.text(0.6, res["Fpresa"] / 1000, " presa recomandata", va="bottom", fontsize=7, color="#c00")
        axf.set_xticks(xs)
        axf.set_xlabel("cursa", fontsize=8)
        axf.set_ylabel("F [kN]", fontsize=8)
        axf.tick_params(labelsize=7)
        axf.set_ylim(0, res["Fpresa"] / 1000 * 1.15)


def sim_png(res, path, n, feed=1.0, cut=True, drop=0.0, dpi=120):
    """Un cadru al simularii salvat ca imagine (manual / prezentare)."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    fig = Figure(figsize=(10, 6.4), facecolor="white")
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0.02, 0.30, 0.96, 0.66])
    axf = fig.add_axes([0.07, 0.06, 0.9, 0.18])
    draw_sim(ax, axf, res, n, feed, cut, drop)
    fig.savefig(path, dpi=dpi)


class SimWindow:
    """Simularea stantei: banda avanseaza cate un pas, poansoanele coboara, piesa cade; forta pe curse."""
    SPEEDS = {"lenta": 90, "normala": 45, "rapida": 15}

    def __init__(self, master, res):
        tk, ttk, _mb, _fd = _tk()
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        self.res, self.n, self.running, self._job, self._frames = res, 1, False, None, []
        self.win = w = tk.Toplevel(master)
        w.title("Simulare stanta" + (" combinata" if res.get("comb") else f" progresiva ({res['nst']} posturi)"))
        w.geometry("1100x720")
        bf = ttk.Frame(w, padding=4)
        bf.pack(fill="x")
        ttk.Button(bf, text="De la inceput", command=self.reset).pack(side="left")
        ttk.Button(bf, text="Cursa urmatoare", command=self.stroke).pack(side="left", padx=4)
        self.b_run = ttk.Button(bf, text="Porneste", command=self.toggle)
        self.b_run.pack(side="left")
        ttk.Label(bf, text="   Viteza:").pack(side="left")
        self.speed = tk.StringVar(value="normala")
        ttk.Combobox(bf, textvariable=self.speed, values=list(self.SPEEDS), width=9, state="readonly").pack(side="left")
        self.lbl = ttk.Label(bf, text="", foreground="#123c69")
        self.lbl.pack(side="left", padx=10)
        self.fig = Figure(figsize=(10, 6.4), facecolor="white")
        self.ax = self.fig.add_axes([0.02, 0.30, 0.96, 0.66])
        self.axf = self.fig.add_axes([0.07, 0.06, 0.9, 0.18])
        self.canvas = FigureCanvasTkAgg(self.fig, master=w)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        w.protocol("WM_DELETE_WINDOW", self.close)
        self.show(1, 1.0, True)

    def winfo_exists(self):
        try:
            return bool(self.win.winfo_exists())
        except Exception:
            return False

    def close(self):
        self.running = False
        if self._job is not None:
            try:
                self.win.after_cancel(self._job)
            except Exception:
                pass
        try:
            self.win.destroy()
        except Exception:
            pass

    def show(self, n, feed, cut, drop=0.0):
        draw_sim(self.ax, self.axf, self.res, n, feed, cut, drop)
        st = sim_stroke(self.res, n)
        self.lbl.configure(text=f"Cursa {n}   piese gata {st['pieces']}" +
                                ("   regim stabil (toate posturile lucreaza)" if st["full"] else
                                 "   pornire: banda n-a ajuns la toate posturile"))
        self.canvas.draw_idle()

    def frames(self, n):
        """Cadrele cursei n: avansul benzii, coborarea (taierea), caderea piesei."""
        fr = [(n, k / 8, False, 0.0) for k in range(1, 9)] if n > 1 else [(1, 1.0, False, 0.0)]
        fr += [(n, 1.0, True, d / 6) for d in range(0, 7)]
        return fr

    def goto(self, n):
        """Direct la sfarsitul cursei n (fara animatie)."""
        self.n = max(1, n)
        self.show(self.n, 1.0, True)

    def reset(self):
        self.running = False
        self.b_run.configure(text="Porneste")
        self._frames = []
        self.goto(1)

    def stroke(self):
        if self._frames:
            return
        self._frames = self.frames(self.n + 1)
        self._tick()

    def _tick(self):
        if not self.winfo_exists():
            return
        if not self._frames:
            self._job = None
            if self.running:
                self._job = self.win.after(250, self.stroke)
            return
        n, feed, cut, drop = self._frames.pop(0)
        self.n = n
        self.show(n, feed, cut, drop)
        self._job = self.win.after(self.SPEEDS.get(self.speed.get(), 45), self._tick)

    def toggle(self):
        self.running = not self.running
        self.b_run.configure(text="Opreste" if self.running else "Porneste")
        if self.running and not self._frames:
            self.stroke()


def main(argv):
    tk = _tk()[0]
    root = tk.Tk()
    root.withdraw()
    piece, name = None, "piesa"
    if len(argv) > 1 and os.path.exists(argv[1]):
        piece, name = piece_from_file(argv[1]), os.path.splitext(os.path.basename(argv[1]))[0]
    w = StantaWindow(root, None, piece, name)
    w.win.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()


if __name__ == "__main__":
    main(sys.argv)
