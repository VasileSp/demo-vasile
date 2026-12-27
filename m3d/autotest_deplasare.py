"""Verificarea tabului Deplasare: calculul, legatura cu celelalte operatii, fisierul si fereastra."""
import math
import os

import numpy as np

from . import solid
from .autotest import Robot, aprox, ok
from .autotest_desen import _cerc, _doc, _drept, _gol
from .autotest_rotire import _rau
from .document import Document


def _piesa():
    """Bloc 60 x 40 x 20 cu gaura Ø10 in (15, 20) si un bolt separat Ø8 x 30 in (100, 20); desenul are si o linie libera."""
    d, s = _doc(_drept(0, 0, 60, 40) + [_cerc(15, 20, 5), _cerc(100, 20, 4), {"t": "L", "a": [0.0, 80.0], "b": [50.0, 80.0]}])
    a = d.extrude(s["id"], (0, 1, 2, 3), 20, "+")["id"]
    _gol(d, s, (4,), a, fel="simplu")
    b = d.extrude(s["id"], (5,), 30, "+")["id"]
    return d, s["id"], a, b


def _cutie(d, oid):
    return np.round(np.array(solid.cutie_exacta(d.corp_al(oid)["forma"])), 4) + 0.0


def _este(d, oid, a, b):
    return np.allclose(_cutie(d, oid), [a, b], atol=2e-3)


def _pct(d, oid, fel, p):
    """Punctul important al corpului cel mai apropiat de p."""
    return min((q for q in d.puncte_corp(d.corp_al(oid)) if q["fel"] == fel), key=lambda q: np.linalg.norm(q["p"] - p))["ref"]


