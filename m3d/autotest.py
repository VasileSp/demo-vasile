"""Verificare automata: python modelare3d.py --autotest raport.txt   (--capturi in plus: imaginile ferestrei).
--calcul / --fereastra / --goluri / --fereastra2 ruleaza numai o parte (se pot porni deodata, cu rapoarte diferite).
Calculul se verifica fata de valori exacte; fereastra se conduce cu clicuri si taste reale (in afara ecranului)."""
import json
import math
import os
import sys
import tempfile
import traceback

import ezdxf
import numpy as np

from . import exemple, montaj, profile, solid
from .document import Document

REZ = []


def ok(nume, cond, info=""):
    REZ.append((bool(cond), nume, info))


def aprox(nume, v, ref, tol=1e-6):
    ok(nume, abs(v - ref) <= tol * max(1.0, abs(ref)), f"{v:.6f} / {ref:.6f}")


def _dxf(dirt, nume, f, unitati=4):
    d = ezdxf.new("R2010")
    d.units = unitati
    f(d, d.modelspace())
    c = os.path.join(dirt, nume)
    d.saveas(c)
    return c


def _prof(cale):
    doc = Document()
    noi, er = doc.importa([cale])
    assert not er, er
    return doc, noi[0], noi[0]["schita"].profile


def _vol(doc, o, p, h=10.0, sens="+"):
    return solid.volum(doc.calculeaza(doc.extrude(o["id"], p.cheie, h, sens)))


def _vol_plasa(doc, o, p, h=10.0):
    """Volumul din triunghiuri fine: integrarea OpenCASCADE greseste ~0,3% la curbele rationale (elipse)."""
    return solid.volum_plasa(doc.calculeaza(doc.extrude(o["id"], p.cheie, h, "+")))


def _cutie(forma):
    V = solid.plasa(forma, 100)[0]
    return V.min(axis=0), V.max(axis=0)


