"""Verificarea gaurilor puse direct pe corpuri (meniul Gauri) si a golurilor copiate pe alte corpuri (vezi autotest.py)."""
import math
import os

import numpy as np

from . import solid
from .autotest import Robot, _dxf, _prof, aprox, ok
from .autotest_goluri import _eroare
from .autotest_puncte import _pct
from .document import Document

PI = math.pi


def calcul(dt):
    # ---- golul copiat taie orice corp intalnit
    def patru(_d, m):
        for x in (0, 100, 200):
            m.add_lwpolyline([(x, 0), (x + 40, 0), (x + 40, 40), (x, 40)], close=True)
        m.add_circle((10, 10), 4)
    d, s, P = _prof(_dxf(dt, "patru.dxf", patru))
    plac = sorted((p for p in P if p.descriere().startswith("Contur")), key=lambda p: p.xmin)
    c8 = next(p for p in P if p.descriere() == "Cerc Ø8")
    a = d.extrude(s["id"], plac[0].cheie, 20, "+")
    cop = d.copiaza_corp(a["id"], 1, mod="liniar", d=[100.0, 0, 0])[0]       # fara gaura: copiat inainte
    b = d.extrude(s["id"], plac[2].cheie, 30, "+", {"tip": "plan", "cota": -5.0})      # mai gros: de la Z-5 la Z25
    jos = d.extrude(s["id"], plac[0].cheie, 10, "-", {"tip": "schita"})      # placa pe care sta prima
    vol = lambda k: solid.volum(next(c["forma"] for c in d.evalueaza()[0] if k in c["membri"]))
    g = d.gol(schita_id=s["id"], profil=list(c8.cheie), fel="stift",
              **d.loc_gol({"schita_id": s["id"], "profil": list(c8.cheie)}, None, [a["id"]]))
    aprox("originalul gaureste numai corpul lui", 32000 - vol(a["id"]), PI * 16 * 20)
    k = d.copiaza_corp(g["id"], 2, mod="liniar", d=[100.0, 0, 0])
    aprox("golul copiat pe alt corp", 32000 - vol(cop["id"]), PI * 16 * 20)
    aprox("in corpul mai gros ajunge pana jos, de la aceeasi inaltime", 48000 - vol(b["id"]), PI * 16 * 25)
    ok("placa de dedesubt ramane intreaga", abs(vol(jos["id"]) - 16000) < 1e-6 and not d.evalueaza()[1])
    st = d.stare()["st"]
    e2 = f"{k[0]['id']}:{cop['id']}:{g['id']}"
    ok("golul din alt corp are numele corpului", e2 in st and d.nume(e2) == "Copie 2 / Copie 1 / Stift 1", str(d.nume(e2)))
    c = next(c for c in d.evalueaza()[0] if cop["id"] in c["membri"])
    pc = d.puncte_corp(c)
    r = _pct(pc, 110, 10, 20)
    ok("si puncte de ales", r and r["op"] == e2, str(r))
    ax = d.axe(r)
    ok("axe pe golul copiat", np.allclose(d.stare()["st"][ax["id"]]["p0"], (110, 10, 20)) and
       {o["id"] for o in d.dependente(cop["id"])} == {ax["id"]} | set())
    m = d.copiaza_corp(k[0]["id"], 1, mod="liniar", d=[20.0, 20.0, 0])
    aprox("copia unei copii", 32000 - vol(cop["id"]), 2 * PI * 16 * 20)
    ok("langa toate corpurile: refuzat", "nu intalneste" in _eroare(
        lambda: d.copiaza_corp(g["id"], 1, mod="liniar", d=[0.0, 500.0, 0])))
    f = os.path.join(dt, "alte.m3d")
    d.salveaza(f)
    ok("salvat si deschis la fel", np.allclose([solid.volum(c["forma"]) for c in d.evalueaza()[0]],
                                              [solid.volum(c["forma"]) for c in Document.deschide(f).evalueaza()[0]]))
    d.sterge(m[0]["id"])

    # ca la utilizator: corpul copiat in cerc, apoi golul copiat la fel
    d, s, P = _prof(os.path.join(dt, "placa.dxf"))
    pr = {p.descriere(): p for p in P}
    a = d.extrude(s["id"], pr["Contur 30 x 45"].cheie, 12, "+")
    d.copiaza_corp(a["id"], 3, mod="circular", axa="Z", c=[60.0, -60.0, 0.0], unghi=90.0)
    V = pr["Contur 30 x 45"].arie * 12
    top = {"tip": "fata", "op": a["id"], "fata": "sfarsit"}
    h = d.gauri([dict(fel="simplu", diam=6.0, sens="-", corp=a["id"], baza=top, pus={"pct": None, "d": [150.0, 30.0, 0]})])
    d.copiaza_corp(h[0]["id"], 3, mod="circular", axa="Z", c=[60.0, -60.0, 0.0], unghi=90.0)
    v = [V - solid.volum(c["forma"]) for c in d.evalueaza()[0]]
    ok("golul copiat in cerc gaureste toate cele 4 corpuri", len(v) == 4 and np.allclose(v, PI * 9 * 12, rtol=1e-5), str(v))

    # ---- gauri puse direct
    d, s, P = _prof(os.path.join(dt, "placa.dxf"))
    a = d.extrude(s["id"], pr["Contur 120 x 80"].cheie, 20, "+")
    V = pr["Contur 120 x 80"].arie * 20
    cu = lambda: V - solid.volum(d.evalueaza()[0][0]["forma"])
    fata = lambda q, n: d.refera(d.evalueaza()[0][0], np.array(q, float), np.array(n, float))
    top = fata((60, 40, 20), (0, 0, 1))
    pune = lambda pus, **k: d.gauri([dict(dict(sens="-", corp=a["id"], baza=top), **k, pus=x) for x in pus])
    xy = lambda *q: {"pct": None, "d": [*map(float, q), 0.0, 0.0][:3]}
    lam = dict(fel="surub", surub="lamaj", filet=8, gaura=9.0, lamaj=14.0, lamaj_h=8.6, diam=9.0)
    for nume, k, scos in (("simpla Ø10", dict(fel="simplu", diam=10.0), PI * 25 * 20),
                          ("simpla, adanca 7", dict(fel="simplu", diam=10.0, dist=7.0), PI * 25 * 7),
                          ("stift", dict(fel="stift", diam=8.0), PI * 16 * 20),
                          ("M10 pentru tarod", dict(fel="surub", surub="tarod", filet=10, diam=10.0), PI * 4.25 ** 2 * 20),
                          ("lamaj M8", lam, PI * (49 * 8.6 + 4.5 ** 2 * 11.4)),
                          ("stanta", dict(fel="stanta", diam=10.0, drept=6.0, unghi=1.0), PI * 25 * 6 + PI * 14 / 3 * (
                              25 + 5 * (5 + 14 * math.tan(math.radians(1))) + (5 + 14 * math.tan(math.radians(1))) ** 2))):
        pune([xy(30, 60)], **k)
        aprox("gaura " + nume, cu(), scos)
        d.anuleaza()
    pct = d.puncte_desen(s["id"])
    cen = [_pct(pct, x, y) for x in (12, 108) for y in (12, 68)]
    o = pune([{"pct": r, "d": [0.0, 0, 0]} for r in cen] + [xy(60, 40)], **lam)
    aprox("5 gauri odata: 4 puncte si o coordonata", cu(), 5 * PI * (49 * 8.6 + 4.5 ** 2 * 11.4))
    ok("un singur grup, cu nume", len(d.grup(o[0]["id"])) == 5 and [x["nume"] for x in o] == [
        f"Lamaj {k}" for k in range(1, 6)])
    d.modifica(s["id"], dx=3.0)
    st = d.stare()["st"]
    ok("gaurile din puncte se muta cu desenul", np.allclose(st[o[0]["id"]]["T"][:3, 3], (15, 12, 20)) and
       np.allclose(st[o[4]["id"]]["T"][:3, 3], (60, 40, 20)), str(st[o[0]["id"]]["T"][:3, 3]))
    d.anuleaza()
    d.modifica_gauri(o[1]["id"], {"pus": o[1]["pus"]}, fel="stift", diam=6.0, filet=None, surub=None)
    aprox("felul se schimba la toate odata", cu(), 5 * PI * 9 * 20)
    ok("si numele", d.op(o[4]["id"])["nume"].startswith("Stift"))
    d.modifica_gauri(o[4]["id"], {"pus": xy(60, 20)}, toate=False, fel="simplu", diam=12.0)
    aprox("sau numai la una", cu(), 4 * PI * 9 * 20 + PI * 36 * 20)
    ok("care si-a schimbat locul", np.allclose(d.stare()["st"][o[4]["id"]]["T"][:3, 3], (60, 20, 20)))
    d.modifica(a["id"], dist=30.0)
    ok("gaurile urmeaza fata corpului", d.stare()["st"][o[0]["id"]]["T"][2, 3] == 30 and not d.evalueaza()[1])
    for _ in range(4):
        d.anuleaza()
    ok("Anuleaza: toate odata", len(d.ops) == 2)
    ok("in afara corpului: refuzata, cu numarul ei", "Gaura 2: " in _eroare(
        lambda: pune([xy(60, 40), xy(300, 40)], fel="simplu", diam=5.0)) and len(d.ops) == 2)
    # masurat de la un punct
    o = pune([{"pct": _pct(pct, 92, 40), "d": [-20.0, 5.0, 0]}], fel="simplu", diam=5.0)
    ok("coordonate masurate de la un punct", np.allclose(d.stare()["st"][o[0]["id"]]["T"][:3, 3], (72, 45, 20)))
    d.anuleaza()

    # pe alte fete: laterala, dedesubt, inclinata, fundul altei gauri
    lat = fata((60, 0, 10), (0, -1, 0))
    o = d.gauri([dict(fel="simplu", diam=6.0, dist=15.0, sens="-", corp=a["id"], baza=lat, pus=xy(40, 0, 8))])
    T = d.stare()["st"][o[0]["id"]]["T"]
    aprox("gaura in fata laterala", cu(), PI * 9 * 15)
    ok("la X 40, Z 8, spre interior", np.allclose(T[:3, 3], (40, 0, 8)) and np.allclose(T[:3, 2], (0, -1, 0)), str(T))
    c = d.puncte_corp(d.evalueaza()[0][0])
    ok("centrul ei se poate alege", _pct(c, 40, 0, 8) and d.punct(_pct(c, 40, 0, 8), d.stare()["st"]).plan == "XZ")
    d.anuleaza()
    jos = fata((60, 40, 0), (0, 0, -1))
    d.gauri([dict(lam, sens="-", corp=a["id"], baza=jos, pus=xy(60, 40))])
    x = d.refera(d.evalueaza()[0][0], np.array([66.0, 40, 8.6]), np.array([0, 0, -1.0]))
    ok("lamajul de dedesubt este jos", x and x["fata"] == "mijloc", str(x))
    d.anuleaza()
    o = pune([xy(60, 40)], fel="simplu", diam=20.0, dist=8.0)
    fund = fata((60, 40, 12), (0, 0, 1))
    d.gauri([dict(fel="simplu", diam=6.0, sens="-", corp=fund["op"], baza=fund, pus={"pct": _pct(
        d.puncte_corp(d.evalueaza()[0][0]), 60, 40, 12), "d": [0.0, 0, 0]})])
    aprox("gaura din fundul altei gauri", cu(), PI * (100 * 8 + 9 * 12))

    def romb(_d, m):
        m.add_lwpolyline([(0, 0), (50, 50), (0, 100), (-50, 50)], close=True)
    d, s, P = _prof(_dxf(dt, "romb.dxf", romb))
    a = d.extrude(s["id"], P[0].cheie, 20, "+")
    r2 = math.sqrt(0.5)
    b = d.refera(d.evalueaza()[0][0], np.array([25.0, 25, 10]), np.array([r2, -r2, 0]))
    o = d.gauri([dict(fel="simplu", diam=8.0, dist=30.0, sens="-", corp=a["id"], baza=b, pus=xy(25, 25, 10))])
    aprox("gaura intr-o fata inclinata", 5000 * 20 - solid.volum(d.evalueaza()[0][0]["forma"]), PI * 16 * 30)
    k = d.copiaza_corp(o[0]["id"], 1, mod="oglinda", pe="y", pct=_pct(d.puncte_desen(s["id"]), 0, 0))
    aprox("si in oglinda", 5000 * 20 - solid.volum(d.evalueaza()[0][0]["forma"]), 2 * PI * 16 * 30)
    ok("fara erori", not d.evalueaza()[1] and k)


