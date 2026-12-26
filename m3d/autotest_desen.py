"""Verificarea butonului Desen tehnic: vederile, sectiunea, cotele si notele, plansa DXF / PDF, fereastra."""
import copy
import math
import os

import ezdxf
import numpy as np
import shapely
from ezdxf import bbox

from . import adaosuri
from . import desen_tehnic as dteh
from . import profile, solid
from .autotest import Robot, aprox, ok
from .autotest_multe import _grila
from .autotest_rotire import _doc, _drept, _rev, arbore_trepte
from .document import Document, Schita


def _cerc(x, y, r):
    return {"t": "C", "c": [float(x), float(y)], "r": float(r)}


def _gol(d, s, cheie, oid, **k):
    f = dict(schita_id=s["id"], profil=list(cheie))
    return d.gol(**f, **d.loc_gol(f, None, [oid]), **k)


def placa():
    """200 x 100 x 20, din (10, 5): 2 x M8 x 15, lamaj M8, stift Ø10, stanta 40 x 20."""
    d, s = _doc(_drept(10, 5, 210, 105))
    a = d.extrude(s["id"], (0, 1, 2, 3), 20, "+")["id"]
    g = d.adauga_figura([_cerc(30, 25, 4), _cerc(190, 85, 4), _cerc(190, 25, 4), _cerc(30, 85, 5)] + _drept(90, 45, 130, 65))
    for i in (0, 1):
        _gol(d, g, (i,), a, fel="surub", surub="tarod", filet=8, dist=15.0)
    _gol(d, g, (2,), a, fel="surub", surub="lamaj", filet=8, gaura=9.0, lamaj=14.0, lamaj_h=8.6)
    _gol(d, g, (3,), a, fel="stift")
    _gol(d, g, (4, 5, 6, 7), a, fel="stanta", drept=5.0, unghi=1.0)
    return d


def flansa():
    """Ø120 x 12 cu butuc Ø50 pana la 40, alezaj Ø20, 6 x Ø9 pe Ø84."""
    P = [(10., 0.), (60., 0.), (60., 12.), (25., 12.), (25., 40.), (10., 40.)]
    d, s = _doc([{"t": "L", "a": list(a), "b": list(b)} for a, b in zip(P, P[1:] + P[:1])], "XZ")
    o = _rev(d, s, ax={"tip": "plan", "dir": 1})
    g = d.adauga_figura([_cerc(42 * math.cos(i * math.pi / 3), 42 * math.sin(i * math.pi / 3), 4.5) for i in range(6)])
    for i in range(6):
        _gol(d, g, (i,), o["id"], fel="simplu")
    return d


def _val(sir, zero=0.0):
    return sorted(round(x - zero, 3) for x in sir)


def _aria(hasuri):
    """Aria suprafetelor taiate, cu golurile lor scazute."""
    a = 0.0
    for fete in hasuri:
        for b in fete:
            p = sorted((abs(shapely.Polygon(q).area) for q in b), reverse=True)
            a += p[0] - sum(p[1:])
    return a


def _toate(dwg, tip, strat=None):
    return [e for e in dwg.modelspace().query(tip) if strat is None or e.dxf.layer == strat]


