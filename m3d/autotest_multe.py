"""Verificarea alegerii mai multor forme la Extrude si Gol si a rezultatelor tinute minte (viteza)."""
import math
import os
import time

import ezdxf
import numpy as np

from . import solid
from .autotest import Robot, aprox, ok
from .document import Document


def _vol(d):
    return [solid.volum(c["forma"]) for c in d.evalueaza()[0]]


def _grila(cale, nx=8, ny=5):
    """Placa 200 x 125 cu cercuri, dreptunghiuri si elipse."""
    d = ezdxf.new("R2010", setup=True)
    d.units = 4
    m = d.modelspace()
    m.add_lwpolyline([(0, 0), (nx * 25, 0), (nx * 25, ny * 25), (0, ny * 25)], close=True)
    for i in range(nx):
        for j in range(ny):
            x, y = 12.5 + 25 * i, 12.5 + 25 * j
            if (i + j) % 4 == 1:
                m.add_lwpolyline([(x - 5, y - 4), (x + 5, y - 4), (x + 5, y + 4), (x - 5, y + 4)], close=True)
            elif (i + j) % 8 == 3:
                m.add_ellipse((x, y), (6, 0), 0.5)
            else:
                m.add_circle((x, y), 4 + 0.05 * i)
    d.saveas(cale)


def _pe_rand(d):
    """Aceeasi piesa, cu golurile taiate unul cate unul."""
    x = Document()
    x.ops = [dict(o) for o in d.ops]
    x._goleste_multe = lambda *a: False
    return x