# ============================================================ calcul
def calcul(dt):
    placa, capac = os.path.join(dt, "placa.dxf"), os.path.join(dt, "capac.dxf")
    doc = Document()
    noi, er = doc.importa([placa, capac])
    ok("import de doua desene deodata", len(noi) == 2 and not er)
    ok("importul este in XY la Z0", all(o["plan"] == "XY" and o["cota"] == 0 for o in noi))
    s = noi[0]["schita"]
    ok("placa: 8 profile, axele nu intra", len(s.profile) == 8 and s.deschise() == 0, str(len(s.profile)))
    ext = s.profile[-1]
    A = 120 * 80 - (4 - math.pi) * 100
    aprox("aria conturului exterior", ext.arie, A)
    o = doc.extrude(noi[0]["id"], ext.cheie, 20, "+")
    f = doc.calculeaza(o)
    aprox("extrude: NUMAI profilul ales (fara goluri)", solid.volum(f), A * 20)
    ok("un singur corp", len(doc.corpuri()) == 1)
    a, b = _cutie(f)
    ok("placa intre Z0 si Z20", np.allclose(a, (0, 0, 0), atol=1e-6) and np.allclose(b, (120, 80, 20), atol=1e-6))
    c = next(p for p in s.profile if p.descriere() == "Cerc Ø20")
    o2 = doc.extrude(noi[0]["id"], c.cheie, 12.5, "-")
    aprox("cerc extrudat in jos", solid.volum(doc.calculeaza(o2)), math.pi * 100 * 12.5)
    a, b = _cutie(doc.calculeaza(o2))
    ok("Z- merge sub plan", abs(a[2] + 12.5) < 1e-6 and abs(b[2]) < 1e-6)
    a, b = _cutie(doc.calculeaza(dict(o2, sens="=")))
    ok("simetric", abs(a[2] + 6.25) < 1e-6 and abs(b[2] - 6.25) < 1e-6)
    try:
        doc.extrude(noi[0]["id"], c.cheie, 0, "+")
        ok("distanta 0 respinsa", False)
    except solid.EroareSolid:
        ok("distanta 0 respinsa", len(doc.corpuri()) == 2)
    # celelalte plane
    for pl, axa in (("XZ", 1), ("YZ", 0)):
        doc.modifica(noi[0]["id"], plan=pl, cota=7.0)
        a, b = _cutie(doc.calculeaza(doc.op(o["id"])))
        semn = -1 if pl == "XZ" else 1
        lim = sorted((7.0, 7.0 + semn * 20))
        ok(f"planul {pl} la cota 7", abs(a[axa] - lim[0]) < 1e-6 and abs(b[axa] - lim[1]) < 1e-6, f"{a} {b}")
        doc.anuleaza()
    ok("anuleaza revine la XY", doc.op(noi[0]["id"])["plan"] == "XY")
    # fisierul piesei
    cale = os.path.join(dt, "piesa țăș.m3d")
    doc.salveaza(cale)
    d2 = Document.deschide(cale)
    ok("salvare / deschidere", [round(solid.volum(x), 6) for _o, x in d2.corpuri()]
       == [round(solid.volum(x), 6) for _o, x in doc.corpuri()] and len(d2.ops) == 4 and not d2.modificat)
    stp = os.path.join(dt, "piesa țăș.step")
    solid.scrie_step([x for _o, x in doc.corpuri()], stp)
    aprox("STEP recitit: acelasi volum", solid.citeste_step_volum(stp), A * 20 + math.pi * 100 * 12.5)
    # istoric
    doc.sterge(noi[0]["id"])
    ok("stergerea desenului sterge si extrudarile lui", len(doc.ops) == 1)
    doc.anuleaza()
    ok("anuleaza stergerea", len(doc.ops) == 4 and len(doc.corpuri()) == 2)
    doc.reface()
    ok("refa stergerea", len(doc.ops) == 1)

    baza_si_unire(dt)
    ansamblu(dt)

    # ---- desene "murdare"
    def goluri(d, m):                            # capete care nu se ating (0,005), o linie dublata, un capat liber
        m.add_line((0, 0), (40, 0))
        m.add_line((0, 0), (40, 0))
        m.add_line((40.005, 0), (40, 30))
        m.add_arc((20, 30), 20, 0, 180)
        m.add_line((0, 30.004), (0, 0.003))
        m.add_line((40, 0), (60, -5))
    doc, o, p = _prof(_dxf(dt, "goluri.dxf", goluri))
    ok("capete la 0,005 mm: contur inchis", len(p) == 1 and o["schita"].deschise() == 1, str(len(p)))
    aprox("  volumul lui", _vol(doc, o, p[0]), (1200 + math.pi * 200) * 10, 1e-3)

    def despartit(d, m):                         # dreptunghi cu perete la mijloc: 2 regiuni + conturul intreg
        m.add_lwpolyline([(0, 0), (30, 0), (60, 0), (60, 40), (30, 40), (0, 40)], close=True)
        m.add_line((30, 0), (30, 40))
    doc, o, p = _prof(_dxf(dt, "despartit.dxf", despartit))
    ok("dreptunghi despartit: 1200, 1200, 2400", [round(q.arie, 6) for q in p] == [1200, 1200, 2400],
       str([q.arie for q in p]))
    aprox("  volumul conturului intreg", _vol(doc, o, p[-1]), 24000)

    def legat(d, m):                             # contur interior legat de exterior printr-o linie
        m.add_lwpolyline([(0, 0), (50, 0), (50, 50), (0, 50)], close=True)
        m.add_lwpolyline([(20, 20), (30, 20), (30, 30), (20, 30)], close=True)
        m.add_line((0, 0), (20, 20))
    _d, _o, p = _prof(_dxf(dt, "legat.dxf", legat))
    ok("linia de legatura nu strica profilele", [round(q.arie, 6) for q in p] == [100, 2500])

    def tangent(d, m):                           # canal de pana + linie tangenta la arce, in acelasi nod
        m.add_line((0, 0), (40, 0))
        m.add_arc((40, 10), 10, 270, 90)
        m.add_line((40, 20), (0, 20))
        m.add_arc((0, 10), 10, 90, 270)
        m.add_line((40, 0), (40, 20))
        m.add_line((40, 0), (55, 0))
    _d, _o, p = _prof(_dxf(dt, "tangent.dxf", tangent))
    ref = sorted([math.pi * 50, 800 + math.pi * 50, 800 + math.pi * 100])
    ok("noduri cu linii tangente", len(p) == 3 and np.allclose([q.arie for q in p], ref), str([q.arie for q in p]))

    def oglinda(d, m):                           # entitati cu extrusion (0,0,-1): x se schimba in -x
        e = {"extrusion": (0, 0, -1)}
        m.add_arc((-20, 0), 10, 0, 180, dxfattribs=e)
        m.add_line((10, 0), (30, 0))
        m.add_circle((-70, 5), 4, dxfattribs=e)
        m.add_lwpolyline([(-100, 0, 0), (-110, 0, 1), (-110, 10, 0), (-100, 10, 0)], format="xyb", close=True,
                         dxfattribs=e)
    doc, o, p = _prof(_dxf(dt, "oglinda.dxf", oglinda))
    ok("entitati in oglinda", len(p) == 3 and abs(p[0].xmin - 66) < 1e-6 and abs(p[2].arie - math.pi * 50) < 1e-6
       and p[2].ymax > 9.9, str([(q.xmin, q.ymax, q.arie) for q in p]))
    aprox("  volum", _vol(doc, o, p[2]), math.pi * 500)

    def curbe(d, m):
        m.add_ellipse((0, 0), (30, 0), 0.5)
        m.add_spline_control_frame([(100, 0), (115, 30), (140, 35), (160, 0)], degree=3)
        m.add_line((100, 0), (160, 0))
    doc, o, p = _prof(_dxf(dt, "curbe.dxf", curbe))
    ok("elipsa si spline", len(p) == 2, str(len(p)))
    aprox("  elipsa: volum", _vol_plasa(doc, o, p[0]), math.pi * 30 * 15 * 10, 1e-4)
    aprox("  elipsa: aria", p[0].arie, math.pi * 30 * 15, 1e-5)
    aprox("  spline: volum = aria x inaltimea", _vol(doc, o, p[1]), p[1].arie * 10, 1e-4)

    def opt(d, m):
        m.add_lwpolyline([(0, 0), (10, 10), (10, 0), (0, 10)], close=True)
    doc, o, p = _prof(_dxf(dt, "opt.dxf", opt))
    try:
        _vol(doc, o, p[0]) if p else None
        ok("contur care se taie singur: refuzat", not p)
    except solid.EroareSolid:
        ok("contur care se taie singur: refuzat", True)

    def bloc(d, m):
        b = d.blocks.new("B")
        b.add_circle((0, 0), 5)
        b.add_lwpolyline([(-10, -10), (10, -10), (10, 10), (-10, 10)], close=True)
        m.add_blockref("B", (100, 0), dxfattribs={"xscale": 2, "yscale": 2, "rotation": 30})
    _d, _o, p = _prof(_dxf(dt, "bloc.dxf", bloc))
    ok("blocuri scalate si rotite", len(p) == 2 and np.allclose([q.arie for q in p], [math.pi * 100, 1600]))
    _d, _o, p = _prof(_dxf(dt, "inch.dxf", lambda d, m: m.add_circle((0, 0), 1), unitati=1))
    aprox("desen in inch -> mm", p[0].arie, math.pi * 25.4 ** 2)
    doc = Document()
    rau = os.path.join(dt, "rau.dxf")
    with open(rau, "w") as fh:
        fh.write("nu este dxf")
    noi, er = doc.importa([rau, placa])
    ok("un fisier stricat nu le opreste pe celelalte", len(noi) == 1 and len(er) == 1)