def calcul(dt):
    adaos.dt = dt
    adaos()
    d = placa()
    ok("piesa de proba", not d.evalueaza()[1], str(d.evalueaza()[1]))
    D = dteh.Desen(d)
    im = D.implicite()
    ok("se aleg singure vederile: din fata si de sus", im["vederi"] == ["fata", "sus", "izo"] and (D.T, D.V) == ("sus", "fata"), str(im))
    ok("sectiunea se propune, fiindca sunt gauri", im["sectiune"] and not im["ascunse"])
    ok("marimea piesei", np.allclose(D.lim, ((10, 5, 0), (210, 105, 20)), atol=1e-6), str(D.lim))

    # ---- vederile
    vaz, asc, _h = D.linii("sus")
    c = sorted((round(e[2], 3), round(e[1][0], 3), round(e[1][1], 3)) for e in vaz if e[0] == "A" and e[4] - e[3] > 359.99)
    ok("de sus se vad gaurile ca cercuri intregi, o singura data", c == sorted(
        [(3.4, 30, 25), (3.4, 190, 85), (4.5, 190, 25), (7, 190, 25), (5, 30, 85)]), str(c))
    L = sorted(round(float(np.hypot(*(e[2] - e[1]))), 3) for e in vaz if e[0] == "L")
    ok("  si laturile, intregi", L == [20, 20, 40, 40, 100, 100, 200, 200], str(L))
    ok("  ascunse: conturul mare al gaurii de stanta", len([e for e in asc if e[0] == "L" and np.hypot(*(e[2] - e[1])) > 1]) == 4, str(len(asc)))
    vaz, asc, _h = D.linii("fata")
    ok("din fata: dreptunghiul placii", sorted(round(float(np.hypot(*(e[2] - e[1]))), 3) for e in vaz) == [20, 20, 200, 200], str(len(vaz)))
    x = {round(float(e[1][0]), 3) for e in asc if e[0] == "L" and abs(e[1][0] - e[2][0]) < 1e-6}
    ok("  gaurile, cu linii ascunse", {26.6, 33.4, 25, 35, 183, 197, 185.5, 194.5} <= x, str(sorted(x)))
    ok("linia ascunsa de sub una vazuta nu se repeta", not any(np.allclose(sorted(map(tuple, e[1:3])), sorted(map(tuple, f[1:3])))
                                                                for e in asc if e[0] == "L" for f in vaz if f[0] == "L"))

    # ---- sectiunea
    dr = D.drum()
    ok("sectiunea in trepte acopera toata placa", dr[0][0] < 10 and dr[-1][1] > 210 and all(a[1] == b[0] for a, b in zip(dr, dr[1:])), str(dr))
    trece = [any(a < q[0] < b and abs(-w - q[1]) < 1e-6 for a, b, w in dr) for q in ((30, 25), (190, 25), (30, 85), (190, 85), (110, 55))]
    ok("  trece prin stanta si prin cate o gaura la fiecare capat", trece[4] and (trece[0] or trece[2]) and (trece[1] or trece[3]), str(trece))
    u = [b for _a, b, _w in dr[:-1]]
    gauri = [shapely.Point(p).buffer(r) for p, r in (((30, 25), 4), ((190, 85), 4), ((190, 25), 7), ((30, 85), 5))] + [shapely.box(90, 45, 130, 65)]
    trepte = [shapely.LineString([(x, -p[2]), (x, -q[2])]) for x, p, q in zip(u, dr, dr[1:])]
    ok("  treptele nu taie nicio gaura", not any(t.intersects(g) for t in trepte for g in gauri))
    _v, _a, has = D.linii("fata", True)
    f2 = 15 * math.tan(math.radians(1))
    scos = {0: 6.8 * 15, 3: 6.8 * 15, 1: 14 * 8.6 + 9 * 11.4, 2: 10 * 20, 4: 40 * 20 + f2 * 15}
    aprox("  aria hasurata este cea exacta", _aria(has), 200 * 20 - sum(scos[i] for i, t in enumerate(trece) if t), 1e-3)
    ok("  linia treptei nu se deseneaza", not any(e[0] == "L" and abs(e[1][0] - x) < 1e-4 and abs(e[2][0] - x) < 1e-4 for e in _v for x in u))

    # ---- cotele
    c = D.cotele(im["vederi"])
    ok("cotele pe X, o singura data, din coltul placii", _val(c["sus"].x, 10) == [0, 20, 80, 120, 180, 200] and not c["fata"].x,
       f"{_val(c['sus'].x, 10)} {c['fata'].x}")
    ok("cotele pe Y", _val(c["sus"].y, 5) == [0, 20, 40, 60, 80, 100], str(_val(c["sus"].y, 5)))
    ok("grosimea, in vederea din fata", _val(c["fata"].y) == [0, 20], str(c["fata"].y))
    n = sorted(t for t, _g in c["sus"].note)
    ok("notele gaurilor", n == sorted(["2 x M8 x 15 adanc", "Ø9 / Ø14 x 8,6 (M8)", "Ø10 stift", "Contur: 5 drept, apoi 1°"]), str(n))

    # ---- plansa
    dwg, info = D.fa(date=dict(denumire="Placa de proba", numar="T-1", material="C45", masa=1.234))
    ok("formatul si scara se aleg singure", info.incape and info.format in dteh.FORMATE and info.scara in dteh.SCARI, str(info))
    cale = os.path.join(dt, "plansa.dxf")
    dwg.saveas(cale)
    q = ezdxf.readfile(cale)
    er = q.audit()
    ok("DXF-ul este corect", not er.errors and not er.fixes, str([e.message for e in er.errors + er.fixes][:3]))
    v = sorted(round(e.get_measurement(), 3) for e in _toate(q, "DIMENSION"))
    ok("cotele din DXF sunt cote adevarate, in mm", v == [20], str(v))
    k = 1 / info.scara
    B = bbox.extents(q.modelspace())
    ok("nimic nu iese din foaie", B.extmin.x > -1e-6 and B.extmin.y > -1e-6 and B.extmax.x < info.w * k + 1e-6 and B.extmax.y < info.h * k + 1e-6, str(B))
    t = {e.dxf.text for e in _toate(q, "TEXT")}
    ok("indicatorul", {"Placa de proba", "T-1", "C45", "1,234 kg", info.format, dteh.text_scara(info.scara)} <= t, str(t))
    ok("literele sectiunii", {"A", "A - A"} <= t)
    d2 = Document()
    d2.importa([cale])
    P = d2.schita(d2.op(1)).profile
    a = sorted(round(p.arie) for p in P)
    ok("la import, chenarul si cotele nu sunt profile; conturul placii da", 20000 in a and max(a) == 20000, str(a[-4:]))

    # ---- optiunile
    dwg, i2 = D.fa(vederi=["sus"], cote=False, format="A1", scara=2, sectiune=False)
    ok("formatul si scara cerute", (i2.format, i2.scara) == ("A1", 2) and not _toate(dwg, "HATCH") and not _toate(dwg, "DIMENSION"))
    r = sorted(round(e.dxf.radius, 3) for e in _toate(dwg, "CIRCLE", "CONTUR"))
    ok("  piesa ramane 1:1 in DXF la orice scara", r == [3.4, 3.4, 4.5, 5, 7], str(r))
    _w, i3 = D.fa(format="A4", scara=1)
    ok("daca nu incape, se spune", not i3.incape)
    _w, i4 = D.fa(format="A4")
    ok("  iar cu scara automata se micsoreaza", i4.incape and i4.scara < 1, str(i4))
    dwg, _i = D.fa(sectiune=False, ascunse=True)
    ok("linii ascunse la cerere", any(e.dxf.linetype == "ASCUNS_HIDDEN" for e in _toate(dwg, "LINE", "CONSTRUCTIE")))

    # ---- corpuri de rotatie
    D = dteh.Desen(flansa())
    ok("flansa: marimea exacta", np.allclose(D.lim, ((-60, -60, 0), (60, 60, 40)), atol=1e-6), str(D.lim))
    c = D.cotele(D.implicite()["vederi"])
    ok("  diametrele", sorted(2 * q[2] for q in c["fata"].diam) == [20, 50, 120], str(c["fata"].diam))
    ok("  gaurile pe cerc, nu in coordonate", [t for t, _g in c["sus"].note] == ["6 x Ø9 pe Ø84"] and not c["sus"].x and not c["sus"].y,
       str([t for t, _g in c["sus"].note]))
    ok("  inaltimile", _val(c["fata"].y) == [0, 12, 40] and not c["fata"].x, str(c["fata"].y))
    aprox("  aria sectiunii", _aria(D.linii("fata", True)[2]), 2 * (50 * 12 + 15 * 28) - 2 * 9 * 12, 1e-3)
    dwg, _i = D.fa()
    v = sorted(round(e.get_measurement(), 3) for e in _toate(dwg, "DIMENSION"))
    ok("  cotele din DXF", v == [12, 20, 40, 50, 120], str(v))
    d, s = _doc(arbore_trepte())
    o = _rev(d, s, ax={"tip": "linie", "op": s["id"], "el": 0})
    D = dteh.Desen(d)
    im = D.implicite()
    c = D.cotele(im["vederi"])["fata"]
    ok("arborele: o singura vedere, fara sectiune", im["vederi"] == ["fata", "izo"] and not im["sectiune"], str(im))
    ok("  lungimi, diametre si raza", _val(c.x) == [0, 30, 50, 100] and sorted(2 * q[2] for q in c.diam) == [30, 40, 60] and
       [t for t, _g in c.note] == ["R2"], f"{c.x} {c.diam} {c.note}")
    g = d.adauga_figura([_cerc(15, 0, 3)])
    _gol(d, g, (0,), o["id"], fel="simplu")
    D = dteh.Desen(d)
    c = D.cotele(D.implicite()["vederi"])
    ok("  gaura de pe axa nu se coteaza de la margine", not c["sus"].y and _val(c["sus"].x) == [0, 15, 30, 50, 100], str(c["sus"].y))
    d, s = _doc(_drept(20, 0, 30, 15))
    _rev(d, s, ax={"tip": "plan", "dir": 1}, unghi=210.0)
    D = dteh.Desen(d)
    c = D.cotele(["fata", "stanga"])
    ok("rotire partiala: raze", sorted(t for t, _g in c["fata"].note) == ["R20", "R30"], str(c["fata"].note))
    ok("  se face plansa", D.fa()[1].incape)

    # ---- doua corpuri, gauri din lateral, piesa montata, multe gauri
    d, s = _doc(_drept(0, 0, 100, 60))
    a = d.extrude(s["id"], (0, 1, 2, 3), 20, "+")
    q = d.adauga_figura(_drept(20, 20, 60, 40) + [_cerc(40, 30, 5)])
    b = d.extrude(q["id"], (0, 1, 2, 3), 30, "+", {"tip": "plan", "cota": 20.0}, False)
    for x in (a, b):
        _gol(d, q, (4,), x["id"], fel="simplu")
    D = dteh.Desen(d)
    dwg, _i = D.fa()
    u = {round(e.pattern.lines[0].angle) for e in _toate(dwg, "HATCH")}
    ok("ansamblul: fiecare corp cu hasura lui", D.ansamblu and len(u) == 2, str(u))
    aprox("  ariile taiate", _aria(D.linii("fata", True)[2]), 90 * 20 + 30 * 30, 1e-3)
    ok("  un singur corp ales", not dteh.Desen(d, b["id"]).ansamblu and np.allclose(dteh.Desen(d, b["id"]).lim[0], (20, 20, 20)))
    d.fise["0"] = {"denumire": "Ansamblu", "numar": "A-7"}
    f = os.path.join(dt, "fisa.m3d")
    d.salveaza(f)
    ok("datele din indicator raman in fisierul piesei", Document.deschide(f).fise == d.fise)
    d, s = _doc(_drept(0, 0, 90, 50))
    a = d.extrude(s["id"], (0, 1, 2, 3), 40, "+")
    g = d.adauga_figura([_cerc(20, 20, 4), _cerc(70, 20, 4)], "XZ")
    for i in (0, 1):
        _gol(d, g, (i,), a["id"], fel="surub", surub="tarod", filet=10, dist=18.0)
    D = dteh.Desen(d)
    c = D.cotele(D.implicite()["vederi"])
    ok("gauri din lateral: vederea principala este cea din fata", (D.T, D.V) == ("fata", "stanga") and
       [t for t, _g in c["fata"].note] == ["2 x M10 x 18 adanc"] and _val(c["fata"].x) == [0, 20, 70, 90], str(c["fata"].x))
    f = os.path.join(dt, "grila.dxf")
    _grila(f)
    d = Document()
    d.importa([f])
    P = sorted(d.schita(d.op(1)).profile, key=lambda p: -p.arie)
    a = d.extrude(1, P[0].cheie, 20, "+")
    cel = [p for p in P[1:] if p.lant[0]["t"] == "S" or p.lant[0]["t"] == "E" or len(p.lant) != 4][:4] + [p for p in P[1:] if len(p.lant) == 4][:2]
    for p in cel:
        _gol(d, d.op(1), p.cheie, a["id"], fel="stanta", drept=5.0, unghi=1.0)
    c = dteh.Desen(d).cotele(["fata", "sus"])["sus"]
    ok("elipsele nu primesc razele arcelor in care au fost trecute", not any(t.split(" x ")[-1].startswith("R") for t, _g in c.note),
       str([t for t, _g in c.note]))

    # ---- ajutatoare
    x = dteh._departeaza([0, 1, 2, 20, 20.5], 4)
    ok("numerele apropiate se departeaza", np.diff(x).min() > 4 - 1e-9 and np.allclose(x[:3], (-3, 1, 5)) and abs(x[3] - 18.25) < 1e-9, str(x))

    # ---- gaura in lateralul unui cilindru extrudat: fara pelicula ramasa la varf
    for dy in (0.37, 1.9):
        d, s = _doc([_cerc(0, 0, 7.3)], "YZ")
        a = d.extrude(s["id"], (0,), 60, "+")
        _gol(d, d.adauga_figura([_cerc(30, dy, 2)]), (0,), a["id"], fel="simplu")
        n = len(solid.fete(d.evalueaza()[0][0]["forma"]))
        ok(f"gaura in lateralul cilindrului, la {profile.nr(dy)} de ax", n == 4, str(n))