def calcul(dt):
    d, sid, a, b = _piesa()
    V = solid.volum(d.corp_al(a)["forma"])
    m = d.muta(a, "translatie", d=[10.0, -5.0, 2.5])
    ok("translatie", _este(d, a, [10, -5, 2.5], [70, 35, 22.5]) and m["nume"] == "Deplasare 1", str(_cutie(d, a)))
    ok("  celalalt corp si desenul raman pe loc", _este(d, b, [96, 16, 0], [104, 24, 30]) and np.allclose(d.puncte_desen(sid)[0]["p"][2], 0))
    aprox("  acelasi volum", solid.volum(d.corp_al(a)["forma"]), V)
    ok("  corpul se gaseste si dupa deplasare", d.corp_al(m["id"])["id"] == a)
    d.modifica(m["id"], d=[0.0, 0.0, 7.0])
    ok("  modificata", _este(d, a, [0, 0, 7], [60, 40, 27]))
    d.anuleaza()
    ok("  Anuleaza", _este(d, a, [10, -5, 2.5], [70, 35, 22.5]))
    d.anuleaza()
    # ---- punct pe punct
    c = _pct(d, b, "centru", [100, 20, 0])
    g = _pct(d, a, "centru", [15, 20, 20])
    m = d.muta(b, "punct", a=c, b={"pct": g})
    ok("punct pe punct: boltul pe gaura", _este(d, b, [11, 16, 20], [19, 24, 50]), str(_cutie(d, b)))
    d.modifica(a, dist=35.0)
    ok("  urmeaza piesa cand se modifica", _este(d, b, [11, 16, 35], [19, 24, 65]), str(_cutie(d, b)))
    d.modifica(m["id"], b={"d": [1.0, 2.0, 3.0]})
    ok("  la coordonate scrise", _este(d, b, [-3, -2, 3], [5, 6, 33]))
    q = next(q for q in d.puncte_desen(sid) if q["el"] == 6 and q["fel"] == "mijloc")
    d.modifica(m["id"], b={"pct": q["ref"]})
    ok("  pe un punct din desen", _este(d, b, [21, 76, 0], [29, 84, 30]))
    ok("  sterge ce tine de punct: deplasarea depinde de el", m["id"] in [o["id"] for o in d.dependente(a)] or m["id"] in [o["id"] for o in d.dependente(sid)])
    d.modifica(a, dist=20.0)
    d.sterge(m["id"])
    # ---- rotatii
    m = d.muta(a, "rotatie", axa=2, prin="origine", unghi=90.0)
    ok("rotatie Z prin origine", _este(d, a, [-40, 0, 0], [0, 60, 20]) and m["nume"] == "Rotatie 1", str(_cutie(d, a)))
    d.modifica(m["id"], prin="mijloc")
    ok("  prin mijlocul corpului", _este(d, a, [10, -10, 0], [50, 50, 20]))
    d.modifica(m["id"], axa=0, unghi=-90.0)
    ok("  in jurul lui X", _este(d, a, [0, 10, -10], [60, 30, 30]))
    d.modifica(m["id"], axa=1, unghi=90.0, prin={"pct": _pct(d, b, "centru", [100, 20, 0])})
    ok("  Y, printr-un punct ales", _este(d, a, [100, 0, 40], [120, 40, 100]), str(_cutie(d, a)))
    d.modifica(m["id"], axa={"m": {"op": sid, "tip": "muchie", "el": 6, "la": "start"}}, unghi=180.0, prin=None)
    ok("  in jurul unei linii din desen", _este(d, a, [0, 120, -20], [60, 160, 0]), str(_cutie(d, a)))
    d.modifica(m["id"], axa={"m": {"op": b, "tip": "axa", "el": 5, "la": ""}}, unghi=180.0)
    ok("  in jurul axei boltului", _este(d, a, [140, 0, 0], [200, 40, 20]), str(_cutie(d, a)))
    # ---- ce urmeaza dupa: gol pe suprafata mutata, copie, cota
    g = d.gauri([dict(fel="simplu", dist=None, unghi=0.0, drept=0.0, filet=None, surub=None, gaura=None, lamaj=None, lamaj_h=None, diam=6.0,
                      baza={"tip": "fata", "op": a, "fata": "sfarsit"}, corp=a, sens="-", pus={"pct": None, "d": [150.0, 10.0, 0.0]})])[0]
    aprox("gaura pusa dupa rotire", V - solid.volum(d.corp_al(a)["forma"]), math.pi * 9 * 20)
    k = d.copiaza_corp(a, 1, mod="liniar", d=[0.0, 100.0, 0.0], c=[0.0] * 3, axa="Z", unghi=90.0, pct=None, pe="y")[0]
    ok("copia corpului mutat", _este(d, k["id"], [140, 100, 0], [200, 140, 20]))
    m2 = d.muta(k["id"], "translatie", d=[0.0, 0.0, 50.0])
    ok("  si copia se muta", _este(d, k["id"], [140, 100, 50], [200, 140, 70]) and _este(d, a, [140, 0, 0], [200, 40, 20]))
    # ---- asezat pe un plan
    d2, sid, a, b = _piesa()
    m = d2.muta(a, "asaza", fata={"tip": "fata", "op": a, "fata": 1}, plan="XY", sens=1)          # fata x = 60 vine jos
    ok("suprafata pe plan, corpul deasupra", _este(d2, a, [20, 0, 0], [40, 40, 60]), str(_cutie(d2, a)))
    d2.modifica(m["id"], sens=-1)
    ok("  dedesubt", _este(d2, a, [20, 0, -60], [40, 40, 0]), str(_cutie(d2, a)))
    d2.modifica(m["id"], fata={"tip": "fata", "op": a, "fata": "sfarsit"}, sens=1)
    ok("  intors cu fata de sus in jos", _este(d2, a, [0, 0, 0], [60, 40, 20]) and
       abs(d2.element({"tip": "fata", "op": a, "fata": "sfarsit"}, d2.stare()["st"])["d"][2] + 1) < 1e-9)
    p = d2.fa_plan(fel="inclinat", baza="XY", cota=0.0, axa="x", unghi=30.0, loc=0.0)
    m3 = d2.muta(b, "asaza", fata={"tip": "fata", "op": b, "fata": "start"}, plan=p["id"], sens=1)
    u = d2.element({"tip": "axa", "op": b, "el": 5, "la": ""}, d2.stare()["st"])["d"]
    ok("  pe un plan inclinat: boltul perpendicular pe el", abs(abs(u @ d2.plan_ref(p["id"]).n) - 1) < 1e-9 and m3["id"] in [o["id"] for o in d2.dependente(p["id"])])
    # ---- greseli si fisierul
    r = _rau(lambda: d2.muta(a, "punct", a=_pct(d2, b, "centru", [100, 20, 0]), b={"d": [0.0, 0, 0]}))
    ok("punct de pe alt corp: se spune", "nu mai este pe corp" in r, r)
    f = os.path.join(dt, "mutat.m3d")
    d.salveaza(f)
    e = Document.deschide(f)
    ok("salvat si deschis la fel", all(np.allclose(_cutie(d, o["id"]), _cutie(e, o["id"])) for o in d.ops if o["tip"] in ("extrude", "copie3d")) and not e.evalueaza()[1])
    d.sterge(b)
    ok("sters corpul dupa care se rotea: pleaca si rotatia", not any(o["tip"] == "muta" and isinstance(o["axa"], dict) for o in d.ops) and g["id"] in [o["id"] for o in d.ops] and
       m2["id"] in [o["id"] for o in d.ops])