def baza_si_unire(dt):
    """Extrudari asezate pe suprafete, unirea corpurilor in contact, culori."""
    A = 9600 - (4 - math.pi) * 100
    doc = Document()
    noi, _er = doc.importa([os.path.join(dt, "placa.dxf"), os.path.join(dt, "capac.dxf")])
    sid, s = noi[0]["id"], noi[0]["schita"]
    prof = lambda d: next(p for p in s.profile if p.descriere() == d)
    e1 = doc.extrude(sid, s.profile[-1].cheie, 20, "+")["id"]
    corp = doc.evalueaza()[0][0]
    # suprafata de sus, aleasa printr-un punct al ei
    fsus = doc.refera(corp, np.array([50.0, 40, 20]), np.array([0.0, 0, 1]))
    ok("suprafata de sus recunoscuta", fsus == {"tip": "fata", "op": e1, "fata": "sfarsit"}, str(fsus))
    lat = doc.refera(corp, np.array([60.0, 0, 7]), np.array([0.0, -1, 0]))
    ok("suprafata laterala recunoscuta", lat and isinstance(lat["fata"], int), str(lat))
    e2 = doc.extrude(sid, prof("Cerc Ø20").cheie, 30, "+", fsus, True)["id"]
    a, b = _cutie(doc.calculeaza(doc.op(e2)))
    ok("extrudare pe suprafata: Z20 - Z50", abs(a[2] - 20) < 1e-6 and abs(b[2] - 50) < 1e-6, f"{a} {b}")
    c, rele, uniri = doc.evalueaza()
    ok("contact pe suprafata: un singur corp", len(c) == 1 and c[0]["membri"] == [e1, e2] and uniri == {e2: [e1]}
       and not rele)
    aprox("  volumul corpului unit", doc.volum_corp(c[0]), A * 20 + math.pi * 100 * 30)
    doc.modifica(e2, uneste=False)
    ok("fara unire: doua corpuri", len(doc.evalueaza()[0]) == 2)
    doc.modifica(e2, uneste=True)
    doc.modifica(e1, dist=12.0)
    a, b = _cutie(doc.evalueaza()[0][0]["forma"])
    ok("baza urmeaza suprafata cand se modifica placa", abs(b[2] - 42) < 1e-6 and len(doc.evalueaza()[0]) == 1, str(b))
    # buzunarul in jos de pe fata de jos, pe un plan la cota si un corp care nu atinge nimic
    e3 = doc.extrude(sid, prof("Contur 50 x 30").cheie, 5, "-", {"tip": "fata", "op": e1, "fata": "start"}, True)["id"]
    c = doc.evalueaza()[0]
    ok("pe fata de jos, in jos, unit", len(c) == 1 and abs(_cutie(c[0]["forma"])[0][2] + 5) < 1e-6)
    e4 = doc.extrude(sid, prof("Contur 30 x 45").cheie, 5, "+", {"tip": "plan", "cota": 12.0}, True)["id"]
    c = doc.evalueaza()[0]
    a, b = _cutie(doc.calculeaza(doc.op(e4)))
    ok("plan la cota 12; fara contact ramane separat", len(c) == 2 and abs(a[2] - 12) < 1e-6 and e4 == c[1]["id"])
    ok("atinse: lista corpurilor in contact", [x["id"] for x in doc.atinse([doc.calculeaza(doc.op(e2))], e2)] == [e1])
    # un corp care le leaga pe amandoua
    def punte(d, m):
        m.add_lwpolyline([(100, 25), (150, 25), (150, 45), (100, 45)], close=True)
    n2, _er = doc.importa([_dxf(dt, "punte.dxf", punte)])
    e5 = doc.extrude(n2[0]["id"], n2[0]["schita"].profile[0].cheie, 4, "+", {"tip": "plan", "cota": 9.0}, True)["id"]
    c, rele, uniri = doc.evalueaza()
    ok("un corp care atinge doua corpuri le uneste", len(c) == 1 and uniri[e5] == [e1, e4] and not rele, str(uniri))
    doc.anuleaza()
    # numai o muchie comuna: nu este contact
    def colt(d, m):
        m.add_lwpolyline([(0, 0), (10, 0), (10, 10), (0, 10)], close=True)
        m.add_lwpolyline([(10, 10), (20, 10), (20, 20), (10, 20)], close=True)
        m.add_lwpolyline([(20, 10), (30, 10), (30, 20), (20, 20)], close=True)
    d3, o, p = _prof(_dxf(dt, "colt.dxf", colt))
    mici = sorted((q for q in p if abs(q.arie - 100) < 1e-6), key=lambda q: q.xmin)
    d3.extrude(o["id"], mici[0].cheie, 5, "+", None, True)
    d3.extrude(o["id"], mici[1].cheie, 5, "+", None, True)
    ok("doar o muchie comuna: raman separate", len(mici) == 3 and len(d3.evalueaza()[0]) == 2)
    d3.extrude(o["id"], mici[2].cheie, 5, "+", None, True)
    c = d3.evalueaza()[0]
    ok("perete comun: unite, cu 6 fete dupa curatare", len(c) == 2 and len(solid.fete(c[1]["forma"])) == 6,
       str([len(solid.fete(x["forma"])) for x in c]))
    # baza neparalela, stergere in lant, culori, fisier
    n3, _er = doc.importa([os.path.join(dt, "capac.dxf")], "XZ")
    try:
        doc.extrude(n3[0]["id"], n3[0]["schita"].profile[0].cheie, 5, "+", fsus)
        ok("suprafata neparalela respinsa", False)
    except solid.EroareSolid:
        ok("suprafata neparalela respinsa", True)
    x = doc.extrude(n3[0]["id"], n3[0]["schita"].profile[0].cheie, 5, "+", lat)
    a, b = _cutie(doc.calculeaza(x))
    ok("desen din XZ pe suprafata laterala: Y-5 - Y0", abs(a[1] + 5) < 1e-6 and abs(b[1]) < 1e-6, f"{a} {b}")
    doc.coloreaza(e2, "#57a773")
    ok("culoarea este a intregului corp", doc.op(e1)["culoare"] == doc.op(e2)["culoare"] == "#57a773"
       and not doc.op(e4).get("culoare"))
    cale = os.path.join(dt, "unite.m3d")
    doc.salveaza(cale)
    d2 = Document.deschide(cale)
    ok("salvare cu baze, uniri si culori", [round(d2.volum_corp(k), 4) for k in d2.evalueaza()[0]]
       == [round(doc.volum_corp(k), 4) for k in doc.evalueaza()[0]] and d2.op(e1)["culoare"] == "#57a773")
    ok("dependente: tot ce sta pe placa", {k["id"] for k in doc.dependente(e1)} == {e2, e3, x["id"]})
    doc.sterge(e1)
    ok("stergerea placii le ia si pe ele", [k["id"] for k in doc.evalueaza()[0]] == [e4])
    doc.anuleaza()
    with open(cale, encoding="utf-8") as fh:
        j = json.load(fh)
    for k in j["operatii"]:                      # o piesa salvata cu v0.1
        k.pop("baza", None), k.pop("uneste", None), k.pop("culoare", None)
    j["format"] = 1
    with open(cale, "w", encoding="utf-8") as fh:
        json.dump(j, fh)
    ok("piesele v0.1 se deschid", len(Document.deschide(cale).evalueaza()[0]) == 5)


