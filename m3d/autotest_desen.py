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
from . import profile, sectiuni, solid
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
    vederi_noi()
    partiale()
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
    _v, _a, has = D.linii("fata", sectiuni.automata(D))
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
    aprox("  aria sectiunii", _aria(D.linii("fata", sectiuni.automata(D))[2]), 2 * (50 * 12 + 15 * 28) - 2 * 9 * 12, 1e-3)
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
    aprox("  ariile taiate", _aria(D.linii("fata", sectiuni.automata(D))[2]), 90 * 20 + 30 * 30, 1e-3)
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
    return info.plansa.aseaza_cota(dict(v=v, fel=fel, p=[adaosuri.punct(D, info.plansa.baza(v), q) for q in pts], **k), loc)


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


def texte(f, v, U, muta, trage, poza):
    """Textele scrise pe foaie."""
    from PySide6 import QtCore
    from PySide6.QtTest import QTest
    Qt, fisa = QtCore.Qt, f.fisa

    def clic(p):
        muta(p)
        QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, p)
    p = v.pe_ecran((60, 40)).toPoint()
    U["text"].trigger()
    ok("unealta Text", "inceapa textul" in f.ajutor.text() and f.taburi.currentIndex() == 1, f.ajutor.text())
    clic(p)
    c = v.caseta
    ok("  clic pe foaie: caseta se deschide acolo", c is not None and c.isVisible() and abs(c.x() - p.x()) < 8 and f.un is None)
    QTest.keyClicks(c, "Muchiile tesite 1 x 45")
    QTest.keyClick(c, Qt.Key_Return)
    QTest.keyClicks(c, "Calit 58")
    poza("78_text")
    n = f.info
    c.inchide()
    t = fisa().get("texte") or [{}]
    ok("  textul pus, cu doua randuri", len(t) == 1 and t[0].get("t") == "Muchiile tesite 1 x 45\nCalit 58" and t[0]["h"] == 5 and v.caseta is None, str(t))
    ok("  plansa nu se reface", f.info is n and f.ob_mana[-1].cheie == ("w", 0) and [e.dxf.text for e in _toate(f.vizor_dwg(), "TEXT", "TEXT")][-1] == "Calit 58")
    q = v.pe_ecran((t[0]["loc"][0] + 8, t[0]["loc"][1] - 2.5)).toPoint()
    QTest.mouseDClick(v, Qt.LeftButton, Qt.NoModifier, q)
    c = v.caseta
    ok("dublu-clic pe text: se modifica", c is not None and c.toPlainText().startswith("Muchiile"))
    c.setPlainText("Muchiile tesite 1 x 45°\nCalit 58 HRC")
    QTest.keyClick(c, Qt.Key_Return, Qt.ControlModifier)
    ok("  Ctrl+Enter = gata", fisa()["texte"][0]["t"].endswith("HRC") and f.isVisible(), str(fisa()["texte"]))
    a = fisa()["texte"][0]["loc"]
    trage(q, q + QtCore.QPoint(50, -30))
    b = fisa()["texte"][0]["loc"]
    ok("textul se muta prin tragere", abs(b[0] - a[0] - 50 / v.z) < 0.05 and abs(b[1] - a[1] - 30 / v.z) < 0.05, f"{a} {b}")
    clic(q + QtCore.QPoint(50, -30))
    f.a_marimi[3.5].trigger()
    ok("  marimea din meniu", fisa()["texte"][0]["h"] == 3.5 and f.ales == ("w", 0) and f.h_text == 5 and f.a_marimi[3.5].isChecked(), str(fisa()["texte"]))
    f.sterge_ales()
    ok("  Del il sterge, Anuleaza il aduce", not fisa().get("texte") and (f.a_undo.trigger() or len(fisa()["texte"]) == 1))
    U["text"].trigger()
    clic(v.pe_ecran((60, 80)).toPoint())
    QTest.keyClicks(v.caseta, "x")
    QTest.keyClick(v.caseta, Qt.Key_Escape)
    ok("  Esc renunta la ce s-a scris, fereastra ramane", len(fisa()["texte"]) == 1 and v.caseta is None and f.isVisible())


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
    texte(f, v, U, muta, trage, poza)
    # ---- salvarea
    cx = os.path.join(adaos.dt, "cu_cote.dxf")
    f.salveaza_dxf(cx)
    x = ezdxf.readfile(cx)
    ok("DXF-ul salvat are si cotele puse de mana, tabelul si originea", {"R7", "90°", "63,246"} <= set(_masurat(x)) and
       {"TABEL GAURI", "X0,Y0"} <= {e.dxf.text for e in _toate(x, "TEXT", "TABEL_GAURI")}, str(_masurat(x)))
    ok("  si textele", [e.dxf.text for e in _toate(x, "TEXT", "TEXT")] == ["Muchiile tesite 1 x 45°", "Calit 58 HRC"], str([e.dxf.text for e in _toate(x, "TEXT", "TEXT")]))
    n = copy.deepcopy(fisa())
    f.asc.click()
    f.accept()
    w.a_desen.trigger()
    f = w.f_desen
    f.move(-6000, 0)
    ok("la redeschidere, totul este la loc", f.fisa()["cote"] == n["cote"] and f.a_tabel.isChecked() and f.asc.isChecked() and len(f.ob_mana) == 7 and
       f.numar.text() == n.get("numar", ""), f.mesaj.text())
    f.accept()


