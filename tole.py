"""Generator de tole (desen de PRODUS, geometrie exacta din linii si arce) pentru Stanta Studio.

- tola de STATOR: cerc exterior (cu crestaturi de sudura / marcare optionale), alezaj cu crestaturi semiinchise
  (deschidere b0, buza h0, pana h1 pana la latimea b1, trapez pana la fundul semirotund Ø b2, adancime hs),
  gauri de prindere optionale;
- tola de ROTOR (in alezajul statorului, cu intrefierul delta): crestaturi in para (Ø d1 sus, Ø d2 jos, distanta
  intre centre hr), inchise (punte hb) sau semiinchise (deschidere b0r, buza h0r), alezaj pentru ax cu canal de pana;
- tole de TRANSFORMATOR E si I fara deseu (EI-xx: latimea E = xx, coloana din mijloc a = xx/3).
Desenul rezultat (ezdxf) intra direct in proiectarea stantei: statorul + rotorul impreuna dau o stanta progresiva
care scoate ambele tole din aceeasi banda.
"""
import math

import geom


# ============================================================ constructor de contur cu bulge
class _Poly:
    def __init__(self, P):
        self.v = [[P[0], P[1], 0.0]]

    @property
    def cur(self):
        return self.v[-1][0], self.v[-1][1]

    def line(self, P):
        if math.dist(self.cur, P) > 1e-9:
            self.v.append([P[0], P[1], 0.0])

    def arc(self, P, C, via):
        """Arc de la punctul curent la P, centrul C, trecand prin `via`."""
        A = self.cur
        a0 = math.atan2(A[1] - C[1], A[0] - C[0])
        a1 = math.atan2(P[1] - C[1], P[0] - C[0])
        am = math.atan2(via[1] - C[1], via[0] - C[0])
        sw = (a1 - a0) % (2 * math.pi) or 2 * math.pi
        ccw = ((am - a0) % (2 * math.pi)) <= sw
        sweep = sw if ccw else 2 * math.pi - sw
        self.v[-1][2] = math.tan(sweep / 4) * (1 if ccw else -1)
        self.v.append([P[0], P[1], 0.0])

    def close(self):
        if math.dist(self.cur, (self.v[0][0], self.v[0][1])) < 1e-9:
            self.v.pop()          # bulge-ul arcului de inchidere ramane pe varful dinainte
        return [tuple(q) for q in self.v]


def _rot(P, t):
    c, s = math.cos(t), math.sin(t)
    return (P[0] * c - P[1] * s, P[0] * s + P[1] * c)


def _tan_pt(Q, C, r, upper):
    """Punctul de tangenta pe cercul (C, r) al dreptei din Q (cel de sus sau de jos)."""
    dx, dy = Q[0] - C[0], Q[1] - C[1]
    L = math.hypot(dx, dy)
    if L <= r + 1e-9:
        raise ValueError("punctul este in interiorul cercului (crestatura imposibila: verificati b1, b2, hs)")
    phi, al = math.atan2(dy, dx), math.acos(r / L)
    pts = [(C[0] + r * math.cos(phi + al), C[1] + r * math.sin(phi + al)),
           (C[0] + r * math.cos(phi - al), C[1] + r * math.sin(phi - al))]
    return max(pts, key=lambda q: q[1]) if upper else min(pts, key=lambda q: q[1])


def _ext_tan(x1, r1, x2, r2, upper):
    """Tangenta exterioara a doua cercuri cu centrele pe axa x: (punct pe cercul 1, punct pe cercul 2)."""
    d = x1 - x2
    nx = (r2 - r1) / d
    ny = math.sqrt(max(0.0, 1 - nx * nx)) * (1 if upper else -1)
    return (x1 + r1 * nx, r1 * ny), (x2 + r2 * nx, r2 * ny)


# ============================================================ parametri
def stator_default():
    return dict(De=200.0, Di=125.0, Z1=36, b0=3.0, h0=0.8, h1=1.5, b1=6.0, b2=8.5, hs=18.0,
                nmark=4, rmark=3.0, nhole=0, dhole=9.0, pcd=185.0, rot=True,
                delta=0.4, Z2=28, b0r=0.0, h0r=0.5, hb=0.4, d1=5.5, d2=3.0, hr=14.0, Dax=40.0, bk=12.0, tk=3.3)


