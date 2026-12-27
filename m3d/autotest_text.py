"""Verificarea textului de pe piesa: contururile literelor, gravarea, relieful si comanda din fereastra."""
import os

import numpy as np

from . import desen_tehnic, litere, solid
from .autotest import Robot, aprox, ok
from .autotest_desen import placa
from .autotest_rotire import _rau
from .document import Document

SUS, FATA = {"tip": "fata", "op": 2, "fata": "sfarsit"}, {"tip": "fata", "op": 2, "fata": 0}


def _text(d, t, **k):
    k = dict(dict(corp=2, baza=SUS, pus={"pct": None, "d": [70, 25, 0]}, text=t, font="Arial", h=8.0, unghi=0.0, fel="gravat",
                  dist=0.5), **k)
    return d.text(litere=litere.scrie(t, k["font"], k["h"]), **k)


def _vol(d, k=0):
    return d.volum_corp(d.evalueaza()[0][k])


def calcul(dt):
    L = litere.scrie("OA8i", "Arial", 10.0)
    ok("litere: bucatile si golurile lor", [len(b) for b in L.bucati] == [2, 2, 3, 1, 1], str([len(b) for b in L.bucati]))
    a = litere.scrie("H", "Arial", 10.0).poligon.bounds
    aprox("inaltimea literelor mari", a[3] - a[1], 10, 0.1)
    aprox("  mijlocul textului in origine", a[1] + a[3], 0, 0.1)
    aprox("  aria exacta, ca a conturului", L.arie, L.poligon.area, 0.05)
    b = litere.scrie("H\nHHH", "Arial", 10.0).poligon.bounds
    aprox("doua randuri", b[3] - b[1], 26, 0.1)
    q = [f[0] for f in litere.fonturi() if not all(c.valid for z in litere.scrie("QR8B%&@Ø±șțăâî", f[0], 3.0).profile for c in z)]
    ok("toate fonturile dau contururi bune", "Arial" in [f[0] for f in litere.fonturi()] and not q, str(q))
    d = placa()
    v0 = _vol(d)
    o = _text(d, "OLC45 T3")
    aprox("gravat: scade aria literelor x adancimea", v0 - _vol(d), o["litere"].arie * 0.5, 0.05)
    ok("  numele", o["nume"] == "Text 1")
    v1 = _vol(d)
    p = _text(d, "Ø120\nȘtanță", baza=FATA, pus={"pct": None, "d": [110, 5, 10]}, h=5.0, fel="relief", dist=1.0)
    aprox("in relief, pe fata din fata: se adauga", _vol(d) - v1, p["litere"].arie, 0.05)
    T = d.stare()["st"][p["id"]]["T"]
    ok("  se citeste drept, din fata", np.allclose(T[:3, :3], [[1, 0, 0], [0, 0, -1], [0, 1, 0]]), str(T))
    aprox("  iese 1 mm", solid.cutie_exacta(d.evalueaza()[0][0]["forma"])[0][1], 4, 0.01)
    v2 = _vol(d)
    # ---- salvare: contururile raman in piesa
    f = os.path.join(dt, "text.m3d")
    d.salveaza(f)
    e = Document.deschide(f)
    ok("salvat si deschis la fel", abs(_vol(e) - v2) < 1e-6 and e.op(p["id"])["text"] == "Ø120\nȘtanță" and
       e.op(p["id"])["litere"].bucati == p["litere"].bucati)
    # ---- modificare, anulare, dependente
    d.text(o["id"], unghi=90.0, dist=1.0, pus={"pct": None, "d": [60, 55, 0]})
    aprox("modificat: alta adancime, rotit", v2 - _vol(d), o["litere"].arie * 0.5, 0.05)
    x = d.stare()["st"][o["id"]]["T"][:3, 0]
    ok("  scrie in sus", np.allclose(x, [0, 1, 0], atol=1e-9), str(x))
    d.anuleaza()
    aprox("  anulat", _vol(d), v2, 1e-6)
    ok("in afara piesei: se spune", "nu atinge" in _rau(lambda: _text(d, "X", pus={"pct": None, "d": [400, 0, 0]})))
    ok("relief in afara suprafetei: se spune", "iese" in _rau(lambda: _text(d, "OLC45", pus={"pct": None, "d": [212, 50, 0]}, fel="relief")))
    ok("  piesa a ramas neschimbata", abs(_vol(d) - v2) < 1e-6)
    # ---- golurile de dupa text, copia, montajul, desenul
    n = len(d.elemente(d.evalueaza()[0][0]))
    ok("literele nu dau puncte sau muchii de montaj", n == len(placa().elemente(placa().evalueaza()[0][0])), str(n))
    c = d.evalueaza()[0][0]
    m = np.array(o["litere"].profile[1][0].poligon.representative_point().coords[0])        # pe litera L
    ok("clic pe o litera gaseste textul", d.text_la(c, [70 + m[0], 25 + m[1], 19.5]) == o["id"] and d.text_la(c, [150, 80, 20]) is None)
    d.copiaza_corp(2, 1, mod="liniar", d=[0, 150, 0])
    ok("copia corpului are si textele", abs(_vol(d, 1) - v2) < 1e-3 and [k for k in d.evalueaza()[0][1]["membri"] if str(k).endswith(f":{o['id']}")] != [])
    D = desen_tehnic.Desen(d)
    ok("desenul tehnic: literele se vad de sus, pe amandoua corpurile", len(D.scrise("sus")) == 2 * sum(len(b) for b in o["litere"].bucati),
       str(len(D.scrise("sus"))))
    ok("  din stanga nu se vad", not D.scrise("stanga") and D.scrise("izo"))
    d.anuleaza()
    d.sterge(2)
    ok("sters cu corpul lui", not [x for x in d.ops if x["tip"] == "text"])