def _sec(D, i, v, P, **k):
    return dict(id=i, v=v, p=[adaosuri.punct(D, v, q) for q in P], **k)


def _det(D, i, v, c, r, s=None, k=None):
    return dict(id=i, v=v, c=adaosuri.punct(D, k or v, c), r=r, s=s)


def vederi_noi():
    """Traseul de sectionare si detaliile."""
    d = placa()
    D = dteh.Desen(d)
    # ---- in trepte
    s = sectiuni.traseu(D, "sus", [(30, 85), (110, 55), (190, 25)])
    w = [round(-q[2], 3) for q in s.drum]        # spre privitor = -Y
    ok("traseu prin trei gauri: treptele le pune programul", s.t == "fata" and s.ort and w == [85, 55, 25], str(s.drum))
    zone = [shapely.Polygon(f.pts[:, :2]) for f in D.f if f.fel == "gol"]
    ok("  pe langa gauri", all(z.distance(shapely.LineString([(q[1], 0), (q[1], 110)])) > 1 for q in s.drum[:-1] for z in zone), str(s.drum))
    A = _aria(sectiuni.taie(D, s)[1])
    con = math.tan(math.radians(1))
    aprox("  aria taiata", A, 200 * 20 - 10 * 20 - (40 * 20 + 15 * 15 * con) - (14 * 8.6 + 9 * 11.4), 0.05)
    ok("  de la dreapta la stanga este acelasi traseu", sectiuni.traseu(D, "sus", [(190, 25), (110, 55), (30, 85)]).cheie == s.cheie)
    dwg, i = D.fa(adaos={"sectiuni": [_sec(D, 1, "sus", [(30, 85), (110, 55), (190, 25)])]})
    x = [e.dxf.text for e in _toate(dwg, "TEXT", "SECTIUNE")]
    ok("  tine locul celei puse de program", sorted(x) == ["A", "A", "A - A"] and list(i.plansa.v) == ["fata", "sus"] and
       i.plansa.sec["fata"].id == 1, str(x))
    dwg, i = D.fa(adaos={"sectiuni": [_sec(D, 1, "sus", [(190, 25), (190, 85)])]})
    ok("traseu pe Y: sectiunea vine in locul vederii din stanga", {"A - A", "B - B"} <= {e.dxf.text for e in _toate(dwg, "TEXT", "SECTIUNE")} and
       "stanga" in i.plansa.v and i.plansa.sec["stanga"].id == 1 and i.incape, str(list(i.plansa.v)))
    aprox("  aria ei", _aria(D.linii("stanga", i.plansa.sec["stanga"])[2]), 100 * 20 - (14 * 8.6 + 9 * 11.4) - 6.8 * 15, 0.01)
    ad = {"sectiuni": [_sec(D, 1, "sus", [(30, 25), (190, 25)], sep=True)]}
    dwg, i = D.fa(adaos=ad)
    p = i.plansa
    cut = lambda k: (*p.loc[k], p.loc[k][0] + p.v[k].w, p.loc[k][1] + p.v[k].h)
    c = cut("s:1")
    ok("sectiune pe vedere noua, fara sa acopere altceva", "s:1" in p.v and i.incape and
       all(c[2] < v[0] or v[2] < c[0] or c[3] < v[1] or v[3] < c[1] for v in map(cut, ("fata", "sus"))), str(c))
    q = [p.urma(x).lit[0] for x in p.v["sus"].urme]
    ok("  doua trasee cu acelasi capat: literele nu se suprapun", len(q) == 2 and np.hypot(*(q[0] - q[1])) * i.scara > 5, str(q))
    m = _cota(D, i, "s:1", "oriz", [(30, 20), (190, 20)], (110, 30))
    ok("  se poate cota", "160" in _masurat(D.fa(cote=False, adaos={**ad, "cote": [m]})[0]))
    # ---- ce nu merge
    for pct, t in (([(30, 85), (190, 25), (110, 55)], "intoarce"), ([(30, 25)], "doua puncte"), ([(0, 300), (200, 300)], "nu trece prin piesa")):
        try:
            sectiuni.traseu(D, "sus", pct)
            r = ""
        except solid.EroareSolid as e:
            r = str(e)
        ok(f"traseu gresit: {t}", t in r, r)
    i = D.fa(vederi=["fata"], adaos={"sectiuni": [_sec(D, 1, "sus", [(30, 25), (190, 25)])]})[1]
    ok("fara vederea cu traseul, se spune", any("traseul nu este bifata" in q for q in i.note), str(i.note))
    # ---- bucati oblice
    s = sectiuni.traseu(D, "sus", [(30, 85), (190, 25)], True)
    L = math.hypot(160, 60)
    P = [q for q, _f in sectiuni.axe(D, s)]
    ok("traseu oblic: distanta dintre gauri este cea adevarata", not s.ort and len(P) == 2 and abs(abs(P[1][0][0] - P[0][0][0]) - L) < 1e-6, str(P))
    F = dteh.Desen(flansa())
    c = lambda a: (42 * math.cos(math.radians(a)), 42 * math.sin(math.radians(a)))
    dwg, i = F.fa(adaos={"sectiuni": [_sec(F, 1, "sus", [c(120), (0, 0), c(0)], obl=True)]})
    s = i.plansa.sec["fata"]
    ok("flansa, traseu frant in centru: rotit in planul vederii, in locul ei", s.id == 1 and not s.ort and
       sorted(round(float(q[0][0]), 3) for q, _f in sectiuni.axe(F, s)) == [-42, 0, 42], str(i.note))
    aprox("  aria: ca prin doua gauri fata in fata", _aria(F.linii("fata", s)[2]), 2 * (50 * 12 + 15 * 28) - 2 * 9 * 12, 0.05)
    ok("  cotele raman cele adevarate", {"12", "20", "40", "50", "120"} <= {v.strip("Ø") for v in _masurat(dwg)}, str(_masurat(dwg)))
    # ---- detaliul
    L = [("L", np.array([-10.0, 0]), np.array([10.0, 0])), ("A", np.zeros(2), 5.0, 0.0, 360.0), ("P", np.array([[-10.0, 1], [0, 1], [10, 1]]))]
    r = sectiuni.decupeaza(L, np.zeros(2), 4.0)
    ok("decuparea in cerc", len(r) == 2 and abs(r[0][2][0] - 4) < 1e-9 and abs(r[1][1][-1][0] - math.sqrt(15)) < 1e-9, str(r))
    r = sectiuni.decupeaza(L[1:2], np.array([5.0, 0]), 2.0)
    q = [e[1] + e[2] * np.array([math.cos(math.radians(a)), math.sin(math.radians(a))]) for e in r for a in e[3:5]]
    ok("  arcul se opreste pe cerc", q and all(abs(np.hypot(*(z - (5, 0))) - 2) < 1e-9 for z in q if abs(z[1]) > 1e-6) and
       abs(sum(e[4] - e[3] for e in r) - 4 * math.degrees(math.asin(0.2))) < 1e-9, str(r))
    ad = {"detalii": [_det(D, 1, "fata", (130, 17), 6), _det(D, 2, "sus", (190, 25), 9, 5)]}
    dwg, i = D.fa(adaos=ad)
    p = i.plansa
    x = {e.dxf.text for e in _toate(dwg, "TEXT", "SECTIUNE")}
    ok("detalii: titlu, litera, scara", {"Detaliu B  (5:1)", "Detaliu C  (5:1)", "B", "C"} <= x and i.incape, str(x))
    ok("  marit fata de plansa", abs(p.v["d:1"].f * i.scara - 5) < 1e-9 and abs(p.v["d:1"].w - 60) < 1e-6, f"{p.v['d:1'].f} {i.scara}")
    a, b = np.array(cut("d:2")[:2]), np.array(cut("d:2")[2:])
    r = sorted({round(e.dxf.radius * i.scara, 3) for e in _toate(dwg, "CIRCLE") if np.all(np.array(e.dxf.center)[:2] * i.scara > a) and
                np.all(np.array(e.dxf.center)[:2] * i.scara < b)})
    ok("  cercurile din el", r == [22.5, 35, 45], str(r))
    ok("  linia marita nu este pe stratul conturului", not any(np.all(np.array(e.dxf.center)[:2] * i.scara > a) and
       np.all(np.array(e.dxf.center)[:2] * i.scara < b) for e in _toate(dwg, "CIRCLE", "CONTUR")))
    m = [_cota(D, i, "d:1", "vert", [(130, 20), (130, 15)], (134, 17)), _cota(D, i, "d:2", "diam", [(190, 25)], (197, 33), r=7.0),
         _cota(D, i, "d:2", "raza", [(190, 25)], (183, 16), r=4.5)]
    dwg, i = D.fa(cote=False, adaos={**ad, "cote": m})
    ok("  cota pusa pe el spune marimea adevarata", _masurat(dwg) == sorted(["5", "Ø14", "R4,5"]) and not i.note, f"{_masurat(dwg)} {i.note}")
    dwg, i = D.fa(cote=False, scara=0.5, adaos={**ad, "cote": m})
    ok("  la alta scara a plansei, la fel", _masurat(dwg) == sorted(["5", "Ø14", "R4,5"]) and abs(i.plansa.v["d:1"].f - 10) < 1e-9)
    i = D.fa(adaos={"detalii": [{**ad["detalii"][0], "loc": [250.0, 100.0], "f": i.format}]}, format=i.format)[1]
    ok("  dus de mana, sta unde a fost pus", tuple(i.plansa.loc["d:1"]) == (250.0, 100.0))
    ad = {"sectiuni": [_sec(D, 1, "sus", [(30, 25), (190, 25)], sep=True)], "detalii": [_det(D, 1, "s:1", (190, 14), 10, k="fata")]}
    ok("detaliu pe o sectiune noua", {"s:1", "d:1"} <= set(D.fa(adaos=ad)[1].plansa.v))
    i = D.fa(vederi=["fata"], adaos={"detalii": [_det(D, 1, "sus", (190, 25), 9)]})[1]
    ok("  fara vederea lui, se spune", any("Un detaliu nu se arata" in q for q in i.note), str(i.note))
    # ---- cotele puse de la coada la cap
    i = D.fa()[1]
    dwg = D.fa(cote=False, adaos={"cote": [_cota(D, i, "fata", "vert", [(210, 20), (210, 0)], (220, 10))]})[0]
    q = [e for d in _toate(dwg, "DIMENSION") for e in dwg.blocks.get(d.dxf.geometry).query("LINE") if abs(e.dxf.start.x - e.dxf.end.x) < 1e-6]
    ok("cota de sus in jos: sagetile raman intre linii", len(q) == 1 and abs(q[0].dxf.start.y - q[0].dxf.end.y) < 20, str([(e.dxf.start, e.dxf.end) for e in q]))
    # ---- piesa se modifica
    ad = {"sectiuni": [_sec(D, 1, "sus", [(30, 85), (190, 25)])]}
    s = d.op(d.op(4)["schita_id"])
    e = copy.deepcopy(s["schita"].elemente)
    e[3]["c"] = [40.0, 75.0]
    s["schita"] = Schita(e, s["schita"].info)
    t = dteh.Desen(d).fa(adaos=ad)[1].plansa.sec["fata"]
    ok("gaura mutata: traseul merge dupa ea", round(-t.drum[0][2], 3) == 75, str(t.drum))