def check_stator(p):
    err = []
    Ri, Re = p["Di"] / 2, p["De"] / 2
    if not 0 < Ri < Re:
        err.append("Di trebuie sa fie mai mic decat De.")
    if p["Z1"] < 3:
        err.append("Numarul de crestaturi statorice Z1 >= 3.")
    if Ri + p["hs"] >= Re - 3:
        err.append("Crestaturile statorului ies prea aproape de exterior (jugul < 3 mm).")
    t1 = 2 * math.pi * Ri / max(p["Z1"], 1)
    if p["b0"] >= t1 - 1:
        err.append("Deschiderea b0 este prea mare fata de pasul dentar la alezaj.")
    if not p["b0"] <= p["b1"]:
        err.append("b0 trebuie sa fie <= b1.")
    if p.get("rot"):
        Rr = Ri - p["delta"]
        if p["delta"] <= 0:
            err.append("Intrefierul delta trebuie sa fie pozitiv.")
        if p["Z2"] < 3:
            err.append("Numarul de crestaturi rotorice Z2 >= 3.")
        top = (p["hb"] if p["b0r"] <= 0 else p["h0r"]) + p["d1"] / 2
        if Rr - top - p["hr"] - p["d2"] / 2 <= p["Dax"] / 2 + 3:
            err.append("Crestaturile rotorului ajung prea aproape de alezajul axului.")
        if p["bk"] >= p["Dax"]:
            err.append("Pana este mai lata decat axul.")
    return err


# ============================================================ contururi
def _stator_bore(p):
    """Alezajul statorului cu Z1 crestaturi semiinchise (un singur contur)."""
    Ri, Z = p["Di"] / 2, int(p["Z1"])
    b0, h0, h1, b1, b2, hs = p["b0"], p["h0"], p["h1"], p["b1"], p["b2"], p["hs"]
    r2 = b2 / 2
    xc = Ri + hs - r2
    x0 = math.sqrt(Ri * Ri - (b0 / 2) ** 2)
    xl, xw = Ri + h0, Ri + h0 + h1
    if xw >= xc:
        raise ValueError("Crestatura statorului: h0 + h1 depasesc inaltimea (hs - b2/2).")
    Tu = _tan_pt((xw, b1 / 2), (xc, 0.0), r2, True)
    Td = (Tu[0], -Tu[1])
    half = math.asin(b0 / 2 / Ri)
    poly = None
    for k in range(Z):
        t = 2 * math.pi * k / Z
        loc = [(x0, -b0 / 2), (xl, -b0 / 2), (xw, -b1 / 2), Td]
        pts = [_rot(q, t) for q in loc]
        if poly is None:
            poly = _Poly(pts[0])
            first = pts[0]
        else:
            tm = t - math.pi / Z
            poly.arc(pts[0], (0.0, 0.0), (Ri * math.cos(tm), Ri * math.sin(tm)))
        for q in pts[1:]:
            poly.line(q)
        poly.arc(_rot(Tu, t), _rot((xc, 0.0), t), _rot((xc + r2, 0.0), t))
        for q in [(xw, b1 / 2), (xl, b0 / 2), (x0, b0 / 2)]:
            poly.line(_rot(q, t))
    tm = -math.pi / Z
    poly.arc(first, (0.0, 0.0), (Ri * math.cos(tm), Ri * math.sin(tm)))
    return poly.close()


def _stator_outer(p):
    """Cercul exterior; cu nmark crestaturi semicirculare (sudura / marcare) -> contur."""
    Re, n, r = p["De"] / 2, int(p["nmark"]), p["rmark"]
    if n <= 0 or r <= 0:
        return None
    # crestatura = arc de cerc cu centrul pe cercul exterior
    xa = (2 * Re * Re - r * r) / (2 * Re)            # intersectia cercului exterior cu cercul crestaturii
    ya = math.sqrt(max(0.0, Re * Re - xa * xa))
    poly = None
    for k in range(n):
        t = 2 * math.pi * k / n + math.pi / n
        A, B = _rot((xa, -ya), t), _rot((xa, ya), t)
        if poly is None:
            poly = _Poly(A)
            first = A
        else:
            tm = t - math.pi / n
            poly.arc(A, (0.0, 0.0), (Re * math.cos(tm), Re * math.sin(tm)))
        poly.arc(B, _rot((Re, 0.0), t), _rot((Re - r, 0.0), t))
    poly.arc(first, (0.0, 0.0), (Re, 0.0))
    return poly.close()