def _cota(D, info, v, fel, pts, loc, **k):
    """O cota pusa de mana, ca din fereastra: punctele si locul in coordonatele vederii."""
    return info.plansa.aseaza_cota(dict(v=v, fel=fel, p=[adaosuri.punct(D, v, q) for q in pts], **k), loc)


def _masurat(dwg):
    """Ce scrie pe cote, din blocurile lor."""
    return sorted(e.plain_text() if e.dxftype() == "MTEXT" else e.dxf.text for d in dwg.modelspace().query("DIMENSION")
                  for e in dwg.blocks.get(d.dxf.geometry).query("TEXT MTEXT"))


def _tabel(info):
    return [r.text for r in info.plansa.ad.rand]


def adaos():
    """Originea, tabelul de gauri, cotele puse de mana, stergerea celor automate."""
    d = placa()
    D = dteh.Desen(d)
    simplu, info = D.fa()
    # ---- tabelul
    dwg, i = D.fa(adaos={"tabel": {}})
    t = _tabel(i)
    ok("tabelul de gauri: de la coltul din stanga jos, de sus in jos", t == [
        ("1", "20", "80", "10", "stift"), ("2", "180", "80", "6,8", "M8 x 15 adanc"), ("3", "20", "20", "6,8", "M8 x 15 adanc"),
        ("4", "180", "20", "9", "lamaj Ø14 x 8,6 (M8)")], str(t))
    x = {e.dxf.text for e in _toate(dwg, "TEXT", "TABEL_GAURI")}
    ok("  scris in plansa, cu numerele langa gauri", {"TABEL GAURI", "Nr.", "X", "Y", "Ø", "Observatii", "stift", "X0,Y0"} <= x, str(x))
    ok("  notele gaurilor nu se mai repeta, a conturului ramane", len(_toate(simplu, "TEXT", "COTE")) > len(_toate(dwg, "TEXT", "COTE")) and
       any("5 drept" in e.dxf.text for e in _toate(dwg, "TEXT", "COTE")))
    t = _tabel(D.fa(adaos={"tabel": {"grup": True}})[1])
    ok("  grupat dupa diametru", [q[3] for q in t] == ["10", "9", "6,8", "6,8"] and [q[0] for q in t] == ["1", "2", "3", "4"], str(t))
    p = i.plansa
    c = (p.tab.x, p.tab.y - p.tab.h, p.tab.x + p.tab.w, p.tab.y)
    vz = [(*p.loc[k], p.loc[k][0] + p.v[k].w, p.loc[k][1] + p.v[k].h) for k in p.v]
    ok("  nu acopera vederile si ramane in chenar", i.incape and all(c[2] < v[0] or v[2] < c[0] or c[3] < v[1] or v[3] < c[1] for v in vz) and
       c[0] >= p.cadru[0] and c[3] <= p.cadru[3], f"{c} {vz}")
    i = D.fa(adaos={"tabel": {"loc": [200.0, 100.0], "f": i.format, "nb": 2}}, format=i.format)[1]
    ok("  mutat de mana, sta unde a fost pus", (i.plansa.tab.x, i.plansa.tab.y, i.plansa.tab.nb) == (200.0, 100.0, 2), str(i.plansa.tab))
    # ---- originea
    o = {"sus": adaosuri.punct(D, "sus", (30, 25))}
    ok("originea se leaga de centrul gaurii", o["sus"].get("ref", {}).get("pct") == "centru", str(o))
    dwg, i = D.fa(adaos={"tabel": {}, "origine": o})
    ok("  tabelul se masoara de la ea", [q[1:3] for q in _tabel(i)] == [("0", "60"), ("160", "60"), ("0", "0"), ("160", "0")], str(_tabel(i)))
    x = {e.dxf.text for e in _toate(dwg, "TEXT", "COTE")}
    ok("  si cotele automate", {"-20", "0", "180", "-20", "80"} <= x, str(x))
    q = _toate(dwg, "CIRCLE", "TABEL_GAURI")
    ok("  semnul este in centrul gaurii", len(q) == 1 and np.allclose((q[0].dxf.center.x, q[0].dxf.center.y),
       i.plansa.pe_hartie("sus", (30, 25)) * i.plansa.k, atol=1e-6), str(q and q[0].dxf.center))
    # ---- cotele puse de mana
    m = [_cota(D, info, "sus", "oriz", [(30, 85), (190, 25)], (110, 115)), _cota(D, info, "sus", "vert", [(30, 85), (190, 25)], (220, 50)),
         _cota(D, info, "sus", "alin", [(30, 85), (90, 65)], (60, 90)), _cota(D, info, "sus", "unghi", [(10, 5), (210, 5), (10, 5), (10, 105)], (30, 25)),
         _cota(D, info, "sus", "diam", [(30, 85)], (45, 95), r=5.0), _cota(D, info, "sus", "raza", [(190, 25)], (180, 15), r=7.0),
         _cota(D, info, "fata", "oriz", [(183, 20), (197, 20)], (190, 28))]
    dwg, i = D.fa(cote=False, adaos={"cote": m})
    v = _masurat(dwg)
    ok("cotele puse de mana: valorile", v == sorted(["160", "60", "63,246", "90°", "Ø10", "R7", "Ø14"]), str(v))
    ok("  nimic de semnalat", not i.note and len([q for q in i.plansa.ob if q.cheie[0] == "m"]) == 7, str(i.note))
    dwg, i = D.fa(cote=False, scara=0.2, adaos={"cote": m})
    ok("  aceleasi la alta scara", _masurat(dwg) == v, str(_masurat(dwg)))
    dwg.saveas(os.path.join(adaos.dt, "cote.dxf"))
    ok("  si din fisierul DXF", _masurat(ezdxf.readfile(os.path.join(adaos.dt, "cote.dxf"))) == v)
    s, r = i.plansa.strat(m)
    s2, r2 = i.plansa.strat(m[:2])
    ok("  stratul de pe ecran", len(r.ob) == 7 and r.pierdute == 0 and _masurat(s2) == ["160", "60"], str(_masurat(s2)))
    # ---- cotele automate sterse
    cheie = next(q.cheie for q in info.plansa.ob if q.cheie[:2] == ("n", "sus") and "stift" in q.cheie[2] or q.cheie[0] == "n" and "Ø10" in q.cheie[2])
    dwg, i = D.fa(adaos={"scoase": [list(cheie)]})
    ok("o nota automata stearsa", cheie[2] not in {e.dxf.text for e in _toate(dwg, "TEXT")} and cheie[2] in {e.dxf.text for e in _toate(simplu, "TEXT")},
       str(cheie))
    ok("  restul raman la locul lor", i.scara == info.scara and len(i.plansa.ob) == len(info.plansa.ob) - 1)
    # ---- piesa se modifica
    ad = {"cote": m, "origine": o, "tabel": {}}
    s = d.op(d.op(4)["schita_id"])

    def centru(x):
        e = copy.deepcopy(s["schita"].elemente)
        e[3]["c"] = [x, 85.0]
        s["schita"] = Schita(e, s["schita"].info)
    centru(40.0)
    dwg, i = dteh.Desen(d).fa(cote=False, adaos=ad)
    v = _masurat(dwg)
    ok("gaura mutata cu 10: cotele merg dupa ea", "150" in v and "53,852" in v and "160" not in v and not i.note, f"{v} {i.note}")
    ok("  si tabelul", _tabel(i)[0][1:3] == ("10", "60"), str(_tabel(i)))
    centru(30.0)
    d.sterge(next(q["id"] for q in d.ops if q["tip"] == "gol" and q["fel"] == "stift"))
    dwg, i = dteh.Desen(d).fa(cote=False, adaos=ad)
    ok("gaura stearsa: cotele ei nu se mai arata si se spune", _masurat(dwg) == sorted(["90°", "R7", "Ø14"]) and any("4 cote" in q for q in i.note),
       f"{_masurat(dwg)} {i.note}")
    d.sterge(next(q["id"] for q in d.ops if q["tip"] == "gol" and q["surub"] == "tarod"))
    i = dteh.Desen(d).fa(cote=False, adaos=ad)[1]
    ok("originea ramasa fara gaura: se spune, se masoara de la colt", any("Originea" in q for q in i.note) and _tabel(i)[0][1:3] == ("180", "80"),
       f"{i.note} {_tabel(i)}")
    # ---- piesa rotunda si gauri din lateral
    D = dteh.Desen(flansa())
    i = D.fa(adaos={"tabel": {}})[1]
    ok("flansa: tabelul de la centru", [q[1:4] for q in _tabel(i)][2:4] == [("-42", "0", "9"), ("42", "0", "9")], str(_tabel(i)))
    dwg, i = D.fa(adaos={"tabel": {}, "origine": {"fata": adaosuri.punct(D, "fata", (-60, 0))}})
    ok("  originea din vederea din fata este valabila si de sus", [q[1:3] for q in _tabel(i)][2:4] == [("18", "0"), ("102", "0")], str(_tabel(i)))
    ok("  iar centrul se coteaza de la ea, o data", _masurat(dwg).count("60") == 1, str(_masurat(dwg)))
    d = Document()
    a = d.extrude(d.adauga_figura(_drept(0, 0, 100, 60))["id"], (0, 1, 2, 3), 20, "+")["id"]
    _gol(d, d.adauga_figura([_cerc(20, 30, 5)]), (0,), a, fel="simplu")
    _gol(d, d.adauga_figura([_cerc(30, 10, 3)], "XZ"), (0,), a, fel="simplu")
    D = dteh.Desen(d)
    i = D.fa(vederi=["fata", "sus"], adaos={"tabel": {}})[1]
    ok("gauri pe doua fete: numerotate mai departe, cu numele vederii", [q[:4] for q in _tabel(i)] == [("1", "20", "30", "10"), ("2", "30", "10", "6")] and
       "De sus" in i.plansa.ad.tabel.linii and "Din fata" in i.plansa.ad.tabel.linii and not i.note, f"{_tabel(i)} {i.plansa.ad.tabel.linii} {i.note}")
    i = D.fa(vederi=["sus"], adaos={"tabel": {}})[1]
    ok("  fara vederea din fata, se spune ca lipseste una", len(_tabel(i)) == 1 and any("nu este in tabel" in q for q in i.note), str(i.note))
    ok("fara gauri rotunde nu se face tabel", _fara_gauri())


