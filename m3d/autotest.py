"""Verificare automata: python modelare3d.py --autotest raport.txt   (--capturi in plus: imaginile ferestrei).
--calcul / --fereastra ruleaza numai o parte (se pot porni amandoua deodata, cu rapoarte diferite).
Calculul se verifica fata de valori exacte; fereastra se conduce cu clicuri si taste reale (in afara ecranului)."""
import json
import math
import os
import sys
import tempfile
import traceback

import ezdxf
import numpy as np

from . import exemple, profile, solid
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
    ok("atinse: lista corpurilor in contact", [x["id"] for x in doc.atinse(doc.calculeaza(doc.op(e2)), e2)] == [e1])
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


def fereastra(dt, cap=None):
    from PySide6 import QtCore, QtGui, QtWidgets
    from PySide6.QtTest import QTest
    from .fereastra import Fereastra
    Qt = QtCore.Qt
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    w = Fereastra(QtCore.QSettings(os.path.join(dt, "setari.ini"), QtCore.QSettings.IniFormat))
    w.setAttribute(Qt.WA_ShowWithoutActivating)
    w.move(-6000, 0)
    w.show()
    QTest.qWait(300)
    app.setActiveWindow(w)                       # scurtaturile merg numai in fereastra activa (doar in Qt)

    def poza(nume):
        if cap:
            captura(w, os.path.join(cap, nume + ".png"))

    def pixel(p):                                # punct 3D -> punct Qt in vedere
        x, y = w.v._pixeli(np.array([p], float))[0]
        r = w.v.devicePixelRatioF()
        return QtCore.QPoint(round(x / r), round((w.v.render_window.GetSize()[1] - 1 - y) / r))

    def misca(q, but=Qt.NoButton):               # QTest.mouseMove ar muta cursorul adevarat al utilizatorului
        g = QtCore.QPointF(w.v.mapToGlobal(q))
        app.sendEvent(w.v, QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(q), g, Qt.NoButton, but,
                                             Qt.NoModifier))

    def rotita(q, sus=True):
        g = QtCore.QPointF(w.v.mapToGlobal(q))
        app.sendEvent(w.v, QtGui.QWheelEvent(QtCore.QPointF(q), g, QtCore.QPoint(), QtCore.QPoint(0, 120 if sus else -120),
                                             Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))

    def clic(p):
        q = pixel(p)
        misca(q)
        QTest.mouseClick(w.v, Qt.LeftButton, Qt.NoModifier, q)
        QTest.qWait(60)

    def but(a):
        QTest.mouseClick(w.toolbar.widgetForAction(a), Qt.LeftButton)
        QTest.qWait(60)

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
        w.doc.modificat = False
        p = os.path.join(dt, "f.m3d")
        w._scrie(p)
        w.nou()
        ok("piesa noua e goala", not w.doc.ops and not w.v.schite and not w.v.corpuri)
        w.deschide(p)
        ok("deschiderea reface corpurile", len(w.v.corpuri) == 2 and "f - modelare3d" in w.windowTitle())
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
        parti = [f for a, f in (("--calcul", lambda: calcul(dt)), ("--fereastra", lambda: fereastra(dt, cap)))
                 if a in sys.argv] or [lambda: calcul(dt), lambda: fereastra(dt, cap)]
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