def _rotor_slot_closed(p, t):
    """Crestatura rotorica in para, INCHISA (punte hb la exterior)."""
    Rr = p["Di"] / 2 - p["delta"]
    r1, r2 = p["d1"] / 2, p["d2"] / 2
    x1 = Rr - p["hb"] - r1
    x2 = x1 - p["hr"]
    U1, U2 = _ext_tan(x1, r1, x2, r2, True)
    D1, D2 = _ext_tan(x1, r1, x2, r2, False)
    poly = _Poly(_rot(D1, t))
    poly.arc(_rot(U1, t), _rot((x1, 0.0), t), _rot((x1 + r1, 0.0), t))
    poly.line(_rot(U2, t))
    poly.arc(_rot(D2, t), _rot((x2, 0.0), t), _rot((x2 - r2, 0.0), t))
    poly.line(_rot(D1, t))
    return poly.close()


def _rotor_outer(p):
    """Exteriorul rotorului: cerc simplu (crestaturi inchise) sau cu crestaturi SEMIINCHISE deschise spre intrefier."""
    Rr = p["Di"] / 2 - p["delta"]
    if p["b0r"] <= 0:
        return None
    Z = int(p["Z2"])
    b0, r1, r2 = p["b0r"], p["d1"] / 2, p["d2"] / 2
    if b0 >= 2 * r1:
        raise ValueError("Deschiderea crestaturii rotorice b0r trebuie sa fie mai mica decat d1.")
    xo = math.sqrt(Rr * Rr - (b0 / 2) ** 2)
    xi_rel = math.sqrt(r1 * r1 - (b0 / 2) ** 2)
    x1 = Rr - p["h0r"] - xi_rel
    xi = x1 + xi_rel
    x2 = x1 - p["hr"]
    U1, U2 = _ext_tan(x1, r1, x2, r2, True)
    D1, D2 = _ext_tan(x1, r1, x2, r2, False)
    poly = None
    for k in range(Z):
        t = 2 * math.pi * k / Z + math.pi / Z
        A = _rot((xo, -b0 / 2), t)
        if poly is None:
            poly = _Poly(A)
            first = A
        else:
            tm = t - math.pi / Z
            poly.arc(A, (0.0, 0.0), (Rr * math.cos(tm), Rr * math.sin(tm)))
        poly.line(_rot((xi, -b0 / 2), t))
        poly.arc(_rot(D1, t), _rot((x1, 0.0), t), _rot((x1, -r1), t))
        poly.line(_rot(D2, t))
        poly.arc(_rot(U2, t), _rot((x2, 0.0), t), _rot((x2 - r2, 0.0), t))
        poly.line(_rot(U1, t))
        poly.arc(_rot((xi, b0 / 2), t), _rot((x1, 0.0), t), _rot((x1, r1), t))
        poly.line(_rot((xo, b0 / 2), t))
    tm = 2 * math.pi
    poly.arc(first, (0.0, 0.0), (Rr * math.cos(tm), Rr * math.sin(tm)))
    return poly.close()


def _shaft_hole(p):
    """Alezajul axului cu canal de pana (butuc: latime bk, adancime tk peste cerc)."""
    R, b, t = p["Dax"] / 2, p["bk"], p["tk"]
    if b <= 0 or t <= 0:
        return None
    xs = math.sqrt(R * R - (b / 2) ** 2)
    poly = _Poly((xs, b / 2))
    poly.arc((xs, -b / 2), (0.0, 0.0), (-R, 0.0))
    poly.line((R + t, -b / 2))
    poly.line((R + t, b / 2))
    poly.line((xs, b / 2))
    return poly.close()


