"""Verificarea butonului Revolve: corpurile de rotatie si comanda din fereastra."""
import math
import os

import numpy as np

from . import profile, solid
from .autotest import Robot, aprox, ok
from .document import Document

PI = math.pi


def _drept(x0, y0, x1, y1):
    return [{"t": "L", "a": list(a), "b": list(b)} for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
                                                               ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)))]


def _doc(els, plan="XY"):
    d = Document()
    return d, d.adauga_figura(els, plan)


def _rev(d, s, prof=None, **k):
    k.setdefault("ax", {"tip": "plan", "dir": 0})
    prof = prof or d.schita(s).profile[-1]
    return d.revolve([dict(schita_id=s["id"], profil=list(prof.cheie), **k)])[0]


def _corp(d, k=0):
    return d.evalueaza()[0][k]


def _rau(f):
    try:
        f()
    except solid.EroareSolid as e:
        return str(e)
    return ""


def arbore_trepte():
    """Jumatatea unui arbore: Ø40 x 30, apoi Ø60 x 20 cu colt R2, apoi Ø30 x 50; ultima linie este pe axa."""
    P = [(0, 0), (100, 0), (100, 15), (50, 15), (50, 28), (48, 30), (30, 30), (30, 20), (0, 20)]
    els = [{"t": "L", "a": list(map(float, a)), "b": list(map(float, b))} for a, b in zip(P, P[1:] + P[:1])]
    r = 2.0
    els[4] = {"t": "A", "a": [50.0, 28.0], "b": [48.0, 30.0], "m": [48 + r * math.cos(PI / 4), 28 + r * math.sin(PI / 4)],
              "c": [48.0, 28.0], "r": r, "ccw": True}
    return els