def fereastra(dt, cap=None):
    R = Robot(dt, cap)
    w, Qt, T = R.w, R.Qt, R.T
    v, p, c = w.v, w.p_gauri, w.p_cop
    corp = lambda k=0: solid.volum(w.doc.evalueaza()[0][k]["forma"])
    act = lambda i: (w.m_gau.actions()[i].trigger(), T.qWait(50))
    try:
        ok("Gauri asteapta un corp", not w.a_gauri.isEnabled())
        w.primeste([os.path.join(dt, "placa.dxf")])
        T.qWait(80)
        R.clic((60, 0, 0))
        R.but(w.a_ext)
        R.scrie(w.p_ext.dist, "20")
        T.keyClick(w.p_ext.dist, Qt.Key_Return)
        T.qWait(60)
        V0 = corp()
        ok("meniul Gauri: 6 feluri", w.a_gauri.isEnabled() and len(w.m_gau.actions()) == 6)
        act(4)
        ok("panoul cere suprafata", w.cmd["pas"] == "fata" and w.panou.currentWidget() is p and
           p.cod.currentData() == "lamaj" and p.lamaj.isVisible() and not p.b_origine.isVisible() and
           not p.diam.isVisible() and not p.b_ok.isEnabled())
        R.misca(R.pixel((60, 70, 20)))
        T.qWait(30)
        ok("suprafata de sub cursor", v._cheie_sub and v._cheie_sub[0] == "fata")
        R.clic((60, 70, 20))
        ok("dupa suprafata: X si Y, nu Z", w.cmd["pas"] == "puncte" and p.xyz[0].isVisible() and p.xyz[1].isVisible() and
           not p.xyz[2].isVisible() and "Z 20" in p.b_fata.text(), p.b_fata.text())
        w.v.priveste("sus")
        for q in ((12, 12, 0), (108, 12, 0), (108, 68, 0)):
            R.clic(q)
        ok("3 gauri din puncte", p.locuri.count() == 3 and len(v._prev) == 12 and p.b_ok.isEnabled() and
           "centru Ø9: X 12 Y 12" in p.locuri.item(0).text(), p.locuri.item(0).text() if p.locuri.count() else "")
        R.clic((108, 68, 0))
        ok("inca un clic o scoate", p.locuri.count() == 2)
        R.scrie(p.xyz[0], "60")
        R.scrie(p.xyz[1], "40")
        ok("coordonatele scrise se vad imediat", len(v._prev) == 12 and "3 gauri" in p.mesaj.text(), p.mesaj.text())
        R.poza("40_gauri")
        p.xyz[1].setFocus()
        T.keyClick(p.xyz[1], Qt.Key_Return)
        T.qWait(80)
        ok("Enter in casuta adauga gaura", w.cmd and p.locuri.count() == 3 and not p.scris)
        R.scrie(p.xyz[0], "500")
        ok("in afara corpului: spune care", not p.b_ok.isEnabled() and "Gaura 4" in p.mesaj.text(), p.mesaj.text())
        R.scrie(p.xyz[0], "60")
        R.scrie(p.xyz[1], "15")
        T.mouseClick(p.b_adauga, Qt.LeftButton)
        T.qWait(60)
        T.mouseClick(p.b_scoate, Qt.LeftButton)
        T.qWait(60)
        ok("Scoate ia gaura adaugata ultima", p.locuri.count() == 3 and "X 60 Y 40" in p.locuri.item(2).text(),
           p.locuri.item(2).text())
        T.mouseClick(p.b_ok, Qt.LeftButton)
        T.qWait(80)
        aprox("3 gauri cu lamaj", V0 - corp(), 3 * PI * (49 * 8.6 + 4.5 ** 2 * 11.4))
        ok("in arbore", "Lamaj 3   M8, Ø9 + Ø14 x 8,6" in w.arbore.topLevelItem(0).child(4).text(0),
           w.arbore.topLevelItem(0).child(4).text(0))

        # modificarea: toate odata, apoi alt loc pentru una
        w.modifica(w.doc.ops[-1]["id"])
        T.qWait(40)
        ok("se redeschide", p.cod.currentData() == "lamaj" and p.toate.isVisible() and "3 gauri" in p.toate.text() and
           p.xyz[0].valoare() == 60 and p.xyz[1].valoare() == 40 and p.b_ok.isEnabled(), p.toate.text())
        R.lista(p.cod, "simplu")
        R.scrie(p.diam, "7")
        R.scrie(p.xyz[1], "60")
        R.poza("41_modifica")
        T.mouseClick(p.b_ok, Qt.LeftButton)
        T.qWait(80)
        aprox("toate trei sunt acum Ø7", V0 - corp(), 3 * PI * 3.5 ** 2 * 20)
        ok("a treia s-a mutat", np.allclose(w.doc.stare()["st"][w.doc.ops[-1]["id"]]["T"][:3, 3], (60, 60, 20)))
        ok("numele noi", w.doc.ops[-1]["nume"].startswith("Gaura"))

        # masurat de la un punct, pe fata laterala
        v.priveste("izo")
        act(0)
        R.clic((60, 0, 8))
        ok("fata laterala: X si Z", p.xyz[0].isVisible() and p.xyz[2].isVisible() and not p.xyz[1].isVisible())
        T.mouseClick(p.b_origine, Qt.LeftButton)
        R.clic((60, 0, 20))
        ok("originea: mijlocul muchiei", "mijloc" in p.b_origine.text() and w.cmd["pas"] == "puncte", p.b_origine.text())
        R.scrie(p.xyz[0], "10")
        R.scrie(p.xyz[2], "-10")
        R.lista(p.strapuns, False)
        R.scrie(p.dist, "12")
        R.scrie(p.diam, "10")
        R.poza("42_laterala")
        V1 = corp()
        T.mouseClick(p.b_ok, Qt.LeftButton)
        T.qWait(80)
        g = w.doc.ops[-1]
        ok("gaura la 10 si -10 de mijlocul muchiei", np.allclose(w.doc.stare()["st"][g["id"]]["T"][:3, 3], (70, 0, 10)))
        aprox("adanca 12", V1 - corp(), PI * 25 * 12)

        # copierea unui gol pe alte corpuri, ca pe ecranul utilizatorului
        w.nou() if not w.doc.modificat else (setattr(w.doc, "modificat", False), w.nou())
        w.primeste([os.path.join(dt, "placa.dxf")])
        T.qWait(80)
        R.clic((140, 30, 0))
        R.but(w.a_ext)
        R.scrie(w.p_ext.dist, "12")
        T.keyClick(w.p_ext.dist, Qt.Key_Return)
        T.qWait(60)
        V = corp()
        w._pune_ales(2)
        w.a_c3.trigger()
        T.qWait(40)
        R.lista(c.mod, "circular")
        c.n.setValue(3)
        R.scrie(c.c[1], "-60")
        T.mouseClick(c.b_ok, Qt.LeftButton)
        T.qWait(80)
        act(1)
        ok("ultimul diametru ramane propus", p.diam.valoare() == 10 and not p.dist.isVisible())
        v.priveste("izo")
        R.clic((155, 40, 12))
        R.scrie(p.xyz[0], "150")
        R.scrie(p.xyz[1], "30")
        T.mouseClick(p.b_ok, Qt.LeftButton)
        T.qWait(80)
        w.a_c3.trigger()
        T.qWait(40)
        R.lista(c.mod, "circular")
        c.n.setValue(3)
        R.scrie(c.c[1], "-60")
        ok("golul se poate copia pe celelalte corpuri", c.b_ok.isEnabled(), c.mesaj.text())
        R.poza("43_pe_alte_corpuri")
        T.mouseClick(c.b_ok, Qt.LeftButton)
        T.qWait(80)
        ok("toate cele 4 corpuri sunt gaurite", len(w.doc.evalueaza()[0]) == 4 and np.allclose(
            [V - corp(k) for k in range(4)], PI * 25 * 12, rtol=1e-5), str([V - corp(k) for k in range(4)]))
        R.poza("44_gata")
    finally:
        w.doc.modificat = False
        w.close()