def ansamblu(dt):
    """Montaje: centre de cerc + muchie, suprafete, axe, puncte, contradictii, refacere la modificare."""
    def talpa(d, m):                             # placa cu bosaj si piesa cu doua cercuri, rotita la 30 de grade
        m.add_lwpolyline([(0, 0), (100, 0), (100, 60), (0, 60)], close=True)
        m.add_circle((30, 30), 10)
        m.add_circle((70, 30), 10)
        c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
        P = lambda x, y: (200 + c * x - s * y, 50 + s * x + c * y)
        m.add_lwpolyline([P(0, 0), P(60, 0), P(60, 20), P(0, 20)], close=True)
        m.add_circle(P(10, 10), 5)
        m.add_circle(P(50, 10), 5)
    doc, o, p = _prof(_dxf(dt, "talpa.dxf", talpa))
    sid, cere = o["id"], lambda x, y: next(q for q in p if q.contine(x, y))
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    P = lambda x, y: (200 + c30 * x - s30 * y, 50 + s30 * x + c30 * y)
    placa = doc.extrude(sid, cere(5, 5).cheie, 10, "+")["id"]
    sus = {"tip": "fata", "op": placa, "fata": "sfarsit"}
    b1 = doc.extrude(sid, cere(30, 30).cheie, 15, "+", sus, True)["id"]
    doc.extrude(sid, cere(70, 30).cheie, 15, "+", sus, True)
    bara = doc.extrude(sid, cere(*P(30, 3)).cheie, 8, "+")["id"]
    pin = doc.extrude(sid, cere(*P(10, 10)).cheie, 20, "+", {"tip": "fata", "op": bara, "fata": "sfarsit"}, True)["id"]
    v0 = [doc.volum_corp(c) for c in doc.evalueaza()[0]]
    ok("montaj: doua corpuri de pornire", len(v0) == 2 and doc.corp_al(pin)["id"] == bara)

    def alege(oid, tip, la, cond=lambda e: True):
        return next(e for e in doc.elemente(doc.corp_al(oid)) if e["ref"]["op"] == oid and e["tip"] == tip
                    and e["ref"]["la"] == la and cond(e))["ref"]
    cerc_a, cerc_b = alege(pin, "cerc", "sfarsit"), alege(b1, "cerc", "sfarsit")
    lung_a = alege(bara, "muchie", "sfarsit", lambda e: "60 mm" in e["text"])
    lung_b = alege(placa, "muchie", "sfarsit", lambda e: "100 mm" in e["text"])
    proba = {"id": -1, "tip": "montaj", "corp": bara, "reguli": []}
    r1, bun = doc.regula(proba, cerc_a, cerc_b)
    s = doc.stare(None, dict(proba, reguli=[r1]))
    ca, cb = doc.element(cerc_a, s["st"]), doc.element(cerc_b, s["st"])
    ok("centru in centru, cu axele pe aceeasi dreapta", bun and np.allclose(ca["p"], cb["p"], atol=1e-9)
       and abs(ca["d"] @ cb["d"]) > 1 - 1e-12, f"{ca['p']} {cb['p']}")
    ok("  ramane numai rotirea in jurul axei", s["libere"][-1] == 1, str(s["libere"]))
    proba["reguli"] = [r1]
    r2, bun = doc.regula(proba, lung_a, lung_b)
    ok("centre + muchie: muchia devine paralela", bun and r2["mod"] == "paralele", str((bun, r2.get("mod"))))
    m = doc.monteaza(bara, [r1, r2])["id"]
    s = doc.stare()
    ca, la, lb = (doc.element(x, s["st"]) for x in (cerc_a, lung_a, lung_b))
    ok("  piesa este fixata complet", s["libere"][m] == 0 and not s["rele"] and np.allclose(ca["p"], (30, 30, 25))
       and abs(la["d"] @ lb["d"]) > 1 - 1e-9, str(ca["p"]))
    ok("  piesa a plecat din locul vechi", len(s["corpuri"]) == 2 and _cutie(s["corpuri"][1]["forma"])[1][0] < 100)
    ok("  volumele nu se schimba", np.allclose([solid.volum(c["forma"]) for c in s["corpuri"]], v0))
    doc.modifica(placa, dist=25.0)
    ok("montajul urmeaza placa modificata", np.allclose(doc.element(cerc_a, doc.stare()["st"])["p"], (30, 30, 40)))
    # o extrudare pe piesa montata
    e = doc.extrude(sid, cere(70, 30).cheie, 5, "+", {"tip": "fata", "op": bara, "fata": "sfarsit"})
    f = next(f for f in doc.fete_op(bara, doc.stare()["st"]) if f[0] == "sfarsit")
    h = _cutie(doc.calculeaza(e))
    ok("extrudare pe suprafata piesei montate", min(abs(h[0][2] - f[1][2]), abs(h[1][2] - f[1][2])) < 1e-6)
    doc.anuleaza()
    cale = os.path.join(dt, "ansamblu.m3d")
    doc.salveaza(cale)
    d2 = Document.deschide(cale)
    ok("montajul se salveaza", np.allclose(_cutie(d2.evalueaza()[0][1]["forma"]), _cutie(doc.evalueaza()[0][1]["forma"]))
       and not d2.stare()["rele"])
    ok("stergerea bosajului ia si montajul", m in [x["id"] for x in doc.dependente(b1)])
    doc.sterge(m)
    ok("fara montaj piesa revine la locul ei", _cutie(doc.evalueaza()[0][1]["forma"])[0][0] > 150)

    # suprafete lipite, departare, intoarcere
    f = lambda op, n: {"tip": "fata", "op": op, "fata": n}
    pr = dict(proba, reguli=[])
    r, bun = doc.regula(pr, f(bara, "start"), f(placa, "sfarsit"))
    ok("suprafete: lipite fata in fata", bun and r["sens"] == -1)
    jos = lambda rg: doc.element(f(bara, "start"), doc.stare(None, dict(pr, reguli=rg))["st"])
    ok("  talpa piesei pe placa, 3 miscari libere", abs(jos([r])["p"][2] - 25) < 1e-9
       and doc.stare(None, dict(pr, reguli=[r]))["libere"][-1] == 3)
    ok("  departare 2 mm", abs(jos([dict(r, dist=2.0)])["p"][2] - 27) < 1e-9)
    x = jos([dict(r, sens=1)])
    ok("  intoarsa: aceeasi parte", abs(x["p"][2] - 25) < 1e-9 and x["d"][2] > 1 - 1e-9)
    # trei suprafete = colt in colt
    fl = lambda op, cond: next(q[0] for q in doc.fete_op(op, doc.stare()["st"]) if isinstance(q[0], int) and cond(q[2]))
    rg = [r]
    for na, nb in (((s30, -c30, 0), (0, -1, 0)), ((-c30, -s30, 0), (-1, 0, 0))):
        q, bun = doc.regula(dict(pr, reguli=rg), f(bara, fl(bara, lambda n: n @ na > 0.99)),
                            f(placa, fl(placa, lambda n: n @ nb > 0.99)))
        rg = rg + [dict(q, sens=1)]
    s = doc.stare(None, dict(pr, reguli=rg))
    a, b = _cutie(s["corpuri"][1]["forma"])
    ok("trei suprafete: fixata in coltul placii", s["libere"].get(-1) == 0 and np.allclose(a, (0, 0, 25), atol=1e-6)
       and abs(b[0] - 60) < 1e-6, f"{a} {b} {s['rele']}")
    # muchii suprapuse, puncte, axe, desen 2D
    q, bun = doc.regula(pr, lung_a, lung_b)
    ok("doua muchii: suprapuse", bun and q["mod"] == "coincid")
    v = alege(bara, "punct", "start")
    q, bun = doc.regula(pr, v, alege(placa, "punct", "sfarsit"))
    ok("varf in varf: 3 rotiri libere", bun and doc.stare(None, dict(pr, reguli=[q]))["libere"][-1] == 3)
    s0 = doc.stare()
    ax = doc.axa_la(doc.corp_al(pin), doc.element(cerc_a, s0["st"])["linie"][0] - np.array([0, 0, 3.0]))
    ok("suprafata cilindrica recunoscuta", ax and ax["ref"]["op"] == pin and ax["tip"] == "axa")
    q, bun = doc.regula(pr, ax["ref"], cerc_b)
    ok("axe: 2 miscari libere", bun and q["fel"] == "axe" and
       doc.stare(None, dict(pr, reguli=[q]))["libere"][-1] == 2)
    c2d = next(k for k in doc.elemente_schita(sid, s0["st"]) if k["tip"] == "cerc" and np.allclose(k["p"], (70, 30, 0)))
    q, bun = doc.regula(pr, alege(pin, "cerc", "start"), c2d["ref"])
    ok("loc de montaj in desenul 2D", bun and np.allclose(
        doc.element(alege(pin, "cerc", "start"), doc.stare(None, dict(pr, reguli=[q]))["st"])["p"], (70, 30, 0)))
    # contradictie: acelasi varf in doua locuri
    A = dict(fel="puncte", a=v, sens=1, dist=0.0)
    vf = [k["ref"] for k in doc.elemente(doc.corp_al(placa)) if k["tip"] == "punct"]
    s = doc.stare(None, dict(pr, reguli=[dict(A, b=vf[0]), dict(A, b=vf[2])]))
    ok("regulile contradictorii se spun, piesa nu se misca", "contrazic" in s["rele"].get(-1, "") and
       _cutie(s["corpuri"][1]["forma"])[0][0] > 150)
    # pozitie exact opusa (fara gradient) si piesa rasturnata la 90 de grade
    E = lambda p, d: {"tip": "cerc", "p": np.array(p, float), "d": np.array(d, float)}
    for d, gr in (((0, 0, -1), 180), ((1, 0, 0), 90), ((0.6, 0, 0.8), math.degrees(math.acos(0.8)))):
        M, lib = montaj.rezolva([dict(fel="centre", ga=E((3, 4, 5), (0, 0, 1)), gb=E((50, -7, 9), d), sens=1, dist=0.0)],
                                np.array([1.0, 2, 3]), 20.0)
        ok(f"rotire de {gr:.0f} grade", M is not None and lib == 1 and np.allclose(M[:3, :3] @ (0, 0, 1), d)
           and np.allclose(M[:3, :3] @ (3, 4, 5) + M[:3, 3], (50, -7, 9)) and
           abs(math.degrees(montaj.unghi(M[:3, :3])) - gr) < 1e-3)