def stator_doc(p, rotor=None):
    """Desenul de produs al tolei de stator (si al rotorului in alezaj daca p['rot'])."""
    err = check_stator(p)
    if err:
        raise ValueError("\n".join(err))
    rotor = p.get("rot") if rotor is None else rotor
    doc = geom.new_doc()
    msp = doc.modelspace()
    o = _stator_outer(p)
    if o:
        msp.add_lwpolyline(o, format="xyb", close=True)
    else:
        msp.add_circle((0, 0), p["De"] / 2)
    msp.add_lwpolyline(_stator_bore(p), format="xyb", close=True)
    if p.get("nhole", 0) > 0 and p.get("dhole", 0) > 0:
        n = int(p["nhole"])
        for k in range(n):
            t = 2 * math.pi * k / n
            msp.add_circle((p["pcd"] / 2 * math.cos(t), p["pcd"] / 2 * math.sin(t)), p["dhole"] / 2)
    if rotor:
        ro = _rotor_outer(p)
        if ro:
            msp.add_lwpolyline(ro, format="xyb", close=True)
        else:
            msp.add_circle((0, 0), p["Di"] / 2 - p["delta"])
            for k in range(int(p["Z2"])):
                t = 2 * math.pi * k / p["Z2"] + math.pi / p["Z2"]
                msp.add_lwpolyline(_rotor_slot_closed(p, t), format="xyb", close=True)
        sh = _shaft_hole(p)
        if sh:
            msp.add_lwpolyline(sh, format="xyb", close=True)
        else:
            msp.add_circle((0, 0), p["Dax"] / 2)
    return doc


def stator_info(p):
    """Marimi utile ale tolei (pas dentar, latimea dintelui, jug)."""
    Ri, Re = p["Di"] / 2, p["De"] / 2
    t1 = 2 * math.pi * Ri / p["Z1"]
    xw = Ri + p["h0"] + p["h1"]
    tooth = 2 * math.pi * xw / p["Z1"] - p["b1"]
    out = [("Pas dentar la alezaj t1", f"{t1:.3f} mm"), ("Latimea dintelui (la b1)", f"{tooth:.3f} mm"),
           ("Inaltimea jugului statoric", f"{Re - Ri - p['hs']:.3f} mm")]
    if p.get("rot"):
        Rr = Ri - p["delta"]
        top = (p["hb"] if p["b0r"] <= 0 else p["h0r"]) + p["d1"] / 2
        xc = Rr - top
        out += [("Diametrul rotorului Dr", f"{2 * Rr:.3f} mm"),
                ("Dinte rotoric (la Ø d1)", f"{2 * math.pi * xc / p['Z2'] - p['d1']:.3f} mm"),
                ("Jug rotoric (la ax)", f"{xc - p['hr'] - p['d2'] / 2 - p['Dax'] / 2:.3f} mm")]
    return [(a, b.replace(".", ",")) for a, b in out]


# ============================================================ transformator EI
EI_SIZES = [30, 38, 42, 48, 54, 57, 60, 66, 76, 84, 96, 105, 114, 120, 133, 150, 168, 192, 240]


def ei_default():
    return dict(A=96.0, piece="E", dhole=0.0)


def ei_doc(p):
    """Tola E sau I fara deseu: E = 3a x 2a cu doua ferestre a/2 x 1,5a; I = 3a x a/2 (a = A/3)."""
    A = p["A"]
    a = A / 3
    c = a / 2
    doc = geom.new_doc()
    msp = doc.modelspace()
    if p.get("piece", "E") == "E":
        P = [(-1.5 * a, 0), (1.5 * a, 0), (1.5 * a, 2 * a), (a, 2 * a), (a, c), (c, c), (c, 2 * a), (-c, 2 * a),
             (-c, c), (-a, c), (-a, 2 * a), (-1.5 * a, 2 * a)]
        msp.add_lwpolyline(P, close=True)
        hy = c / 2
    else:
        msp.add_lwpolyline([(-1.5 * a, 0), (1.5 * a, 0), (1.5 * a, c), (-1.5 * a, c)], close=True)
        hy = c / 2
    if p.get("dhole", 0) > 0:
        for x in (-1.25 * a, 1.25 * a):
            msp.add_circle((x, hy), p["dhole"] / 2)
    return doc