def calcul(dt):
    d = Document()
    d.importa([os.path.join(dt, "placa.dxf"), os.path.join(dt, "capac.dxf")])
    P = sorted(d.schita(d.op(1)).profile, key=lambda p: p.arie)
    cerc = [p for p in P if p.descriere() == "Cerc Ø9"]
    n0 = len(d.ops)
    o = d.extrude_multe([dict(schita_id=1, profil=list(p.cheie), dist=10, sens="+", uneste=False) for p in cerc])
    ok("4 extrudari deodata: 4 corpuri, un singur grup", len(o) == 4 and len(_vol(d)) == 4 and len(d.grup(o[2]["id"])) == 4
       and len({x["nume"] for x in o}) == 4)
    aprox("volumul fiecareia", sum(_vol(d)), 4 * math.pi * 4.5 ** 2 * 10)
    d.modifica_extrude(o[1]["id"], dict(dist=25.0), dist=25.0)
    aprox("distanta schimbata la toate", sum(_vol(d)), 4 * math.pi * 4.5 ** 2 * 25)
    d.modifica(o[1]["id"], dist=5.0)
    aprox("schimbata numai la una", sum(_vol(d)), math.pi * 4.5 ** 2 * 80)
    d.anuleaza(), d.anuleaza()
    ok("anuleaza: un pas pentru toate", d.anuleaza() and len(d.ops) == n0 and d.reface() and len(d.ops) == n0 + 4)
    ok("formele departate nu se ating", not d.se_ating([d.calculeaza(x) for x in o]))
    d.anuleaza()
    placa, mare = P[-1], next(p for p in P if p.descriere() == "Cerc Ø20")
    o = d.extrude_multe([dict(schita_id=1, profil=list(p.cheie), dist=h, sens="+", uneste=True) for p, h in ((placa, 10), (mare, 30))])
    ok("formele suprapuse se ating si se unesc", d.se_ating([d.calculeaza(x) for x in o]) and len(_vol(d)) == 1)
    aprox("volumul unirii", _vol(d)[0], placa.arie * 10 + mare.arie * 20)
    f = os.path.join(dt, "multe.m3d")
    d.salveaza(f)
    ok("grupul ramane in fisier", len(Document.deschide(f).grup(o[0]["id"])) == 2)
    one = d.extrude(2, d.schita(d.op(2)).profile[0].cheie, 5, "+")
    ok("o singura forma nu face grup", "grup" not in one and d.grup(one["id"]) == [])

    # multe goluri: taiate odata = pe rand
    g = os.path.join(dt, "grila.dxf")
    _grila(g)
    d = Document()
    d.importa([g])
    P = sorted(d.schita(d.op(1)).profile, key=lambda p: -p.arie)
    a = d.extrude(1, P[0].cheie, 20, "+")
    forme = [{"schita_id": 1, "profil": list(p.cheie)} for p in P[1:]]
    loc = [d.loc_gol(x, None, [a["id"]]) for x in forme]
    D = dict(fel="simplu", unghi=0.0, drept=0.0, dist=None)
    v0 = _vol(d)[0]
    o = d.gauri([dict(x, **y, **D) for x, y in zip(forme, loc)])
    aprox("40 de goluri drepte deodata", v0 - _vol(d)[0], 20 * sum(p.arie for p in P[1:]), 1e-3)   # elipsele: vezi solid.py
    ok("un singur pas de anulat", len(o) == 40 and d.anuleaza() and _vol(d) == [v0] and d.reface())
    d.modifica_gauri(o[3]["id"], {}, True, **dict(D, fel="stanta", drept=5.0, unghi=1.0))
    r, s = d.stare(), _pe_rand(d).stare()
    ok("40 de gauri de stanta: taiate odata = pe rand", not r["rele"] and not s["rele"] and
       abs(solid.volum(r["corpuri"][0]["forma"]) / solid.volum(s["corpuri"][0]["forma"]) - 1) < 1e-7)
    V, T, _m, F = solid.plasa(r["corpuri"][0]["forma"], 240)
    x, y, z = (V[T[:, k]] for k in range(3))
    v = float(np.einsum("ij,ij->i", x, np.cross(y, z)).sum() / 6)
    ok("suprafata afisata este inchisa, cu toate fetele", abs(v / _vol(d)[0] - 1) < 2e-3 and
       len(set(F)) == len(solid.fete(r["corpuri"][0]["forma"])), f"{v} / {_vol(d)[0]}")

    # viteza: ce nu s-a schimbat nu se mai calculeaza
    t = time.perf_counter()
    for _ in range(20):
        d.stare()
    t = (time.perf_counter() - t) / 20
    ok("starea neschimbata vine pe loc (sub 10 ms)", t < 0.01, f"{1000 * t:.1f} ms")
    r1 = d.stare()
    ok("starea este aceeasi pana se schimba ceva", d.stare() is r1)
    d.op(a["id"])["dist"] = 12.0
    aprox("dupa orice schimbare se reface", d.stare()["corpuri"][0]["forma"] is not r1["corpuri"][0]["forma"] and
          solid.cutie(d.stare()["corpuri"][0]["forma"])[1][2], 12.0, 1e-4)

    # un gol care nu se poate face nu le strica pe celelalte
    d = Document()
    d.importa([os.path.join(dt, "placa.dxf"), os.path.join(dt, "capac.dxf")])
    P = sorted(d.schita(d.op(1)).profile, key=lambda p: p.arie)
    a = d.extrude(1, P[-1].cheie, 20, "+")
    cerc = [{"schita_id": 1, "profil": list(p.cheie)} for p in P if p.descriere() == "Cerc Ø9"]
    departe = {"schita_id": 2, "profil": list(d.schita(d.op(2)).profile[0].cheie)}
    L = d.loc_gol(cerc[0], None, [a["id"]])
    s = d.stare(None, [dict(x, tip="gol", vizibil=True, id=-1 - k, **L, **D) for k, x in enumerate([*cerc[:2], departe, *cerc[2:]])])
    ok("golul din afara corpului se spune, celelalte raman", set(s["rele"]) == {-3})
    aprox("cele patru bune sunt taiate", P[-1].arie * 20 - solid.volum(s["corpuri"][0]["forma"]), 4 * math.pi * 4.5 ** 2 * 20)
    try:
        d.gauri([dict(x, **L, **D) for x in (*cerc, departe)])
        ok("un gol gresit nu intra in arbore", False)
    except solid.EroareSolid:
        ok("un gol gresit nu intra in arbore", len(d.ops) == 3)
    # al doilea gol porneste din muchia primului, amandoua in acelasi sir
    o = d.gauri([dict(x, **L, **dict(D, dist=8.0)) for x in cerc])
    sursa = {"sursa": {"op": o[0]["id"], "la": "sfarsit"}}
    d.gol(**sursa, **d.loc_gol(sursa, None, [a["id"]]), **dict(D, dist=4.0))
    x = Document()
    x.ops = [dict(q) for q in d.ops]
    aprox("gol din muchia altui gol, in acelasi sir", P[-1].arie * 20 - _vol(x)[0], math.pi * 4.5 ** 2 * (4 * 8 + 4))