def calcul(dt):
    # ---- volumele, fata de valorile exacte
    d, s = _doc(_drept(0, 0, 50, 20))
    o = _rev(d, s)
    aprox("dreptunghi rotit in jurul laturii: cilindru", solid.volum(_corp(d)["forma"]), PI * 400 * 50)
    aprox("volumul din aria profilului", d.volum(o), PI * 400 * 50)
    d.modifica(o["id"], unghi=90.0)
    aprox("numai 90 de grade", solid.volum(_corp(d)["forma"]), PI * 100 * 50)
    a, b = solid.cutie_exacta(_corp(d)["forma"])
    ok("Z+: pleaca in sus din planul desenului", np.allclose(a, (0, 0, 0), atol=1e-5) and np.allclose(b, (50, 20, 20), atol=1e-5),
       f"{a} {b}")
    d.modifica(o["id"], sens="-")
    a, b = solid.cutie_exacta(_corp(d)["forma"])
    ok("Z-: in jos", np.allclose(a, (0, 0, -20), atol=1e-5) and abs(b[2]) < 1e-5, f"{a} {b}")
    d.modifica(o["id"], sens="=")
    a, b = solid.cutie_exacta(_corp(d)["forma"])
    ok("simetric", abs(a[2] + b[2]) < 1e-5 and abs(b[2] - 20 * math.sin(PI / 4)) < 1e-5, f"{a} {b}")
    for plan in ("XZ", "YZ"):
        e, q = _doc(_drept(5, 10, 25, 30), plan)
        _rev(e, q, unghi=360.0)
        aprox(f"inel din planul {plan}", solid.volum(_corp(e)["forma"]), PI * (900 - 100) * 20)
    d, s = _doc([{"t": "C", "c": [0.0, 20.0], "r": 5.0}])
    o = _rev(d, s)
    aprox("cerc rotit: tor", solid.volum(_corp(d)["forma"]), 2 * PI ** 2 * 20 * 25)
    d, s = _doc([{"t": "A", "a": [10.0, 0.0], "b": [-10.0, 0.0], "m": [0.0, 10.0], "c": [0.0, 0.0], "r": 10.0, "ccw": True},
                 {"t": "L", "a": [-10.0, 0.0], "b": [10.0, 0.0]}])
    o = _rev(d, s, ax={"tip": "linie", "op": s["id"], "el": 1})
    aprox("semicerc in jurul diametrului: sfera", solid.volum(_corp(d)["forma"]), 4 / 3 * PI * 1000)
    # ---- axa
    d, s = _doc(_drept(0, 10, 40, 20) + [{"t": "L", "a": [60.0, -5.0], "b": [60.0, 50.0], "aux": True}])
    ax = {"tip": "linie", "op": s["id"], "el": 4}
    o = _rev(d, s, ax=ax)
    aprox("axa: linie ajutatoare din desen", solid.volum(_corp(d)["forma"]), PI * (60 ** 2 - 20 ** 2) * 10)
    d.modifica(o["id"], ax={"tip": "plan", "dir": 1})
    aprox("axa Y a planului", solid.volum(_corp(d)["forma"]), PI * 1600 * 10)
    x = d.axe({"op": s["id"], "el": 2, "la": "", "pct": "mijloc"})
    ok("axa nu poate fi una facuta mai jos in arbore", "nu mai exista" in _rau(
        lambda: d.modifica(o["id"], ax={"tip": "axe", "op": x["id"], "dir": 0})))
    o2 = _rev(d, s, ax={"tip": "axe", "op": x["id"], "dir": 0})
    aprox("axa: Axe printr-un punct", solid.volum(_corp(d, 1)["forma"]), PI * 100 * 40)
    ok("  se sterge odata cu ele", {k["id"] for k in d.dependente(x["id"])} == {o2["id"]})
    pct = lambda el, f: {"op": s["id"], "el": el, "la": "", "pct": f}
    _rev(d, s, ax={"tip": "puncte", "a": pct(0, "capat"), "b": pct(0, "capat2")})
    aprox("axa prin doua puncte", solid.volum(_corp(d, 2)["forma"]), PI * 100 * 40)
    ok("axa prin mijlocul profilului: refuzata", "trece prin profil" in _rau(
        lambda: _rev(d, s, ax={"tip": "puncte", "a": pct(1, "mijloc"), "b": pct(3, "mijloc")})))
    ok("doua puncte la fel: refuzate", "diferite" in _rau(
        lambda: _rev(d, s, ax={"tip": "puncte", "a": pct(1, "mijloc"), "b": pct(1, "mijloc")})))
    ok("unghi gresit: refuzat", "360" in _rau(lambda: _rev(d, s, unghi=400.0)))

    e, q = _doc(_drept(0, 10, 40, 20))
    c = e.adauga_figura(_drept(0, 0, 10, 10), "XZ")
    e.extrude(c["id"], e.schita(c).profile[0].cheie, 5, "+")
    ok("axa din alt plan: refuzata", "planul desenului" in _rau(lambda: _rev(e, q, ax={"tip": "linie", "op": c["id"], "el": 1})))
    m = next(x for x in e.elemente(_corp(e)) if x["tip"] == "muchie" and abs(x["d"][0]) > 0.99 and np.allclose(x["p"][1:], 0))
    o = _rev(e, q, ax={"tip": "muchie", "m": m["ref"]})
    aprox("axa: muchia unui corp", solid.volum(_corp(e, 1)["forma"]), PI * 300 * 40)
    # ---- arbore in trepte: suprafete, cercuri, axa, puncte
    d, s = _doc(arbore_trepte())
    o = _rev(d, s, ax={"tip": "linie", "op": s["id"], "el": 0})
    c = _corp(d)
    k, st = o["id"], c["st"]
    aprox("arbore in trepte: volumul", solid.volum(c["forma"]), d.volum(o), 1e-7)
    f = d.fete_op(k, st)
    ok("4 suprafete plane, cu normala in afara", len(f) == 4 and all(
        abs(abs(n[0]) - 1) < 1e-9 for _i, _q, n in f) and {(round(q[0]), round(n[0])) for _i, q, n in f} ==
       {(0, -1), (30, -1), (50, 1), (100, 1)}, str(f))
    r = sorted(round(x["r"], 3) for x in d.elemente(c) if x["tip"] == "cerc")
    ok("cercurile muchiilor", r == [15, 15, 20, 20, 30], str(r))
    q = d.axa_la(c, np.array([10.0, 0, 20]))
    ok("axa cilindrului", q and np.allclose(np.abs(q["d"]), (1, 0, 0)) and d.axa_la(c, np.array([100.0, 3, 3])) is None)
    ok("capetele se recunosc ca baza", d.refera(c, np.array([100.0, 5, 5]), np.array([1.0, 0, 0])) ==
       {"tip": "fata", "op": k, "fata": 1})
    p = [x for x in d.puncte_corp(c) if x["fel"] == "centru"]
    ok("centrele cercurilor sunt pe axa", len(p) == 5 and all(np.allclose(x["p"][1:], 0) for x in p) and all(
        np.allclose(d.punct(x["ref"], st).p, x["p"]) for x in p))
    y = d.adauga_figura([{"t": "C", "c": [0.0, 0.0], "r": 10.0}], "YZ")
    e2 = d.extrude(y["id"], (0,), 25, "+", {"tip": "fata", "op": k, "fata": 1}, True)
    aprox("extrude pe capatul arborelui, unit", solid.volum(_corp(d)["forma"]), d.volum(o) + PI * 100 * 25, 1e-6)
    ok("  un singur corp", len(d.evalueaza()[0]) == 1 and d.stare()["uniri"][e2["id"]] == [k])
    pl = d.fa_plan(fel="suprafata", baza={"tip": "fata", "op": k, "fata": 1}, cota=3.0)
    ok("plan pe capatul arborelui", pl["asezare"] == {"std": "YZ", "cota": 103.0}, str(pl["asezare"]))
    # ---- gauri in corpul de rotatie
    g = d.adauga_figura([{"t": "C", "c": [15.0, 0.0], "r": 3.0}, {"t": "C", "c": [40.0, 0.0], "r": 4.0}])
    v0 = solid.volum(_corp(d)["forma"])
    for i, nume in ((0, "gaura transversala in Ø40"), (1, "gaura transversala in Ø60")):
        forma = dict(schita_id=g["id"], profil=[i])
        l = d.loc_gol(forma, None, [k])
        d.gol(fel="simplu", **forma, **l)
        ok(nume, l["baza"]["tip"] == "plan" and abs(l["baza"]["cota"] - (20, 30)[i]) < 2e-4 and not d.stare()["rele"], str(l))
    # cilindru R taiat de unul r: 8 * integrala lui sqrt(R2 - x2) sqrt(r2 - x2)
    x, w = np.polynomial.legendre.leggauss(200)
    t = (x + 1) * PI / 4
    ref = sum(8 * float((w * PI / 4 * np.sqrt(R * R - (r * np.sin(t)) ** 2) * (r * np.cos(t)) ** 2).sum()) for R, r in ((20, 3), (30, 4)))
    aprox("  volumul ramas", solid.volum(_corp(d)["forma"]), v0 - ref, 5e-5)    # atat greseste integrarea OpenCASCADE
    # ---- sfera gaurita prin varf, unde nicio muchie nu ajunge
    d, s = _doc([{"t": "A", "a": [10.0, 0.0], "b": [-10.0, 0.0], "m": [0.0, 10.0], "c": [0.0, 0.0], "r": 10.0, "ccw": True},
                 {"t": "L", "a": [-10.0, 0.0], "b": [10.0, 0.0]}, {"t": "C", "c": [2.0, 1.0], "r": 3.0}])
    o = _rev(d, s, [p for p in d.schita(s).profile if len(p.cheie) == 2][0], ax={"tip": "linie", "op": s["id"], "el": 1})
    forma = dict(schita_id=s["id"], profil=[2])
    d.gol(fel="simplu", **forma, **d.loc_gol(forma, None, [o["id"]]))
    ok("sfera strapunsa", len(d.evalueaza()[0]) == 1 and not d.stare()["rele"])
    d.anuleaza()
    d.gol(fel="stanta", drept=2.0, unghi=1.0, **forma, **d.loc_gol(forma, None, [o["id"]]))
    ok("gaura de stanta in sfera", not d.stare()["rele"])
    # ---- rotire incompleta: capetele
    d, s = _doc(_drept(0, 10, 40, 20))
    o = _rev(d, s, unghi=120.0)
    c = _corp(d)
    f = {i: (q, n) for i, q, n in d.fete_op(o["id"], c["st"])}
    ok("120 de grade: capete si discuri", set(f) == {"start", "sfarsit", 1, 3} and np.allclose(f["start"][1], (0, 0, -1)) and
       np.allclose(f["sfarsit"][1], (0, -math.sin(math.radians(120)), math.cos(math.radians(120)))), str(f["sfarsit"][1]))
    F = [x for x in solid.fete(c["forma"]) if x]
    ok("  normalele sunt cele ale corpului", all(any(n @ m > 1 - 1e-9 and abs((q - p) @ n) < 1e-6 for p, m in F) for q, n in f.values()))
    n = {t: sum(x["tip"] == t for x in d.elemente(c)) for t in ("cerc", "muchie", "punct")}
    ok("  muchiile si varfurile capetelor", n == {"cerc": 4, "muchie": 8, "punct": 8}, str(n))
    ok("  punctele se regasesc", all(np.allclose(d.punct(x["ref"], c["st"]).p, x["p"], atol=1e-9) for x in d.puncte_corp(c)))
    pl = d.fa_plan(fel="suprafata", baza={"tip": "fata", "op": o["id"], "fata": "sfarsit"}, cota=0.0)
    P = d.plan_ref(pl["id"])
    ok("  plan pe capatul inclinat", np.allclose(P.n, f["sfarsit"][1]) and np.allclose(P.o, 0))
    d.modifica(o["id"], unghi=360.0)
    ok("  rotire completa: planul ramane si se anunta", "nu mai exista" in d.stare()["rele"].get(pl["id"], ""))
    # ---- copii, montaj, fisier
    d, s = _doc(arbore_trepte())
    o = _rev(d, s, ax={"tip": "linie", "op": s["id"], "el": 0})
    a = d.axe({"op": s["id"], "el": 0, "la": "", "pct": "mijloc"})
    m = {"op": a["id"], "pct": "axe"}
    ok("oglinda fata de axa proprie: peste original", "peste original" in _rau(
        lambda: d.copiaza_corp(o["id"], 1, mod="oglinda", pct=m, pe="x")))
    d.copiaza_corp(o["id"], 1, mod="oglinda", pct=m, pe="y")
    aprox("oglinda fata de mijloc", solid.volum(_corp(d, 1)["forma"]), d.volum(o), 1e-7)
    r = sorted(round(float(x["p"][0]), 3) for x in d.elemente(_corp(d, 1)) if x["tip"] == "cerc")
    ok("  cercurile copiei", r == [0, 50, 70, 70, 100], str(r))
    d.anuleaza()
    q = d.adauga_figura(_drept(200, 0, 300, 100) + [{"t": "C", "c": [250.0, 50.0], "r": 15.0}])
    x = d.extrude(q["id"], (0, 1, 2, 3), 20, "+")
    f1 = next(e for e in d.elemente(_corp(d)) if e["tip"] == "cerc" and abs(e["p"][0] - 100) < 1e-6)
    f2 = next(e for e in d.elemente_schita(q["id"], d.stare()["st"]) if e["tip"] == "cerc")
    rg, bun = d.regula(dict(id=-1, tip="montaj", corp=o["id"], reguli=[]), f1["ref"], f2["ref"], None, "centre")
    d.monteaza(o["id"], [rg])
    p = next(e for e in d.elemente(_corp(d)) if e["ref"] == f1["ref"])
    ok("montat cu centrul cercului peste alt cerc", bun and np.allclose(p["p"], f2["p"], atol=1e-6) and abs(abs(p["d"][2]) - 1) < 1e-9)
    ok("  planul lui de lucru", d.punct({"op": o["id"], "el": f1["ref"]["el"], "la": "rot", "pct": "centru"}, d.stare()["st"]).plan == "XY")
    f = os.path.join(dt, "rev.m3d")
    d.salveaza(f)
    e = Document.deschide(f)
    ok("salvat si redeschis", [round(solid.volum(c["forma"]), 6) for c in e.evalueaza()[0]] ==
       [round(solid.volum(c["forma"]), 6) for c in d.evalueaza()[0]] and not e.stare()["rele"])
    # ---- forme intamplatoare: Pappus fata de OpenCASCADE, si legatura punct - suprafata
    rng, rau = np.random.default_rng(5), []
    for i in range(30):
        n = int(rng.integers(3, 9))
        u = (np.arange(n) + rng.uniform(0, 0.7, n)) * 2 * PI / n
        P = np.column_stack([np.cos(u), np.sin(u)]) * rng.uniform(4, 12, (n, 1)) + (0, 13)
        els = [{"t": "L", "a": p.tolist(), "b": q.tolist()} for p, q in zip(P, np.roll(P, -1, axis=0))]
        d, s = _doc(els)
        if not d.schita(s).profile:
            continue
        o = _rev(d, s, unghi=float(rng.choice([360, 360, 75, 200])), sens=str(rng.choice(["+", "-", "="])))
        c = _corp(d)
        V, _T, _m, _f = solid.plasa(c["forma"], 0, 0.002, 0.05)
        if abs(solid.volum(c["forma"]) / d.volum(o) - 1) > 1e-6 or max(
                d._departare(o["id"], q, c["st"]) for q in V[:: max(len(V) // 40, 1)]) > 1e-6:
            rau.append(i)
    ok("30 de forme intamplatoare", not rau, str(rau))


def fereastra(dt, cap):
    from PySide6 import QtCore
    from PySide6.QtTest import QTest
    Qt = QtCore.Qt
    r = Robot(dt, cap)
    w, clic, misca, pixel, poza = r.w, r.clic, r.misca, r.pixel, r.poza
    try:
        ok("Revolve: butonul exista si asteapta un desen", w.a_rev.text() == "Revolve" and not w.a_rev.isEnabled())
        s = w.doc.adauga_figura(arbore_trepte() + [{"t": "L", "a": [-20.0, -30.0], "b": [120.0, -30.0], "aux": True}])
        w.reface_tot()
        w.v.priveste("sus")
        QTest.qWait(30)
        clic((40, 10, 0))
        ok("profilul ales", len(w.alese) == 1)
        w.a_rev.trigger()
        QTest.qWait(30)
        p = w.p_rev
        ok("Revolve cere axa", w.cmd["tip"] == "revolve" and w.cmd["pas"] == "axa" and w.panou.currentWidget() is p and
           not p.b_ok.isEnabled() and "Alegeti axa" in p.mesaj.text(), p.mesaj.text())
        w.v.priveste("izo")
        misca(pixel((70, 0, 0)))
        ok("linia de sub cursor se evidentiaza", (w.v._cheie_sub or ("",))[0] == "linii", str(w.v._cheie_sub))
        clic((70, 0, 0))
        ok("axa aleasa cu clic pe latura profilului", w.cmd["ax"] == {"tip": "linie", "op": s["id"], "el": 0} and
           p.b_ok.isEnabled() and len(w.v._prev) == 2, str(w.cmd["ax"]))
        ok("la 360 de grade directia nu se intreaba", p.sens.isHidden() and not p.unghi.isHidden() and p.dist.isHidden())
        poza("60_revolve")
        clic((60, -30, 0))
        ok("alta axa: linia ajutatoare", w.cmd["ax"]["el"] == 9 and p.b_ok.isEnabled())
        poza("61_revolve_alta_axa")
        p.ax.setCurrentIndex(p.ax.findData("plan1"))
        p.ax.activated.emit(p.ax.currentIndex())
        ok("axa Y, din lista", w.cmd["ax"] == {"tip": "plan", "dir": 1} and p.b_ok.isEnabled(), p.mesaj.text())
        p.ax.setCurrentIndex(p.ax.findData("puncte"))
        p.ax.activated.emit(p.ax.currentIndex())
        clic((0, 0, 0))
        ok("prin doua puncte: primul", w.cmd["p1"] is not None and "al doilea" in p.mesaj.text(), p.mesaj.text())
        clic((100, 0, 0))
        ok("  al doilea", w.cmd["ax"] and w.cmd["ax"]["tip"] == "puncte" and p.b_ok.isEnabled(), str(w.cmd["ax"]))
        p.unghi.selectAll()
        QTest.keyClicks(p.unghi, "270")
        QTest.qWait(200)
        ok("270 de grade: apare directia", not p.sens.isHidden())
        QTest.keyClick(p.unghi, Qt.Key_Return)
        QTest.qWait(60)
        o = w.doc.ops[-1]
        ok("Enter face corpul", not w.cmd and o["tip"] == "revolve" and o["unghi"] == 270 and len(w.v.corpuri) == 1)
        ok("  in arbore", "Revolve 1   270°" in w.arbore.topLevelItem(0).child(1).text(0), w.arbore.topLevelItem(0).child(1).text(0))
        poza("62_revolve_gata")
        w.modifica(o["id"])
        QTest.qWait(30)
        ok("dublu-clic il redeschide", w.cmd and p.unghi.valoare() == 270 and p.fel_ax() == "puncte" and p.b_ok.isEnabled())
        p.unghi.pune(500)
        w._rev_arata()
        ok("unghi gresit: OK oprit", not p.b_ok.isEnabled() and "360" in p.mesaj.text())
        p.unghi.pune(360)
        w._rev_gata()
        ok("modificat", w.doc.op(o["id"])["unghi"] == 360 and not w.cmd)
        # ---- a doua forma, in jurul unei muchii; contact; mai multe forme
        q = w.doc.adauga_figura(_drept(100, 0, 130, 25) + _drept(150, 0, 170, 25))
        w.reface_tot()
        w.v.priveste("sus")
        clic((110, 20, 0))
        QTest.keyClick(w, Qt.Key_R)
        QTest.qWait(30)
        ok("tasta R", w.cmd and w.cmd["tip"] == "revolve")
        w.p_rev.multe.click()
        w.v.priveste("sus")
        clic((160, 20, 0))
        ok("inca o forma", len(w.alese) == 2, str(len(w.alese)))
        p.ax.setCurrentIndex(p.ax.findData("plan0"))
        p.ax.activated.emit(p.ax.currentIndex())
        ok("atinge arborele: intreaba daca se uneste", len(w.cmd["atinse"]) == 1 and not p.unit.isHidden() and p.b_ok.isEnabled(),
           p.mesaj.text())
        poza("63_revolve_doua_forme")
        w._rev_gata()
        QTest.qWait(30)
        ok("doua corpuri: unul unit cu arborele", len(w.doc.evalueaza()[0]) == 2 and len(w.doc.grup(w.doc.ops[-1]["id"])) == 2)
        k = w.doc.ops[-2]["id"]
        w._pune_ales(k)
        ok("in bara de jos", "Revolve" in w.st_text.text() and "axa X" in w.st_text.text(), w.st_text.text())
        w.modifica(k)
        p.unghi.pune(180)
        w._rev_gata()
        ok("modificate amandoua", [o["unghi"] for o in w.doc.ops[-2:]] == [180, 180])
        # ---- meniul Gauri pe capatul unui corp de rotatie si vederea lui
        f = next(f for f in w.v.corpuri.values())["corp"]
        ok("se poate gauri pe capat", any(abs(n[0]) > 0.99 for _i, _q, n in w.doc.fete_op(o["id"], f["st"])))
        w.a_undo.trigger()
        ok("anuleaza", [o["unghi"] for o in w.doc.ops[-2:]] == [360, 360])
        w.revolve()
        QTest.keyClick(w, Qt.Key_Escape)
        ok("Esc renunta", not w.cmd)
    finally:
        w.doc.modificat = False
        w.close()