def _fara_gauri():
    d, s = _doc(_drept(0, 0, 50, 30))
    d.extrude(s["id"], (0, 1, 2, 3), 20, "+")
    return dteh.Desen(d).fa(adaos={"tabel": {}})[1].plansa.tab is None


def cotare(r, w, cap):
    """Tabul Cote, cu mouse-ul."""
    from PySide6 import QtCore, QtGui
    from PySide6.QtTest import QTest
    Qt = QtCore.Qt
    w.a_desen.trigger()
    f = w.f_desen
    f.move(-6000, 0)
    QTest.qWait(50)
    v = f.vizor

    def ec(k, q):
        return v.pe_ecran(f.info.plansa.pe_hartie(k, q)).toPoint()

    def muta(p, b=Qt.NoButton):
        r.app.sendEvent(v, QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(p), QtCore.QPointF(v.mapToGlobal(p)), Qt.NoButton, b,
                                             Qt.NoModifier))

    def clic(k, q):
        p = ec(k, q)
        muta(p)
        QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, p)

    def trage(p, q):
        muta(p)
        QTest.mousePress(v, Qt.LeftButton, Qt.NoModifier, p)
        muta((p + q) / 2, Qt.LeftButton)
        muta(q, Qt.LeftButton)
        QTest.mouseRelease(v, Qt.LeftButton, Qt.NoModifier, q)

    def poza(n):
        if cap:
            f.grab().save(os.path.join(cap, n + ".png"))
    U, fisa = f.a_unelte, f.fisa
    ok("tabul Cote, cu cele sase feluri de cote", [f.taburi.tabText(i) for i in range(2)] == ["Plansa", "Cote"] and
       [U[k].text() for k in adaosuri.FELURI] == ["Orizontala", "Verticala", "Aliniata", "Unghiulara", "Diametru", "Raza"])
    U["oriz"].trigger()
    ok("  unealta deschide tabul si spune ce urmeaza", f.taburi.currentIndex() == 1 and U["oriz"].isChecked() and "primul punct" in f.ajutor.text(),
       f.ajutor.text())
    muta(ec("sus", (30, 85)))
    ok("  punctul de sub mouse, cu coordonatele", v.eticheta.startswith("centru") and "X 20,000" in v.eticheta, v.eticheta)
    clic("sus", (30, 85))
    clic("sus", (190, 25))
    muta(ec("sus", (110, 95)))
    ok("  cota se vede inainte de a fi pusa", _masurat(f.vizor_dwg()) == ["160"] and not fisa().get("cote"), str(fisa().get("cote")))
    poza("72_cota_in_lucru")
    clic("sus", (110, 95))
    ok("cota orizontala pusa", len(fisa()["cote"]) == 1 and fisa()["cote"][0]["fel"] == "oriz" and U["oriz"].isChecked(), str(fisa()))
    clic("sus", (60, 5))
    ok("  linie intreaga dintr-un clic", f.un["m"] is not None and "Clic unde" in f.ajutor.text(), f.ajutor.text())
    QTest.keyClick(f, Qt.Key_Escape)
    ok("  Esc renunta la cota, unealta ramane", f.un and not f.un["m"] and f.isVisible())
    QTest.keyClick(f, Qt.Key_Escape)
    ok("  inca un Esc renunta la unealta, fereastra ramane", f.un is None and f.isVisible() and not U["oriz"].isChecked())
    U["oriz"].trigger()
    clic("sus", (10, 40))
    ok("distanta zero: se spune", "este 0" in f.ajutor.text() and f.un["m"] is None, f.ajutor.text())
    U["unghi"].trigger()
    clic("sus", (60, 5))
    clic("sus", (10, 40))
    clic("sus", (30, 20))
    U["diam"].trigger()
    clic("sus", (35, 85))
    clic("sus", (50, 92))
    U["raza"].trigger()
    clic("sus", (190, 32))
    clic("sus", (175, 38))
    U["vert"].trigger()
    clic("sus", (190, 25))
    clic("sus", (190, 85))
    clic("sus", (165, 55))
    U["alin"].trigger()
    clic("sus", (30, 25))
    clic("sus", (90, 45))
    clic("sus", (55, 45))
    t = _masurat(f.vizor_dwg())
    ok("toate felurile, cu mouse-ul", t == sorted(["160", "90°", "Ø10", "R7", "60", "63,246"]), str(t))
    U["alin"].trigger()
    ok("  acelasi buton opreste unealta", f.un is None and not U["alin"].isChecked())
    inainte = copy.deepcopy(fisa()["cote"])
    trage(ec("sus", (110, 95)), ec("sus", (110, 100)))
    ok("cota mutata prin tragere", abs(fisa()["cote"][0]["loc"][1] - 100) < 0.6 and fisa()["cote"][1:] == inainte[1:], str(fisa()["cote"][0]))
    f.a_undo.trigger()
    ok("  Anuleaza", fisa()["cote"] == inainte)
    f.a_redo.trigger()
    ok("  Refa", fisa()["cote"] != inainte and not f.a_redo.isEnabled())
    f.a_undo.trigger()
    clic("sus", (110, 95))
    ok("clic pe o cota o alege", f.ales == ("m", 0), str(f.ales))
    f.sterge_ales()
    ok("  Del o sterge", len(fisa()["cote"]) == 5)
    f.a_undo.trigger()
    # ---- tabelul, originea
    f.a_tabel.trigger()
    ok("tabelul de gauri din buton", f.a_tabel.isChecked() and f.info.plansa.tab is not None and len(f.info.plansa.ad.rand) == 4)
    U["origine"].trigger()
    clic("sus", (30, 25))
    ok("originea pusa cu un clic", list(fisa()["origine"]) == ["sus"] and f.un is None and _tabel(f.info)[2][1:3] == ("0", "0"), str(fisa().get("origine")))
    poza("73_origine_tabel")
    t = f.info.plansa.tab
    p = v.pe_ecran((t.x + 10, t.y - 8)).toPoint()
    trage(p, p + QtCore.QPoint(-60, 40))
    q = f.info.plansa.tab
    ok("tabelul mutat prin tragere", abs(q.x - (t.x - 60 / v.z)) < 0.05 and abs(q.y - (t.y - 40 / v.z)) < 0.05 and f.a_tloc.isEnabled(), f"{t} {q}")
    f.a_grup.trigger()
    ok("  grupat, ramane unde a fost dus", [x[3] for x in _tabel(f.info)] == ["10", "9", "6,8", "6,8"] and abs(f.info.plansa.tab.x - q.x) < 1e-6)
    f.a_tloc.trigger()
    ok("  inapoi la locul ales de program", abs(f.info.plansa.tab.x - t.x) < 0.01 and f.a_grup.isChecked())
    # ---- stergerea celor automate
    U["sterge"].trigger()
    o = next(x for x in f.info.plansa.ob if x.cheie[0] == "n")
    a, b, _r = o.caps[-1]
    p = v.pe_ecran((a + b) / 2).toPoint()
    muta(p)
    QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, p)
    ok("nota automata stearsa cu un clic", fisa()["scoase"] == [list(o.cheie)] and not any(x.cheie == o.cheie for x in f.info.plansa.ob), str(fisa().get("scoase")))
    ok("  si se poate aduce inapoi", f.a_inapoi.isEnabled() and (f.a_inapoi.trigger() or any(x.cheie == o.cheie for x in f.info.plansa.ob)))
    f.unealta(None)
    # ---- salvarea
    cx = os.path.join(adaos.dt, "cu_cote.dxf")
    f.salveaza_dxf(cx)
    x = ezdxf.readfile(cx)
    ok("DXF-ul salvat are si cotele puse de mana, tabelul si originea", {"R7", "90°", "63,246"} <= set(_masurat(x)) and
       {"TABEL GAURI", "X0,Y0"} <= {e.dxf.text for e in _toate(x, "TEXT", "TABEL_GAURI")}, str(_masurat(x)))
    n = copy.deepcopy(fisa())
    f.asc.click()
    f.accept()
    w.a_desen.trigger()
    f = w.f_desen
    f.move(-6000, 0)
    ok("la redeschidere, totul este la loc", f.fisa()["cote"] == n["cote"] and f.a_tabel.isChecked() and f.asc.isChecked() and len(f.ob_mana) == 6 and
       f.numar.text() == n.get("numar", ""), f.mesaj.text())
    f.accept()