def fereastra(dt, cap=None):
    R = Robot(dt, cap)
    w, Qt, T = R.w, R.Qt, R.T
    try:
        w.primeste([os.path.join(dt, "placa.dxf"), os.path.join(dt, "capac.dxf")])
        T.qWait(80)
        p, C = w.p_ext, [(12, 12, 0), (108, 12, 0), (12, 68, 0), (108, 68, 0)]
        # in afara comenzilor
        R.clic(C[0])
        ok("clic: o forma", len(w.alese) == 1)
        R.clic(C[1], ctrl=True)
        R.clic(C[2], ctrl=True)
        ok("Ctrl + clic aduna forme", len(w.alese) == 3 and w.st_text.text().startswith("3 forme"), w.st_text.text())
        ok("toate se vad alese", len(w.v._ev) == 6, str(len(w.v._ev)))
        R.clic(C[1], ctrl=True)
        ok("inca un Ctrl + clic o scoate", len(w.alese) == 2)
        R.clic((60, 0, 0))
        ok("clicul simplu alege una singura", len(w.alese) == 1 and w.sel[1].arie > 9000)

        # Extrude fara corpuri: fiecare clic aduna
        R.but(w.a_ext)
        ok("fara corpuri, clicurile aduna", w.cmd["multe"] and p.multe.isChecked() and p.multe.isVisible())
        R.scrie(p.dist, "20")
        T.keyClick(p.dist, Qt.Key_Return)
        T.qWait(80)
        ok("placa extrudata", len(w.v.corpuri) == 1 and not w.cmd)

        # Extrude cu corpuri: Ctrl la alegerea bazei, apoi butonul
        w.v.priveste("sus")
        R.clic((60, 130 - 30, 0))                 # discul Ø60
        R.but(w.a_ext)
        ok("cu corpuri se cere baza", w.cmd["pas"] == "baza" and not w.cmd["multe"])
        R.clic((155, 20, 0), ctrl=True)           # piesa separata
        ok("Ctrl + clic aduna si acum, baza ramane de ales", len(w.alese) == 2 and w.cmd["pas"] == "baza" and
           w.cmd["baza"] is None)
        T.mouseClick(p.multe, Qt.LeftButton)
        T.qWait(40)
        ok("butonul tine alegerea deschisa", p.multe.isChecked() and w.cmd["pas"] == "profil")
        w.v.priveste("sus")
        for q in C:
            R.clic((q[0] + 4.5, q[1], 0))
        ok("6 forme alese", len(w.alese) == 6 and "6 forme" in p.profil.text(), p.profil.text())
        R.clic((C[0][0] + 4.5, C[0][1], 0))
        ok("inca un clic scoate forma", len(w.alese) == 5)
        R.clic((C[0][0] + 4.5, C[0][1], 0))
        T.mouseClick(p.multe, Qt.LeftButton)
        T.qWait(40)
        ok("butonul ridicat: se alege baza", not p.multe.isChecked() and w.cmd["pas"] == "baza" and len(w.alese) == 6)
        w.v.priveste("izo")
        R.clic((60, 70, 20))                      # fata de sus a placii
        ok("baza comuna: fata placii", w.cmd["baza"] and w.cmd["baza"]["tip"] == "fata", str(w.cmd["baza"]))
        R.scrie(p.dist, "12,5")
        ok("se vad toate si intreaba de unire", len(w.v._prev) == 12 and p.unit.isVisible() and "6 forme" in p.mesaj.text(),
           p.mesaj.text())
        R.poza("60_multe_extrude")
        n = len(w.doc.ops)
        T.keyClick(p.dist, Qt.Key_Return)
        T.qWait(100)
        ok("6 extrudari, cele de pe placa unite cu ea", len(w.doc.ops) == n + 6 and len(w.v.corpuri) == 3, str(len(w.v.corpuri)))
        T.keyClick(w, Qt.Key_Z, Qt.ControlModifier)
        T.qWait(60)
        ok("Ctrl+Z le scoate pe toate odata", len(w.doc.ops) == n)
        T.keyClick(w, Qt.Key_Y, Qt.ControlModifier)
        T.qWait(60)

        # modificarea grupului
        w.modifica(w.doc.ops[-1]["id"])
        ok("la modificare: toate cele 6", p.toate.isVisible() and p.toate.isChecked() and "6" in p.toate.text() and
           not p.multe.isVisible())
        R.scrie(p.dist, "30")
        R.poza("61_modifica_grup")
        T.keyClick(p.dist, Qt.Key_Return)
        T.qWait(80)
        ok("distanta noua la toate", not w.cmd and [o["dist"] for o in w.doc.ops[-6:]] == [30.0] * 6)
        w.modifica(w.doc.ops[-1]["id"])
        R.bifa(p.toate)
        R.scrie(p.dist, "5")
        T.keyClick(p.dist, Qt.Key_Return)
        T.qWait(80)
        ok("fara bifa: numai una", [o["dist"] for o in w.doc.ops[-6:]] == [30.0] * 5 + [5.0])
        for _ in range(3):
            w.a_undo.trigger()
        ok("inapoi la placa", len(w.doc.ops) == n)

        # Gol cu mai multe forme alese dinainte
        g = w.p_gol
        corp = lambda: w.doc.evalueaza()[0][0]
        V0 = solid.volum(corp()["forma"])
        w.v.priveste("sus")
        for k, q in enumerate(C[:3]):
            R.clic((q[0] + 4.5, q[1], 0), ctrl=k > 0)
        T.keyClick(w, Qt.Key_G)
        T.qWait(60)
        ok("Gol ia toate formele alese", w.cmd and len(w.cmd["lista"]) == 3 and "3 forme" in g.forma.text() and
           g.fel["stift"].isVisible())
        w.v.priveste("sus")
        R.clic((C[3][0] + 4.5, C[3][1], 0), ctrl=True)
        ok("Ctrl + clic mai adauga una", len(w.cmd["lista"]) == 4 and w.cmd["pas"] == "loc")
        R.bifa(g.fel["stanta"])
        R.scrie(g.drept, "6")
        R.scrie(g.unghi, "1")
        ok("se vad 4 goluri", len(w.cmd["ops"]) == 4 and len(w.v._prev) == 16 and g.mesaj.text().startswith("4 goluri"),
           f"{len(w.v._prev)} {g.mesaj.text()}")
        T.mouseClick(g.multe, Qt.LeftButton)
        T.qWait(40)
        w.v.priveste("sus")
        R.clic((22, 30, 0))
        ok("butonul: clicul aduna un dreptunghi, felul ramane", len(w.cmd["lista"]) == 5 and g.fel_ales() == "stanta" and
           not g.fel["surub"].isVisible() and len(w.cmd["ops"]) == 5)
        w.v.priveste("izo")
        R.poza("62_multe_goluri")
        R.clic((60, 130 - 30, 0))
        ok("forma fara corp: se spune, OK inchis", len(w.cmd["lista"]) == 6 and not g.b_ok.isEnabled() and
           "nu se afla" in g.mesaj.text(), g.mesaj.text())
        R.clic((60, 130 - 30, 0))
        T.mouseClick(g.multe, Qt.LeftButton)
        T.qWait(40)
        ok("scoasa din lista, golurile sunt bune", len(w.cmd["ops"]) == 5 and g.b_ok.isEnabled() and w.cmd["pas"] == "loc")
        s0 = {x["loc"]["sens"] for x in w.cmd["lista"]}
        T.mouseClick(g.b_int, Qt.LeftButton)
        T.qWait(60)
        ok("din partea cealalta: toate", s0 == {"-"} and {x["loc"]["sens"] for x in w.cmd["lista"]} == {"+"})
        w.v.priveste("izo")
        R.clic((60, 70, 20))
        ok("clic pe fata de sus: toate pornesc de acolo", {x["loc"]["sens"] for x in w.cmd["lista"]} == {"-"} and
           "Z 20" in g.loc.text() and ";" not in g.loc.text(), g.loc.text())
        n = len(w.doc.ops)
        T.keyClick(w, Qt.Key_Return)
        T.qWait(100)
        V1 = solid.volum(corp()["forma"])
        ok("5 goluri, un singur grup", not w.cmd and len(w.doc.ops) == n + 5 and len(w.doc.grup(w.doc.ops[-1]["id"])) == 5
           and V1 < V0 - 30000)
        w.modifica(w.doc.ops[-2]["id"])
        ok("la modificare: toate cele 5", g.toate.isVisible() and g.toate.isChecked() and not g.multe.isVisible() and
           len(w.cmd["lista"]) == 1)
        R.scrie(g.drept, "10")
        T.keyClick(g.drept, Qt.Key_Return)
        T.qWait(100)
        ok("portiunea dreapta schimbata la toate", not w.cmd and [o["drept"] for o in w.doc.ops[-5:]] == [10.0] * 5 and
           solid.volum(corp()["forma"]) > V1)
        w.modifica(w.doc.ops[-2]["id"])
        ok("la un cerc apare si stiftul", g.fel["stift"].isVisible())
        R.bifa(g.fel["stift"])
        T.keyClick(w, Qt.Key_Return)
        T.qWait(60)
        ok("stift la toate, dar una nu e cerc: se spune care", w.cmd and "Stanta" in g.mesaj.text(), g.mesaj.text())
        R.bifa(g.toate)
        T.keyClick(w, Qt.Key_Return)
        T.qWait(80)
        ok("fara bifa se schimba numai unul", not w.cmd and [o["fel"] for o in w.doc.ops[-5:]].count("stift") == 1)
        R.poza("63_goluri_gata")

        # Sterge 2D ia toate formele alese; panoul Gauri nu are butonul
        w.v.priveste("sus")
        R.clic((60, 130 - 30, 0))
        R.clic((60, 130 - 12, 0), ctrl=True)
        ok("doua cercuri alese", len(w.alese) == 2)
        w.sterge_2d()
        ok("Sterge 2D porneste cu amandoua", len(w.cmd["ales"]) == 2)
        w.opreste()
        w.gauri()
        T.qWait(40)
        ok("la Gauri nu apar randurile de la forme", w.p_gauri.isVisible() and not w.p_gauri.multe.isVisible() and
           not w.p_gauri.toate.isVisible() and not w.p_gauri.forma.isVisible())
        R.poza("64_gauri")
        w.opreste()
    finally:
        w.doc.modificat = False
        w.close()