def fereastra(dt, cap):
    from PySide6 import QtCore
    from PySide6.QtTest import QTest
    Qt = QtCore.Qt
    r = Robot(dt, cap)
    w, clic, misca, pixel, poza = r.w, r.clic, r.misca, r.pixel, r.poza
    try:
        ok("Text: butonul asteapta un corp", w.a_text.text() == "Text" and not w.a_text.isEnabled())
        w.doc = placa()
        w.reface_tot()
        w.v.priveste("izo")
        QTest.qWait(30)
        w.a_text.trigger()
        QTest.qWait(30)
        p = w.p_text
        ok("se deschide panoul cu caseta de text", w.cmd["tip"] == "text" and w.panou.currentWidget() is p and p.text.hasFocus() and
           not p.b_ok.isEnabled() and "Scrieti textul" in p.mesaj.text(), p.mesaj.text())
        QTest.keyClicks(p.text, "Def 12")
        QTest.keyClick(p.text, Qt.Key_Return)
        QTest.keyClicks(p.text, "OLC45")
        QTest.qWait(250)
        ok("Enter = rand nou; literele nu pornesc alte comenzi", p.text.toPlainText() == "Def 12\nOLC45" and w.cmd["tip"] == "text", p.text.toPlainText())
        ok("  cere locul", "Clic pe piesa" in p.mesaj.text() and p.xyz[0].isHidden(), p.mesaj.text())
        p.h.pune(8)
        misca(pixel((60, 60, 20)))
        ok("suprafata de sub cursor", (w.v._cheie_sub or ("",))[0] == "fata", str(w.v._cheie_sub))
        clic((60, 60, 20))
        ok("clic: textul vine acolo", w.cmd["baza"]["op"] == 2 and p.b_ok.isEnabled() and len(w.v._prev) == 2 and
           np.allclose(p.coordonate()[:2], [60, 60], atol=1.01) and p.xyz[2].isHidden(), str(p.coordonate()) + p.mesaj.text())
        ok("  se spune cat de mare este", "mm" in p.mesaj.text() and "iese" not in p.mesaj.text(), p.mesaj.text())
        poza("80_text_piesa")
        p.xyz[0].pune(15)
        QTest.qWait(250)
        ok("iese din piesa: avertizare", "iese din suprafata" in p.mesaj.text() and p.b_ok.isEnabled(), p.mesaj.text())
        p.xyz[0].pune(-90)
        QTest.qWait(250)
        ok("langa piesa: OK oprit", not p.b_ok.isEnabled())
        clic((30, 85, 20))
        ok("clic pe centrul unei gauri: se prinde de el", w.cmd["pct"] and w.cmd["pct"]["pct"] == "centru" and p.coordonate() == [0, 0, 0] and
           "gaura" not in p.mesaj.text(), str(w.cmd["pct"]))
        p.b_origine.click()
        ok("  masurat iar de la origine, pe loc", w.cmd["pct"] is None and np.allclose(p.coordonate()[:2], [30, 85]), str(p.coordonate()))
        clic((60, 60, 20))
        v0 = w.doc.volum_corp(w.doc.evalueaza()[0][0])
        QTest.keyClick(p.text, Qt.Key_Return, Qt.ControlModifier)
        QTest.qWait(60)
        o = w.doc.ops[-1]
        ok("Ctrl+Enter = gata", not w.cmd and o["tip"] == "text" and o["text"] == "Def 12\nOLC45" and w._oid() == o["id"], str(o.get("text")))
        ok("  gravat", w.doc.volum_corp(w.doc.evalueaza()[0][0]) < v0)
        t = w.arbore.currentItem()
        ok("  in arbore", t.text(0) == 'Text 1   "Def 12 OLC45"' and "Gravat" in t.toolTip(0), t.text(0))
        poza("81_text_gravat")
        w.modifica(o["id"])
        ok("dublu-clic il redeschide", w.cmd and p.text.toPlainText() == "Def 12\nOLC45" and p.b_ok.isEnabled(), p.mesaj.text())
        w.v.priveste("fata")
        clic((110, 5, 10))
        p.fel.setCurrentIndex(p.fel.findData("relief"))
        p.fel.activated.emit(p.fel.currentIndex())
        p.h.pune(5)
        p.dist.pune(1)
        w._txt_gata()
        ok("mutat pe fata din fata, in relief", not w.cmd and w.doc.op(o["id"])["baza"]["fata"] == 0 and w.doc.volum_corp(w.doc.evalueaza()[0][0]) > v0 and
           w.doc.op(o["id"])["fel"] == "relief", p.mesaj.text())
        w.v.priveste("izo")
        poza("82_text_relief")
        w._istoric(w.doc.anuleaza)
        ok("Ctrl+Z", w.doc.op(o["id"])["fel"] == "gravat")
        w.text()
        ok("la textul urmator raman felul si marimea", p.fel.currentData() == "relief" and p.h.valoare() == 5 and p.text.toPlainText() == "")
        QTest.keyClick(p.text, Qt.Key_Escape)
        ok("Esc renunta", not w.cmd and len([x for x in w.doc.ops if x["tip"] == "text"]) == 1)
        w.v.priveste("sus")
        w._pune_ales(None)
        q = np.array(o["litere"].profile[0][0].poligon.buffer(-0.35).representative_point().coords[0])
        T = w.doc.stare()["st"][o["id"]]["T"]
        clic(tuple(T[:3, :3] @ (*q, -0.5) + T[:3, 3]))
        ok("clic pe o litera o alege in arbore", w._oid() == o["id"], str(w._oid()))
    finally:
        w.doc.modificat = False
        w.close()