def fereastra(dt, cap):
    R = Robot(dt, cap)
    w, T, Qt, clic, misca, pixel, poza = R.w, R.T, R.Qt, R.clic, R.misca, R.pixel, R.poza
    p = w.p_muta
    d, sid, a, b = _piesa()
    f = os.path.join(dt, "bloc.m3d")
    d.salveaza(f)
    try:
        ok("tabul Deplasare, fara corpuri: inactiv", [x.text() for x in w.a_mut.values()] == ["Translatie", "Punct pe punct", "Roteste X", "Roteste Y", "Roteste Z",
                                                                                         "Roteste pe o axa", "Asaza pe plan"] and not w.a_mut["punct"].isEnabled())
        w.deschide(f)
        d = w.doc
        w.taburi.setCurrentIndex(w.taburi.count() - 1)
        T.qWait(50)

        def but(k):
            T.mouseClick(w.taburi.currentWidget().widgetForAction(w.a_mut[k]), Qt.LeftButton)
            T.qWait(60)
        but("translatie")
        ok("translatie: cere corpul", w.cmd and w.cmd["pas"] == "corp" and p.b_corp.isChecked() and not p.b_ok.isEnabled() and w.a_mut["translatie"].isChecked())
        clic((40, 30, 20))
        ok("  corpul ales cu clic", w.cmd["corp"] == a and w.cmd["pas"] == "gata" and "Extrude 1" in p.b_corp.text())
        R.scrie(p.d[0], "-20")
        R.scrie(p.d[2], "15")
        ok("  se vede mutat inainte de OK", np.allclose(solid.cutie(w.v.corpuri[a]["forma"])[0], [-20, 0, 15], atol=0.02) and p.b_ok.isEnabled() and
           "X -20, Z 15" in p.mesaj.text(), p.mesaj.text())
        poza("A0_translatie")
        T.keyClick(p.d[2], Qt.Key_Return)
        T.qWait(60)
        t = w.arbore.topLevelItem(0).child(len(d.ops) - 1).text(0)
        ok("  in arbore", not w.cmd and t.startswith("Deplasare 1") and "X -20, Z 15" in t, t)
        w.modifica(d.ops[-1]["id"])
        ok("  se redeschide", p.d[0].valoare() == -20 and w.cmd["pas"] == "gata")
        T.keyClick(p, Qt.Key_Escape)
        T.qWait(40)
        w._istoric(d.anuleaza)
        ok("  Anuleaza", len(d.ops) == 4)
        # ---- punct pe punct
        w.v.priveste("izo")
        but("punct")
        ok("punct pe punct: cere punctul", w.cmd["pas"] == "a" and len(w.cmd["puncte"]) > 8)
        clic((100, 20, 30))
        ok("  centrul boltului", w.cmd["a"] and w.cmd["a"]["pct"] == "centru" and w.cmd["corp"] == b and w.cmd["pas"] == "b" and p.la[0].valoare() == 100, str(w.cmd["a"]))
        poza("A1_punct_locul")
        clic((15, 20, 20))
        ok("  in centrul gaurii", _este_v(w, b, [11, 16, -10], [19, 24, 20]) and p.la[2].valoare() == 20, p.mesaj.text())
        q = (0, 90, 0)
        misca(pixel(q))
        clic(q)
        ok("  clic in planul de lucru: rotunjit", "d" in w.cmd["b"] and abs(p.la[2].valoare()) < 1e-9 and abs(p.la[1].valoare() - 90) < 1 and
           p.la[1].valoare() == round(p.la[1].valoare(), 1), str(w.cmd["b"]))
        clic((45, 30, 20))
        ok("  clic pe o suprafata", p.la[2].valoare() == 20 and abs(p.la[0].valoare() - 45) < 1, str(w.cmd["b"]))
        R.scrie(p.la[0], "5")
        R.scrie(p.la[1], "6")
        R.scrie(p.la[2], "30")
        ok("  coordonate scrise", _este_v(w, b, [1, 2, 0], [9, 10, 30]))
        T.mouseClick(p.b_a, Qt.LeftButton)
        T.qWait(40)
        ok("  alt punct de pe corp: corpul se vede din nou unde era", w.cmd["pas"] == "a" and _este_v(w, b, [96, 16, 0], [104, 24, 30]))
        clic((100, 20, 30))
        T.keyClick(w, Qt.Key_Return)
        T.qWait(60)
        ok("  Enter", not w.cmd and _este(w.doc, b, [1, 2, 0], [9, 10, 30]) and w.doc.ops[-1]["b"] == {"d": [5, 6, 30]}, str(w.doc.ops[-1]))
        w._istoric(d.anuleaza)
        # ---- rotatii
        w._pune_ales(a)
        but("rz")
        ok("rotatie: corpul ales in arbore", w.cmd["corp"] == a and w.cmd["pas"] == "gata" and p.axa.currentData() == 2 and _este_v(w, a, [10, -10, 0], [50, 50, 20]) and w.a_mut["rz"].isChecked())
        R.scrie(p.unghi, "30")
        poza("A2_rotatie")
        R.lista(p.prin, "pct")
        ok("  prin alt punct: cere punctul", w.cmd["pas"] == "prin" and _este_v(w, a, [0, 0, 0], [60, 40, 20]) and not p.b_ok.isEnabled())
        clic((100, 20, 30))
        R.scrie(p.unghi, "180")
        ok("  in jurul boltului", _este_v(w, a, [140, 0, 0], [200, 40, 20]), p.mesaj.text())
        R.lista(p.axa, "m")
        ok("  o muchie: cere muchia", w.cmd["pas"] == "axa" and p.b_m.isVisible() and not p.prin.isVisible())
        misca(pixel((30, 0, 20)))
        ok("  muchia de sub cursor", (w.v._cheie_sub or ("",))[0] == "el")
        clic((30, 0, 20))
        R.scrie(p.unghi, "90")
        ok("  in jurul muchiei", p.b_ok.isEnabled() and abs(solid.cutie(w.v.corpuri[a]["forma"])[1][0] - 60) < 0.02 and not _este_v(w, a, [0, 0, 0], [60, 40, 20]), p.mesaj.text())
        poza("A3_rotatie_muchie")
        T.mouseClick(p.b_ok, Qt.LeftButton)
        T.qWait(60)
        t = w.arbore.topLevelItem(0).child(len(w.doc.ops) - 1).text(0)
        ok("  in arbore", "90°" in t and "muchie" in t, t)
        w._istoric(d.anuleaza)
        w._pune_ales(None)
        # ---- pe plan
        w.v.priveste("izo")
        but("asaza")
        ok("pe plan: cere suprafata", w.cmd["pas"] == "fata" and p.plan.isVisible() and p.plan.currentText() == "XY")
        clic((30, 0, 6))
        ok("  fata din fata vine jos", _este_v(w, a, [0, 10, 0], [60, 30, 40]), str(solid.cutie(w.v.corpuri[a]["forma"])))
        T.mouseClick(p.b_int, Qt.LeftButton)
        T.qWait(200)
        ok("  de partea cealalta", _este_v(w, a, [0, 10, -40], [60, 30, 0]))
        R.lista(p.plan, "YZ")
        poza("A4_pe_plan")
        T.mouseClick(p.b_ok, Qt.LeftButton)
        T.qWait(60)
        ok("  OK", w.doc.ops[-1]["plan"] == "YZ" and abs(_cutie(w.doc, a)[1][0]) < 1e-6 or abs(_cutie(w.doc, a)[0][0]) < 1e-6, str(_cutie(w.doc, a)))
        w.muta("translatie")
        T.keyClick(w, Qt.Key_Escape)
        ok("Esc renunta", not w.cmd)
    finally:
        w.doc.modificat = False
        w.close()


def _este_v(w, oid, a, b):
    """Corpul, asa cum se vede acum."""
    k = next(k for k, c in w.v.corpuri.items() if oid in c["corp"]["membri"])
    return np.allclose(solid.cutie(w.v.corpuri[k]["forma"]), [a, b], atol=0.03)