def _lung(els):
    return sum(float(np.hypot(*(e[2] - e[1]))) if e[0] == "L" else e[2] * math.radians(e[4] - e[3]) if e[0] == "A" else
               float(np.hypot(*np.diff(e[1], axis=0).T).sum()) for e in els)


def _par(i, v, P, pt=None):
    return dict(id=i, v=v, p=[list(map(float, p)) for p in P], pt=pt)


def partiale():
    """Sectiunile partiale: contur tras de mana si traseu numai intre capete."""
    z = sectiuni.contur([(0, 0), (10, -1), (11, 8), (5, 12), (-1, 7)])
    L = [("L", np.array([-20.0, 5]), np.array([30.0, 4])), ("A", np.array([5.0, 5]), 6.0, 0.0, 360.0), ("A", np.array([9.0, 5]), 5.0, 200.0, 400.0),
         ("P", np.array([[-10.0, 1], [0, 3], [10, 1], [14, 20]])), ("L", np.array([40.0, 0]), np.array([50.0, 0])),
         ("L", np.array([3.0, 3]), np.array([5.0, 5]))]
    a, b = sectiuni.imparte(L, z)
    ok("impartirea dupa zona: nimic pierdut, nimic dublat", abs(_lung(a) + _lung(b) - _lung(L)) < 1e-6 and len(a) > 4 and len(b) > 4)
    mij = lambda e: (e[1] + e[2]) / 2 if e[0] == "L" else e[1] + e[2] * np.array([math.cos(t := math.radians((e[3] + e[4]) / 2)), math.sin(t)]) \
        if e[0] == "A" else (e[1][0] + e[1][1]) / 2
    ok("  fiecare de partea ei", all(z.buffer(1e-6).contains(shapely.Point(*mij(e))) for e in a) and
       not any(z.buffer(-1e-6).contains(shapely.Point(*mij(e))) for e in b))
    d = placa()
    D = dteh.Desen(d)
    K = [(20, -3), (17, 8), (22, 24), (38, 23), (44, 10), (39, -4)]
    z = sectiuni.contur(K)
    piesa = shapely.box(10, 0, 210, 20)
    dwg, i = D.fa(adaos={"partiale": [_par(1, "fata", K)]})
    p = i.plansa
    A = lambda k: _aria(sectiuni.compune(D, k, p.v[k].sec, p.v[k].rup)[2])
    aprox("contur pe vederea din fata: aria hasurata", A("fata"), z.intersection(piesa).difference(shapely.box(26.6, 5, 33.4, 20)).area, 0.05)
    x = {e.dxf.text for e in _toate(dwg, "TEXT", "SECTIUNE")}
    ok("  fara litere si fara sectiunea intreaga a programului", not x and "fata" not in p.sec and i.incape, str(x))
    vaz, _a, _h, br = sectiuni.compune(D, "fata", None, p.v["fata"].rup)
    ok("  in afara lui vederea este neschimbata", abs(_lung(sectiuni.imparte(vaz, z)[1]) - _lung(sectiuni.imparte(D.linii("fata", None)[0], z)[1])) < 1e-6)
    ok("  linia de ruptura: in stanga si in dreapta gaurii, numai pe piesa", len(br) == 2 and
       all(piesa.buffer(1e-3).contains(shapely.LineString(e[1])) for e in br), str(len(br)))
    ok("  gaurile de la alta adancime se stiu", sectiuni.adancimi(D, "fata", z) == [-25, -85], str(sectiuni.adancimi(D, "fata", z)))
    n = {k: len(_toate(dwg, k, "FILET")) for k in ("ARC", "LINE")}
    ok("  filetul gaurii taiate", n["LINE"] == 2, str(n))
    pt = {"v": "sus", **adaosuri.punct(D, "sus", (30, 85))}
    dwg, i = D.fa(adaos={"partiale": [_par(1, "fata", K, pt)]})
    p = i.plansa
    aprox("  planul ales pe vederea de sus: prin stift", A("fata"), z.intersection(piesa).difference(shapely.box(25, 0, 35, 20)).area, 0.05)
    K2 = [(176, -3), (173, 9), (178, 24), (203, 23), (204, 8), (200, -3)]
    dwg, i = D.fa(adaos={"partiale": [_par(1, "fata", K), _par(2, "fata", K2)]})
    p = i.plansa
    m = _cota(D, i, "fata", "vert", [(197, 20), (197, 11.4)], (212, 15))
    dwg, i = D.fa(cote=False, adaos={"partiale": [_par(1, "fata", K), _par(2, "fata", K2)], "cote": [m]})
    p = i.plansa
    aprox("doua contururi pe aceeasi vedere", A("fata"), z.intersection(piesa).difference(shapely.box(26.6, 5, 33.4, 20)).area + sectiuni.contur(K2)
          .intersection(piesa).difference(shapely.box(183, 11.4, 197, 20)).difference(shapely.box(185.5, 0, 194.5, 12)).area, 0.05)
    ok("  se coteaza ce se vede in ele", _masurat(dwg) == ["8,6"], str(_masurat(dwg)))
    ag = p._agatari("fata")
    ok("  capetele de la linia de ruptura nu sunt puncte ale piesei", not any(f == "capat" and r.zona.exterior.distance(shapely.Point(*q)) < 1e-4
       for q, f in zip(ag.P, ag.fel) for r in p.v["fata"].rup))
    z0 = sectiuni.contur([(150, -5), (150, 30), (165, 30), (165, -5)])
    ok("contur fara gauri: planul prin mijloc", not sectiuni.adancimi(D, "fata", z0) and
       sectiuni.partiala(D, _par(1, "fata", [(150, -5), (150, 30), (165, 30), (165, -5)])).sec.drum[0][2] == -55)
    for P, t in (([(0, 0), (9, 0)], "trei puncte"), ([(0, 0), (10, 10), (10, 0), (0, 10)], "taie singur"), ([(300, 0), (310, 0), (305, 9)], "nu este pe piesa")):
        try:
            sectiuni.partiala(D, _par(1, "fata", P))
            r = ""
        except solid.EroareSolid as e:
            r = str(e)
        ok(f"contur gresit: {t}", t in r, r)
    i = D.fa(vederi=["sus"], adaos={"partiale": [_par(1, "fata", K)]})[1]
    ok("fara vederea lui, se spune", any("partiala nu se arata" in q for q in i.note), str(i.note))
    # ---- traseul numai intre capete
    s = _sec(D, 1, "sus", [(110, 55), (190, 25)], cap=True)
    dwg, i = D.fa(adaos={"sectiuni": [s]})
    p = i.plansa
    x = sorted(e.dxf.text for e in _toate(dwg, "TEXT", "SECTIUNE"))
    ok("traseu numai intre capete: partial, in vederea din fata", x == ["A", "A", "A - A"] and "fata" not in p.sec and len(p.v["fata"].rup) == 1, str(x))
    a, b = p.v["fata"].rup[0].sec.capete
    ok("  se opreste dupa gauri, nu in ele", 80 < a[0] < 90 and 197 < b[0] < 205, f"{a} {b}")
    vaz = sectiuni.compune(D, "fata", None, p.v["fata"].rup)[0]
    ok("  restul se vede din afara", abs(_lung(sectiuni.imparte(vaz, shapely.box(0, -9, 79, 30))[0]) - 158) < 1e-6)
    i = D.fa(adaos={"sectiuni": [{**s, "sep": True}]})[1]
    p = i.plansa
    ok("  pe vedere noua: numai bucata taiata", "s:1" in p.v and 110 < p.v["s:1"].w * i.scara < 125 and i.incape, str(p.v["s:1"].w))
    i = D.fa(adaos={"sectiuni": [_sec(D, 1, "sus", [(30, 85), (110, 55)], cap=True, obl=True)]})[1]
    ok("  si oblic", "s:1" in i.plansa.v and i.incape and i.plansa.v["s:1"].sec.zona is not None)
    i = D.fa(adaos={"sectiuni": [_sec(D, 1, "sus", [(0, 25), (220, 25)], cap=True)]})[1]
    ok("  cu capetele in afara piesei este sectiune intreaga", "fata" in i.plansa.sec and i.plansa.sec["fata"].zona is None)