# ============================================================ fereastra
def captura(w, cale):
    """Fereastra intreaga, cu vederea 3D pusa la locul ei (grab nu prinde OpenGL)."""
    from PySide6 import QtCore, QtGui
    im = w.v.imagine()
    pm = w.grab()
    q = QtGui.QPainter(pm)
    qi = QtGui.QImage(im.tobytes(), im.shape[1], im.shape[0], im.shape[1] * 3, QtGui.QImage.Format_RGB888)
    q.drawImage(QtCore.QRect(w.v.mapTo(w, QtCore.QPoint(0, 0)), w.v.size()), qi)
    q.end()
    pm.save(cale)


class Robot:
    """Conduce o fereastra adevarata, in afara ecranului, cu evenimente Qt de mouse si taste."""

    def __init__(self, dt, cap=None):
        from PySide6 import QtCore, QtGui, QtWidgets
        from PySide6.QtTest import QTest
        from .fereastra import Fereastra
        self.C, self.G, self.Qt, self.T, self.cap = QtCore, QtGui, QtCore.Qt, QTest, cap
        self.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
        self.app.setStyle("Fusion")
        self.w = Fereastra(QtCore.QSettings(os.path.join(dt, "setari.ini"), QtCore.QSettings.IniFormat))
        self.w.setAttribute(self.Qt.WA_ShowWithoutActivating)
        self.w.move(-6000, 0)
        self.w.show()
        QTest.qWait(300)
        self.app.setActiveWindow(self.w)         # scurtaturile merg numai in fereastra activa (doar in Qt)

    def poza(self, nume):
        if self.cap:
            captura(self.w, os.path.join(self.cap, nume + ".png"))

    def pixel(self, p):                          # punct 3D -> punct Qt in vedere
        v = self.w.v
        x, y = v._pixeli(np.array([p], float))[0]
        r = v.devicePixelRatioF()
        return self.C.QPoint(round(x / r), round((v.render_window.GetSize()[1] - 1 - y) / r))

    def misca(self, q, but=None, taste=None):    # QTest.mouseMove ar muta cursorul adevarat al utilizatorului
        Qt = self.Qt
        g = self.C.QPointF(self.w.v.mapToGlobal(q))
        self.app.sendEvent(self.w.v, self.G.QMouseEvent(self.C.QEvent.MouseMove, self.C.QPointF(q), g, Qt.NoButton,
                                                        but or Qt.NoButton, taste or Qt.NoModifier))

    def rotita(self, q, sus=True):
        Qt = self.Qt
        g = self.C.QPointF(self.w.v.mapToGlobal(q))
        self.app.sendEvent(self.w.v, self.G.QWheelEvent(
            self.C.QPointF(q), g, self.C.QPoint(), self.C.QPoint(0, 120 if sus else -120), Qt.NoButton,
            Qt.NoModifier, Qt.NoScrollPhase, False))

    def clic(self, p, ctrl=False):
        q, taste = self.pixel(p), self.Qt.ControlModifier if ctrl else self.Qt.NoModifier
        self.misca(q, taste=taste)
        self.T.mouseClick(self.w.v, self.Qt.LeftButton, taste, q)
        self.T.qWait(60)

    def but(self, a):
        self.T.mouseClick(self.w.toolbar.widgetForAction(a), self.Qt.LeftButton)
        self.T.qWait(60)

    def bifa(self, b):                           # butoanele rotunde si casutele: clicul trebuie sa cada pe ele
        self.T.mouseClick(b, self.Qt.LeftButton, self.Qt.NoModifier, self.C.QPoint(8, b.height() // 2))
        self.T.qWait(40)

    def scrie(self, camp, text):
        camp.selectAll()
        self.T.keyClicks(camp, text)
        self.T.qWait(200)                        # previzualizarea porneste dupa 120 ms

    def lista(self, combo, cod):
        k = combo.findData(cod)
        combo.setCurrentIndex(k)
        combo.activated.emit(k)
        self.T.qWait(200)


def fereastra(dt, cap=None):
    R = Robot(dt, cap)
    from PySide6 import QtCore, QtGui, QtWidgets
    w, app, Qt, QTest = R.w, R.app, R.Qt, R.T
    poza, pixel, misca, rotita, clic, but = R.poza, R.pixel, R.misca, R.rotita, R.clic, R.but
    try:
        ok("butoanele: intai Import DXF, apoi Extrude", w.toolbar.actions()[:2] == [w.a_import, w.a_ext])
        ok("Extrude inactiv fara desen", not w.a_ext.isEnabled())
        w.primeste([os.path.join(dt, "placa.dxf"), os.path.join(dt, "capac.dxf")])
        QTest.qWait(100)
        r = w.arbore.topLevelItem(0)
        ok("arborele are cele doua desene", r.childCount() == 2 and r.child(0).text(0).startswith("placa.dxf"))
        ok("dupa import se priveste de sus", w.v.drept_pe(solid.Plan("XY")))
        poza("1_import")
        clic((60, 0, 0))                         # pe linia conturului exterior
        ok("clic pe linie: conturul 120 x 80", w.sel and w.sel[1].descriere() == "Contur 120 x 80")
        clic((92, 43, 0))
        ok("clic in interior: cel mai mic profil (Ø20)", w.sel and w.sel[1].descriere() == "Cerc Ø20")
        clic((60, 0, 0))
        clic((60, 0, 0))                         # doua clicuri iuti in acelasi loc
        ok("dupa dublu-clic in vedere mouse-ul alege mai departe", w.v.iren.interactor.GetInteractorStyle() is w.v.stil)
        poza("2_profil")
        but(w.a_ext)
        ok("Extrude deschide panoul, cu vederea izometrica", w.cmd and w.panou.currentWidget() is w.p_ext
           and not w.v.drept_pe(solid.Plan("XY")))
        w.p_ext.dist.selectAll()
        QTest.keyClicks(w.p_ext.dist, "15,5")
        QTest.qWait(200)
        ok("previzualizare", len(w.v._prev) == 2 and w.p_ext.b_ok.isEnabled())
        poza("3_extrude")
        QTest.keyClick(w.p_ext.dist, Qt.Key_Return)
        QTest.qWait(60)
        c = w.doc.corpuri()
        aprox("Enter termina: volumul", solid.volum(c[0][1]) if c else 0, (9600 - (4 - math.pi) * 100) * 15.5)
        ok("extrudarea e in arbore", w.arbore.topLevelItem(0).childCount() == 3 and not w.cmd)
        ok("desenele raman vizibile", set(w.v.schite) == {o["id"] for o in w.doc.ops if o["tip"] == "import"})
        ok("  la Z0", all(abs(s["seg"][:, [2, 5]]).max() < 1e-9 for s in w.v.schite.values()))
        poza("4_corp")
        clic((92, 40, 0))                        # cercul din interior, vazut prin corp
        ok("profilul interior se alege prin corp", w.sel and w.sel[1].descriere() == "Cerc Ø20")
        QTest.keyClick(w, Qt.Key_E)
        QTest.qWait(60)
        ok("tasta E porneste Extrude", w.cmd is not None)
        ok("exista corpuri: cere baza, OK oprit", w.cmd["baza"] is None and not w.p_ext.b_ok.isEnabled()
           and w.p_ext.baza.currentIndex() == 0 and "baza" in w.st_text.text())
        poza("5a_cere_baza")
        misca(pixel((112, 40, 15.5)))
        ok("suprafata de sub cursor se evidentiaza", (w.v._cheie_sub or ("",))[0] == "fata" and len(w.v._sub) == 1)
        clic((60, 0, 7))
        ok("suprafata laterala refuzata, cu explicatie", w.cmd["baza"] is None and "paralela" in w.st_text.text())
        clic((112, 40, 15.5))
        ok("baza = suprafata de sus a placii", w.cmd["baza"] == {"tip": "fata", "op": c[0][0]["id"], "fata": "sfarsit"}
           and "Z 15,5" in w.p_ext.baza.currentText() and w.sel[1].descriere() == "Cerc Ø20", str(w.cmd["baza"]))
        w.p_ext.dist.selectAll()
        QTest.keyClicks(w.p_ext.dist, "30")
        QTest.qWait(200)
        ok("intreaba daca se uneste cu Extrude 1", w.p_ext.unit.isVisible() and w.p_ext.unit.isChecked()
           and "Extrude 1" in w.p_ext.contact.text())
        poza("5b_baza_aleasa")
        radio = lambda b: QTest.mouseClick(b, Qt.LeftButton, Qt.NoModifier, QtCore.QPoint(8, b.height() // 2))
        radio(w.p_ext.separat)
        QTest.keyClick(w.p_ext.dist, Qt.Key_Return)
        QTest.qWait(60)
        ok("ales separat: doua corpuri", len(w.doc.corpuri()) == 2)
        w.modifica(w.doc.ops[-1]["id"])
        QTest.qWait(30)
        ok("la modificare: alegerea veche (separat)", w.p_ext.separat.isChecked() and len(w.v.corpuri) == 1)
        radio(w.p_ext.unit)
        QTest.mouseClick(w.p_ext.b_ok, Qt.LeftButton)
        QTest.qWait(60)
        k = w.doc.evalueaza()[0]
        ok("unite: un singur corp", len(k) == 1 and len(w.v.corpuri) == 1 and "unit cu Extrude 1" in
           w.arbore.topLevelItem(0).child(3).text(0))
        clic((92, 40, 45.5))
        ok("clic pe cilindru alege Extrude 2", w._oid() == w.doc.ops[-1]["id"], str(w._oid()))
        ok("butonul Culoare este activ", w.a_cul.isEnabled())
        w.toolbar.widgetForAction(w.a_cul).menu().actions()[3].trigger()
        QTest.qWait(30)
        ok("culoarea se vede pe corp", np.allclose(w.v.corpuri[k[0]["id"]]["actori"][0].GetProperty().GetColor(),
                                                   (0x57 / 255, 0xa7 / 255, 0x73 / 255), atol=0.01))
        clic((112, 40, 15.5))
        ok("clic pe corp il alege in arbore", w._oid() == c[0][0]["id"], str(w._oid()))
        poza("5_doua_corpuri")
        # modificare din arbore
        w.modifica(c[0][0]["id"])
        w.p_ext.dist.selectAll()
        QTest.keyClicks(w.p_ext.dist, "8")
        QTest.mouseClick(w.p_ext.b_ok, Qt.LeftButton)
        QTest.qWait(60)
        ok("modificarea distantei", w.doc.op(c[0][0]["id"])["dist"] == 8 and len(w.doc.corpuri()) == 1)
        ok("  cilindrul a coborat odata cu placa",
           abs(_cutie(w.doc.evalueaza()[0][0]["forma"])[1][2] - 38) < 1e-6)
        but(w.a_undo)
        ok("butonul Anuleaza", w.doc.op(c[0][0]["id"])["dist"] == 15.5)
        w.modifica(c[0][0]["id"])
        w.p_ext.dist.selectAll()
        QTest.keyClicks(w.p_ext.dist, "abc")
        QTest.qWait(200)
        ok("text gresit: OK oprit", not w.p_ext.b_ok.isEnabled())
        QTest.keyClick(w.p_ext.dist, Qt.Key_Escape)
        QTest.qWait(60)
        ok("Esc renunta, piesa neschimbata", not w.cmd and w.doc.op(c[0][0]["id"])["dist"] == 15.5
           and w.v.corpuri[c[0][0]["id"]]["actori"][0].GetVisibility())
        # vizibilitatea din arbore
        it = w.arbore.topLevelItem(0).child(2)
        it.setCheckState(0, Qt.Unchecked)
        QTest.qWait(60)
        ok("bifa ascunde corpul unit, cu ambele operatii", not w.v.corpuri and not w.doc.ops[-1]["vizibil"])
        w.arbore.topLevelItem(0).child(2).setCheckState(0, Qt.Checked)
        QTest.qWait(60)
        # desenul in alt plan
        w._pune_ales(w.doc.ops[1]["id"])
        w.p_imp.plan.setCurrentText("XZ")
        w.p_imp.cota.pune(100)
        QTest.mouseClick(w.p_imp.b_ok, Qt.LeftButton)
        QTest.qWait(60)
        ok("desenul mutat in XZ", w.doc.ops[1]["plan"] == "XZ" and
           abs(w.v.schite[w.doc.ops[1]["id"]]["seg"][:, 1] - 100).max() < 1e-9)
        w.v.priveste("izo")
        poza("6_plan_xz")
        # rotirea nu alege nimic, rotita pastreaza punctul de sub cursor
        a = pixel((0, 0, 0))
        w._alege(None)
        cam = w.v.renderer.GetActiveCamera()
        d0 = cam.GetDirectionOfProjection()
        QTest.mousePress(w.v, Qt.LeftButton, Qt.NoModifier, a)
        for k in range(1, 6):
            misca(a + QtCore.QPoint(12 * k, 5 * k), Qt.LeftButton)
        QTest.mouseRelease(w.v, Qt.LeftButton, Qt.NoModifier, a + QtCore.QPoint(60, 25))
        ok("tragerea cu mouse-ul roteste si nu alege nimic", w.sel is None and
           math.dist(d0, cam.GetDirectionOfProjection()) > 0.05)
        w.v.priveste("sus")
        q = pixel((92, 40, 0))
        misca(q)
        ok("cercul de sub cursor este evidentiat", w.v._cheie_sub is not None and len(w.v._sub) == 2)
        s0 = cam.GetParallelScale()
        for _k in range(3):
            rotita(q)
        d = pixel((92, 40, 0)) - q
        ok("rotita mareste la cursor", cam.GetParallelScale() < 0.7 * s0 and max(abs(d.x()), abs(d.y())) <= 2, str(d))
        # un corp nou pe un plan ales din lista, cu cota scrisa
        w._alege((w.doc.ops[0]["id"], next(p for p in w.doc.ops[0]["schita"].profile
                                           if p.descriere() == "Contur 30 x 45")))
        but(w.a_ext)
        w.p_ext.baza.setCurrentIndex(3)
        w.p_ext.baza.activated.emit(3)
        QTest.keyClicks(w.p_ext.cota, "5")
        QTest.keyClick(w.p_ext.cota, Qt.Key_Return)
        QTest.qWait(60)
        ok("extrudare de la planul Z5", len(w.v.corpuri) == 2 and w.doc.ops[-1]["baza"] == {"tip": "plan", "cota": 5}
           and not w.doc.ops[-1]["uneste"], str(w.doc.ops[-1].get("baza")))
        w.v.priveste("izo")
        poza("7_plan_la_cota")
        # ---- Ansamblu: placa 30 x 45 (Extrude 3) pe suprafata placii, cu arcul in centrul boltului
        ok("meniul Ansamblu", w.a_mon.isEnabled() and w.m_ans.actions()[4].text() == "Centre de cerc")
        e1, e2, e3 = (o["id"] for o in w.doc.ops if o["tip"] == "extrude")
        w.a_mon.trigger()
        QTest.qWait(30)
        ok("comanda de montaj pornita", w.cmd and w.cmd["tip"] == "montaj" and w.panou.currentWidget() is w.p_mon)
        el = lambda oid, tip, la: next(e for e in w.doc.elemente(next(
            c["corp"] for c in w.v.corpuri.values() if oid in c["corp"]["membri"])) if e["ref"]["op"] == oid
            and e["tip"] == tip and e["ref"]["la"] == la)
        x = el(e3, "cerc", "sfarsit")
        misca(pixel(x["linie"][6]))
        ok("cercul de sub cursor se evidentiaza", (w.v._cheie_sub or ("",))[0] == "el")
        clic(x["linie"][6])
        ok("elementul de pe piesa", w.cmd["a"] and w.cmd["a"]["ref"] == x["ref"] and w.cmd["pas"] == "b",
           str(w.cmd["a"] and w.cmd["a"]["ref"]))
        poza("8_montaj_piesa")
        y = el(e2, "cerc", "sfarsit")
        clic(y["linie"][3])
        r = w.cmd["op"]["reguli"]
        ok("regula: centre de cerc", len(r) == 1 and r[0]["fel"] == "centre" and r[0]["b"] == y["ref"], str(r))
        x, y = el(e3, "cerc", "sfarsit"), el(e2, "cerc", "sfarsit")
        ok("  piesa se vede montata", np.allclose(x["p"], y["p"], atol=1e-6) and "1 miscare" in w.p_mon.mesaj.text(),
           w.p_mon.mesaj.text())
        poza("9_montaj_centre")
        w.p_mon.dist.selectAll()
        QTest.keyClicks(w.p_mon.dist, "4")
        ok("  departarea de 4 mm", abs(np.linalg.norm(el(e3, "cerc", "sfarsit")["p"] - y["p"]) - 4) < 1e-6)
        n = len(w.doc.ops)
        QTest.keyClick(w.p_mon.dist, Qt.Key_Return)
        QTest.qWait(60)
        ok("Enter termina montajul", not w.cmd and len(w.doc.ops) == n + 1 and w.doc.ops[-1]["tip"] == "montaj" and
           "Extrude 3 pe Extrude 2" in w.arbore.topLevelItem(0).child(n).text(0))
        poza("10_montaj_gata")
        w.modifica(w.doc.ops[-1]["id"])
        QTest.qWait(30)
        ok("dublu-clic pe montaj il redeschide", w.cmd and len(w.cmd["op"]["reguli"]) == 1
           and w.p_mon.lista.count() == 1)
        QTest.mouseClick(w.p_mon.b_int, Qt.LeftButton)
        d = el(e3, "cerc", "sfarsit")["d"]
        ok("Intoarce", abs(d[2] + 1) < 1e-9, str(d))
        QTest.keyClick(w, Qt.Key_Escape)
        QTest.qWait(30)
        ok("Esc: montajul ramane cum era", not w.cmd and w.doc.ops[-1]["reguli"][0]["sens"] == 1)
        but(w.a_undo)
        ok("Anuleaza demonteaza piesa", len(w.doc.ops) == n)
        but(w.a_redo)
        w.doc.modificat = False
        p = os.path.join(dt, "f.m3d")
        w._scrie(p)
        w.nou()
        ok("piesa noua e goala", not w.doc.ops and not w.v.schite and not w.v.corpuri)
        w.deschide(p)
        ok("deschiderea reface corpurile", len(w.v.corpuri) == 2 and w.doc.ops[-1]["tip"] == "montaj" and "f - modelare3d" in w.windowTitle())
    finally:
        w.doc.modificat = False
        w.close()


def ruleaza(raport):
    capt = "--capturi" in sys.argv
    cap = os.path.join(os.path.dirname(os.path.abspath(raport)), "capturi") if capt else None
    if cap:
        os.makedirs(cap, exist_ok=True)
    erori = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dt:
        vechi = sys.excepthook
        sys.excepthook = lambda t, v, tb: erori.append("".join(traceback.format_exception(t, v, tb)))
        exemple.placa(os.path.join(dt, "placa.dxf"))
        exemple.capac(os.path.join(dt, "capac.dxf"))
        from . import autotest_desen as d, autotest_figuri as i, autotest_gauri as h, autotest_goluri as g
        from . import autotest_multe as m, autotest_puncte as q, autotest_rotire as t, autotest_text as x, autotest_ansamblu as y, autotest_deplasare as z
        toate = {"--calcul": lambda: calcul(dt), "--fereastra": lambda: fereastra(dt, cap),
                 "--goluri": lambda: g.calcul(dt), "--fereastra2": lambda: g.fereastra(dt, cap),
                 "--puncte": lambda: q.calcul(dt), "--fereastra3": lambda: q.fereastra(dt, cap),
                 "--gauri": lambda: h.calcul(dt), "--fereastra4": lambda: h.fereastra(dt, cap),
                 "--figuri": lambda: i.calcul(dt), "--fereastra5": lambda: i.fereastra(dt, cap),
                 "--multe": lambda: m.calcul(dt), "--fereastra6": lambda: m.fereastra(dt, cap),
                 "--rotire": lambda: t.calcul(dt), "--fereastra7": lambda: t.fereastra(dt, cap),
                 "--desen": lambda: d.calcul(dt), "--fereastra8": lambda: d.fereastra(dt, cap),
                 "--text": lambda: x.calcul(dt), "--fereastra9": lambda: x.fereastra(dt, cap),
                 "--ansamblu": lambda: y.calcul(dt), "--fereastra10": lambda: y.fereastra(dt, cap),
                 "--fereastra12": lambda: y.fereastra_copiere(dt, cap),
                 "--deplasare": lambda: z.calcul(dt), "--fereastra11": lambda: z.fereastra(dt, cap),
                 "--legatura": lambda: i.legatura(dt, cap)}
        parti = [f for a, f in toate.items() if a in sys.argv] or list(toate.values())
        for f in parti:
            try:
                f()
            except Exception:
                erori.append(traceback.format_exc())
        sys.excepthook = vechi
    for e in erori:
        ok("eroare neprevazuta", False, "\n" + e)
    rau = sum(1 for r in REZ if not r[0])
    L = [f"{'OK  ' if r else 'RAU '} {n}" + (f"   [{i}]" if i and not r else "") for r, n, i in REZ]
    L.append(f"TOTAL {'OK' if not rau else 'RAU'}: {len(REZ) - rau} din {len(REZ)}")
    with open(raport, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print(L[-1])
    return 1 if rau else 0