def fereastra(dt, cap):
    from PySide6 import QtCore, QtGui
    from PySide6.QtTest import QTest
    r = Robot(dt, cap)
    w = r.w
    try:
        ok("Desen tehnic: butonul exista si asteapta un corp", w.a_desen.text() == "Desen tehnic" and not w.a_desen.isEnabled())
        w.doc.__dict__.update(placa().__dict__)
        w.reface_tot()
        w.doc.modificat = False
        ok("  cu un corp, este activ", w.a_desen.isEnabled())
        w.a_desen.trigger()
        f = w.f_desen
        f.move(-6000, 0)
        QTest.qWait(50)
        ok("fereastra se deschide cu plansa gata", f.isVisible() and f.foaie is not None and f.info.incape, f.mesaj.text())
        ok("  bifele sunt cele propuse", f.ved["fata"].isChecked() and f.ved["sus"].isChecked() and not f.ved["stanga"].isChecked() and
           f.sect.isChecked() and not f.asc.isChecked())
        ok("  numai privita, piesa nu este modificata", not w.doc.modificat and not w.doc.fise)

        def poza(n):
            if cap:
                f.grab().save(os.path.join(cap, n + ".png"))
        poza("70_desen_tehnic")
        f.sect.click()
        ok("fara sectiune", not _toate(f.dwg, "HATCH"))
        f.sect.click()
        ok("cu sectiune", len(_toate(f.dwg, "HATCH")) > 0)
        f.ved["fata"].click()
        ok("fara vederea sectionata, sectiunea nu se poate bifa", not f.sect.isEnabled())
        f.ved["fata"].click()
        ok("  si revine", f.sect.isEnabled() and len(_toate(f.dwg, "HATCH")) > 0)
        f.format.setCurrentIndex(f.format.findData("A2"))
        ok("formatul A2", f.info.format == "A2" and f.foaie.w == 594)
        f.scara.setCurrentIndex(f.scara.findData(5))
        ok("scara prea mare: se spune", "nu incap" in f.mesaj.text(), f.mesaj.text())
        f.format.setCurrentIndex(0)
        f.scara.setCurrentIndex(0)
        f.material.setCurrentText("Cupru")
        QTest.keyClicks(f.numar, "MT-42")
        f.desenat.selectAll()
        QTest.keyClicks(f.desenat, "Proba")
        QTest.qWait(600)
        t = {e.dxf.text for e in _toate(f.dwg, "TEXT")}
        m = profile.nr(w.doc.volum_corp(w.doc.evalueaza()[0][0]) / 1e6 * 8.96, 3) + " kg"
        ok("indicatorul se completeaza; masa din densitate", {"MT-42", "Cupru", "Proba", m} <= t and f.masa.text() == m, f"{m} {f.masa.text()}")
        ok("  datele raman in piesa, numele pe calculator", w.doc.modificat and list(w.doc.fise.values())[0]["numar"] == "MT-42" and
           w.setari.value("desenat") == "Proba" and "Proba" not in str(w.doc.fise))
        poza("71_desen_indicator")
        z = f.vizor.z
        q = QtCore.QPointF(300, 200)
        inainte = (q - f.vizor.o) / z
        r.app.sendEvent(f.vizor, QtGui.QWheelEvent(q, QtCore.QPointF(f.vizor.mapToGlobal(q.toPoint())), QtCore.QPoint(), QtCore.QPoint(0, 120),
                                                   QtCore.Qt.NoButton, QtCore.Qt.NoModifier, QtCore.Qt.NoScrollPhase, False))
        dupa = (q - f.vizor.o) / f.vizor.z
        ok("rotita mareste spre cursor", f.vizor.z > z and abs(inainte.x() - dupa.x()) + abs(inainte.y() - dupa.y()) < 1e-6)
        f.vizor.potriveste()
        ok("  dublu-clic: toata foaia", abs(f.vizor.z - z) < 1e-9)
        cx, cp = os.path.join(dt, "iesire.dxf"), os.path.join(dt, "iesire.pdf")
        f.salveaza_dxf(cx)
        f.salveaza_pdf(cp)
        ok("se salveaza DXF", os.path.exists(cx) and any(e.dxf.text == "MT-42" for e in ezdxf.readfile(cx).modelspace().query("TEXT")))
        from PySide6 import QtPdf
        p = QtPdf.QPdfDocument()
        p.load(cp)
        s = p.pagePointSize(0)
        ok("se salveaza PDF, o pagina de marimea formatului", p.pageCount() == 1 and abs(s.width() / 72 * 25.4 - f.info.w) < 0.5 and
           abs(s.height() / 72 * 25.4 - f.info.h) < 0.5, f"{s} {f.info}")
        ec = f.foaie.imagine(3)
        im = QtGui.QImage(ec.size(), QtGui.QImage.Format_RGB32)
        im.fill(QtCore.Qt.white)                 # pagina PDF are fondul transparent
        z = QtGui.QPainter(im)
        z.drawImage(0, 0, p.render(0, ec.size()))
        z.end()

        def negru(i, x0, y0, x1, y1):
            return sum(QtGui.QColor(i.pixel(x, y)).lightness() < 160 for x in range(x0, x1) for y in range(y0, y1))
        zona = (round((f.info.w - 190) * 3) - 6, round((f.info.h - 50) * 3) - 6, round((f.info.w - 10) * 3) + 6, round((f.info.h - 10) * 3) + 6)
        a, b = negru(im, *zona), negru(ec, *zona)
        ok("  PDF-ul arata ca pe ecran", b > 2000 and 0.6 < a / b < 1.7, f"{a} {b}")
        del p
        f.accept()
        QTest.qWait(30)
        ok("dupa inchidere, piesa apare modificata in titlu", w.windowTitle().startswith("*"), w.windowTitle())
        w.a_desen.trigger()
        w.f_desen.move(-6000, 0)
        ok("la redeschidere, datele sunt cele scrise", w.f_desen.numar.text() == "MT-42" and w.f_desen.material.currentText() == "Cupru")
        w.f_desen.accept()
        adaos.dt = dt
        cotare(r, w, cap)
        for o in w.doc.ops:
            if o["tip"] == "extrude":
                o["vizibil"] = False
        w.reface_tot()
        ok("fara corpuri vizibile, butonul nu este activ", not w.a_desen.isEnabled())
    finally:
        w.doc.modificat = False
        w.close()