def mouse_vederi(r, w, cap):
    """Tabul Vederi, cu mouse-ul."""
    from PySide6 import QtCore, QtGui
    from PySide6.QtTest import QTest
    Qt = QtCore.Qt
    w.doc.fise.clear()
    w.a_desen.trigger()
    f = w.f_desen
    f.move(-6000, 0)
    QTest.qWait(50)
    v, U, fisa = f.vizor, f.a_unelte, f.fisa

    def ec(k, q):
        return v.pe_ecran(f.info.plansa.pe_hartie(k, q)).toPoint()

    def muta(p, b=Qt.NoButton):
        r.app.sendEvent(v, QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(p), QtCore.QPointF(v.mapToGlobal(p)), Qt.NoButton, b,
                                             Qt.NoModifier))

    def clic(p, b=Qt.LeftButton):
        muta(p)
        QTest.mouseClick(v, b, Qt.NoModifier, p)

    def titlu(k):
        a, b, _r = next(o for o in f.info.plansa.ob if o.cheie == ("e", k)).caps[0]
        return v.pe_ecran((a + b) / 2).toPoint()
    U["traseu"].trigger()
    ok("tabul Vederi, unealta Traseu sectiune", f.taburi.tabText(f.taburi.currentIndex()) == "Vederi" and "primul punct" in f.ajutor.text(),
       f.ajutor.text())
    clic(ec("sus", (30, 85)))
    muta(ec("sus", (190, 25)))
    ok("  traseul se vede, cu treapta, inainte de a fi gata", any(s[0] == "frant" and len(s[1]) == 4 for s in v.semne), str(v.semne))
    if cap:
        f.grab().save(os.path.join(cap, "74_traseu.png"))
    clic(ec("sus", (190, 25)))
    clic(ec("sus", (110, 55)))
    ok("  un punct inapoi nu se ia, se spune", len(f.un["p"]) == 2 and "intoarce" in f.ajutor.text(), f.ajutor.text())
    clic(ec("sus", (150, 50)), Qt.RightButton)
    ok("  clic dreapta: sectiunea este gata", f.un is None and len(fisa()["sectiuni"]) == 1 and f.info.plansa.sec["fata"].id == 1)
    ok("  bifa sectiunii programului asteapta", not f.sect.isEnabled())
    f.a_undo.trigger()
    ok("  Anuleaza o scoate", not fisa().get("sectiuni") and f.info.plansa.sec["fata"].id is None and f.sect.isEnabled())
    f.a_redo.trigger()
    f.a_separat.setChecked(True)
    U["traseu"].trigger()
    clic(ec("sus", (30, 25)))
    clic(ec("sus", (190, 25)))
    QTest.keyClick(f, Qt.Key_Return)
    f.a_separat.setChecked(False)
    ok("Enter termina; a doua, pe vedere noua", [m["id"] for m in fisa()["sectiuni"]] == [1, 2] and "s:2" in f.info.plansa.v and f.isVisible())
    # ---- detaliul
    U["detaliu"].trigger()
    clic(ec("fata", (197, 15)))
    muta(ec("fata", (203, 15)))
    ok("detaliu: cercul se vede cu raza lui", v.eticheta.startswith("R ") and v.semne[-1][0] == "arc", v.eticheta)
    clic(ec("fata", (203, 15)))
    ok("  al doilea clic il pune pe plansa", len(fisa()["detalii"]) == 1 and "d:1" in f.info.plansa.v and abs(fisa()["detalii"][0]["r"] - 6) < 0.6,
       str(fisa().get("detalii")))
    U["detaliu"].trigger()
    clic(ec("sus", (60, 95)))
    clic(ec("sus", (62, 95)))
    ok("  cerc fara nimic in el: se spune", len(fisa()["detalii"]) == 1 and "nu este nimic" in f.ajutor.text(), f.ajutor.text())
    f.unealta(None)
    a = f.info.plansa.loc["d:1"]
    p = titlu("d:1")
    muta(p)
    QTest.mousePress(v, Qt.LeftButton, Qt.NoModifier, p)
    q = p + QtCore.QPoint(15, 30)
    muta(p + QtCore.QPoint(7, 15), Qt.LeftButton)
    muta(q, Qt.LeftButton)
    QTest.mouseRelease(v, Qt.LeftButton, Qt.NoModifier, q)
    b = f.info.plansa.loc["d:1"]
    ok("detaliul se muta tragand de titlu", abs(b[0] - a[0] - 15 / v.z) < 0.1 and abs(b[1] - a[1] + 30 / v.z) < 0.1, f"{a} {b}")
    clic(titlu("d:1"))
    f.a_scari[10].trigger()
    ok("  scara lui din meniu", fisa()["detalii"][0]["s"] == 10 and "(10:1)" in f.info.plansa.v["d:1"].text)
    U["vert"].trigger()
    clic(ec("d:1", (197, 20)))
    clic(ec("d:1", (197, 11.4)))
    clic(ec("d:1", (199, 15)))
    ok("  cota pe detaliu, la marimea adevarata", _masurat(f.vizor_dwg()) == ["8,6"], str(_masurat(f.vizor_dwg())))
    f.unealta(None)
    if cap:
        f.taburi.setCurrentIndex(2)
        f.grab().save(os.path.join(cap, "75_detaliu.png"))
    cx = os.path.join(adaos.dt, "cu_detaliu.dxf")
    f.salveaza_dxf(cx)
    x = ezdxf.readfile(cx)
    ok("  in DXF-ul salvat", "8,6" in _masurat(x) and any("Detaliu" in e.dxf.text for e in _toate(x, "TEXT")))
    U["sterge"].trigger()
    clic(titlu("d:1"))
    ok("detaliul sters, cu cota lui", not fisa().get("detalii") and not fisa().get("cote"))
    clic(titlu("s:2"))
    ok("  si sectiunea de pe vedere noua", [m["id"] for m in fisa()["sectiuni"]] == [1] and "s:2" not in f.info.plansa.v)
    # ---- sectiunea partiala
    f._pune(sectiuni=None)
    f.sect.setChecked(False)
    U["partiala"].trigger()
    ok("unealta Sectiune partiala", "in jurul zonei" in f.ajutor.text(), f.ajutor.text())
    K = [(20, -2), (18, 8), (22, 23), (38, 23), (43, 10), (39, -3)]
    for q in K[:-1]:
        clic(ec("fata", q))
    muta(ec("fata", K[-1]))
    ok("  conturul se vede inainte de a fi gata", v.semne[-1][0] == "frant" and len(v.semne[-1][1]) == 61, str(len(v.semne[-1][1])))
    clic(ec("fata", K[-1]))
    clic(ec("fata", (30, 10)), Qt.RightButton)
    ok("  doua gauri una dupa alta: intreaba prin care", bool(f.un and f.un.get("cer")) and "adancimi diferite" in f.ajutor.text(), f.ajutor.text())
    muta(ec("sus", (30, 85)))
    ok("  planul se vede pe vederea de sus", any(s[0] == "linie" for s in v.semne))
    if cap:
        f.grab().save(os.path.join(cap, "76_partiala_adancime.png"))
    clic(ec("sus", (30, 85)))
    m = (fisa().get("partiale") or [{}])[0]
    rup = f.info.plansa.v["fata"].rup
    ok("  clic in centrul gaurii: taiata prin ea", f.un is None and (m.get("pt") or {}).get("v") == "sus" and len(rup) == 1 and
       abs(rup[0].sec.drum[0][2] + 85) < 1e-6, str(m))
    ok("  bifa sectiunii intregi asteapta", not f.sect.isEnabled() and "partiala" in f.sect.toolTip())
    f.a_undo.trigger()
    ok("  Anuleaza o scoate", not fisa().get("partiale") and not f.info.plansa.rup)
    f.a_redo.trigger()
    U["partiala"].trigger()
    K = [(178, -3), (175, 9), (179, 24), (203, 23), (204, 8)]
    for q in (*K, K[0]):
        clic(ec("fata", q))
    QTest.keyClick(f, Qt.Key_Return)
    ok("  clic pe primul punct inchide; Enter = planul ales de program", len(fisa()["partiale"]) == 2 and fisa()["partiale"][1]["pt"] is None and f.un is None)
    q = f.info.plansa.v["fata"].rup[0].zona.exterior.coords[13]
    clic(ec("fata", q))
    ok("  clic pe linia de ruptura o alege", f.ales == ("r", 1) and f.a_adanc[True].isChecked(), str(f.ales))
    f.a_adanc[False].trigger()
    ok("  planul se schimba din meniu", fisa()["partiale"][0]["pt"] is None and len(fisa()["partiale"]) == 2 and not f.adanc_clic)
    f.a_capete.setChecked(True)
    U["traseu"].trigger()
    clic(ec("sus", (110, 55)))
    clic(ec("sus", (110, 55)))
    clic(ec("sus", (190, 85)))
    QTest.keyClick(f, Qt.Key_Return)
    f.a_capete.setChecked(False)
    m = fisa()["sectiuni"][-1]
    ok("traseu numai intre capete, peste o vedere rupta: pe vedere noua", m["cap"] and f"s:{m['id']}" in f.info.plansa.v, str(m))
    if cap:
        f.grab().save(os.path.join(cap, "77_partiale.png"))
    clic(ec("fata", f.info.plansa.v["fata"].rup[0].zona.exterior.coords[13]))
    QTest.keyClick(f, Qt.Key_Delete)
    ok("  Del sterge sectiunea partiala aleasa", [m["id"] for m in fisa()["partiale"]] == [2], str(fisa().get("partiale")))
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
        mouse_vederi(r, w, cap)
        for o in w.doc.ops:
            if o["tip"] == "extrude":
                o["vizibil"] = False
        w.reface_tot()
        ok("fara corpuri vizibile, butonul nu este activ", not w.a_desen.isEnabled())
    finally:
        w.doc.modificat = False
        w.close()
