"""Verificarea planurilor, figurilor 2D, Trim, a masurilor si a legaturii cu DXF Manager (vezi autotest.py)."""
import math
import os

import ezdxf
import numpy as np

from . import desen_complex, schimb, solid
from .autotest import Robot, _dxf, _prof, aprox, ok
from .autotest_goluri import _eroare
from .autotest_puncte import _pct
from .document import Document

PI = math.pi


def L(a, b):
    return {"t": "L", "a": list(map(float, a)), "b": list(map(float, b))}


def C(c, r):
    return {"t": "C", "c": list(map(float, c)), "r": float(r)}


def drept(x0, y0, x1, y1):
    q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [L(q[k], q[(k + 1) % 4]) for k in range(4)]


def calcul(dt):
    # ---- plan pe suprafata
    d = Document()
    o = d.adauga_figura([dict(t="L", a=a, b=b) for a, b in (([0., 0.], [60., 0.]), ([60., 0.], [30., 40.]), ([30., 40.], [0., 0.]))])
    e = d.extrude(o["id"], d.schita(o).profile[0].cheie, 20, "+")
    pe = lambda fata, cota=0.0: d.fa_plan(fel="suprafata", baza={"tip": "fata", "op": e["id"], "fata": fata}, cota=cota)
    s, j, m, i = pe("sfarsit"), pe("start", 3.0), pe(0), pe(1)
    P = lambda x: d.plan_ref(x["id"])
    ok("plan pe fata de sus: coordonatele piesei", np.allclose(P(s).p3([(3, 4)])[0], (3, 4, 20)) and np.allclose(P(s).n, (0, 0, 1)))
    ok("departarea se masoara spre exterior", abs(P(j).o[2] + 3) < 1e-9)
    ok("plan pe fata din spate: XZ", P(m).axe == ("X", "Z") and abs(P(m).o[1]) < 1e-9)
    I = P(i)
    ok("plan pe perete inclinat: de la coltul de jos, normala in afara", np.allclose(I.o, (60, 0, 0)) and
       np.allclose(I.x, (-0.6, 0.8, 0)) and np.allclose(I.y, (0, 0, 1)) and np.allclose(I.n, (0.8, 0.6, 0)), str((I.o, I.x, I.n)))
    c = d.adauga_figura([dict(t="C", c=[25.0, 10.0], r=5.0)], i["id"])
    x = d.extrude(c["id"], d.schita(c).profile[0].cheie, 7, "+", uneste=True)
    aprox("extrudare perpendiculara pe perete", solid.volum(d.evalueaza()[0][0]["forma"]), 1200 * 20 + math.pi * 25 * 7, 1e-5)
    d.modifica(e["id"], dist=35.0)
    ok("planul urca odata cu fata", abs(P(s).o[2] - 35) < 1e-9 and not d.evalueaza()[1], str(d.evalueaza()[1]))
    d.anuleaza()
    ok("anuleaza duce si planul inapoi", abs(P(s).o[2] - 20) < 1e-9)
    f = os.path.join(dt, "pe.m3d")
    d.salveaza(f)
    ok("se pastreaza in fisier", np.allclose(Document.deschide(f).plan_ref(i["id"]).o, I.o))
    k = d.adauga_figura([dict(t="C", c=[25.0, 12.0], r=5.0)])
    pr = next(q for q in d.schita(k).profile if q.lant[0]["t"] == "C")
    lg = d.loc_gol({"schita_id": k["id"], "profil": list(pr.cheie)}, None, [e["id"]])
    h = d.gol(schita_id=k["id"], profil=list(pr.cheie), fel="simplu", unghi=0.0, drept=0.0, dist=8.0, **lg)
    fund = d.fa_plan(fel="suprafata", baza={"tip": "fata", "op": h["id"], "fata": "sfarsit"}, cota=0.0)
    ok("plan pe fundul unei gauri", abs(P(fund).o[2] - 12) < 1e-9)
    d.sterge(h["id"])
    ok("sters odata cu gaura", d.op(fund["id"]) is None)
    d.modifica(e["id"], profil=list(pr.cheie), schita_id=k["id"])
    r = d.evalueaza()[1]
    ok("suprafata disparuta: se spune, planul ramane unde era", "nu mai exista" in r.get(i["id"], "") and
       np.allclose(P(i).o, I.o) and s["id"] not in r, str(r))
    d.anuleaza()
    ok("planul tine de corpul lui", {q["id"] for q in d.dependente(e["id"])} == {q["id"] for q in (s, j, m, i, c, x)})

    # ---- planuri
    d = Document()
    p = d.fa_plan(fel="paralel", baza="XY", cota=25.0)
    q = d.fa_plan(fel="inclinat", baza="XY", cota=10.0, axa="x", unghi=30.0, loc=5.0)
    P, Q = d.plan_ref(p["id"]), d.plan_ref(q["id"])
    ok("plan paralel la Z 25", np.allclose(P.p3([(3, 4)])[0], (3, 4, 25)) and np.allclose(P.n, (0, 0, 1)))
    c30, s30 = math.cos(PI / 6), math.sin(PI / 6)
    ok("plan inclinat la 30 de grade in jurul axei X", np.allclose(Q.n, (0, -s30, c30)) and
       abs((np.array([99.0, 5, 10]) - Q.o) @ Q.n) < 1e-9, str((Q.n, Q.o)))
    for baza in solid.Plan.AXE:
        for axa in "xy":
            b = solid.Plan(baza)
            t = solid.Plan.facut(dict(id=0, nume="t", fel="inclinat", baza=baza, cota=3.0, axa=axa, unghi=40.0, loc=2.0))
            u = b.x if axa == "x" else b.y
            v = b.y if axa == "x" else b.x
            pct = b.axa[1] * 3 + v * 2
            sus = v * math.cos(math.radians(40)) + b.axa[1] * math.sin(math.radians(40))
            ok(f"inclinat fata de {baza}, axa {axa}: trece prin axa, urca spre +{b.axa[0]}", all(
                abs((x - t.o) @ t.n) < 1e-9 for x in (pct, pct + u * 50, pct + sus * 20)) and
               np.allclose(np.cross(t.x, t.y), t.n))
    o = d.adauga_figura(drept(0, 0, 40, 20), p["id"])
    e = d.extrude(o["id"], d.schita(o).profile[0].cheie, 10, "+")
    V = lambda k=0: solid.volum(d.evalueaza()[0][k]["forma"])
    aprox("extrudare din planul paralel", V(), 8000)
    lim = lambda: [solid.plasa(d.evalueaza()[0][0]["forma"], 100)[0][:, 2].__getattribute__(f)() for f in ("min", "max")]
    ok("  intre Z25 si Z35", np.allclose(lim(), (25, 35)))
    d.modifica(p["id"], cota=50.0)
    ok("planul mutat duce tot cu el", np.allclose(lim(), (50, 60)) and not d.evalueaza()[1])
    ok("dependentele planului", {x["id"] for x in d.dependente(p["id"])} == {o["id"], e["id"]})
    o2 = d.adauga_figura([C((0, 0), 5)], q["id"])
    d.extrude(o2["id"], d.schita(o2).profile[0].cheie, 8, "+", {"tip": "schita"})
    aprox("cilindru pe planul inclinat", V(1), PI * 25 * 8, 1e-5)
    f = os.path.join(dt, "plane.m3d")
    d.salveaza(f)
    ok("salvat si deschis", np.allclose([solid.volum(c["forma"]) for c in Document.deschide(f).evalueaza()[0]], [V(0), V(1)]))
    d.sterge(p["id"])
    ok("planul sters ia si desenul lui", len(d.ops) == 3)
    d.anuleaza()

    # ---- figuri si trim
    d = Document()
    o = d.adauga_figura(drept(0, 0, 60, 40))
    ok("desenul nou este in XY", o["tip"] == "desen" and o["plan"] == "XY" and o["nume"] == "Desen 1", o["nume"])
    d.adauga_figura([C((30, 20), 8)], "XY", o["id"])
    o = d.op(o["id"])
    ok("a doua figura intra in acelasi desen", len(d.ops) == 1 and sorted(round(p.arie, 3) for p in d.schita(o).profile) == [
        round(PI * 64, 3), 2400])
    e = d.extrude(o["id"], next(p for p in d.schita(o).profile if p.arie > 2000).cheie, 10, "+")
    d.adauga_figura([L((-10, 30), (70, 30))], "XY", o["id"])
    aprox("extrudarea nu se schimba cand se mai deseneaza", solid.volum(d.evalueaza()[0][0]["forma"]), 24000)
    d.trim(o["id"], 5, (-5, 30))
    d.trim(o["id"], len(d.schita(o["id"] and d.op(o["id"])).elemente) - 1, (65, 30))
    sc = d.schita(d.op(o["id"]))
    r = [x for i, x in enumerate(sc.elemente) if i not in sc.sterse and x["t"] == "L" and x["a"][1] == x["b"][1] == 30]
    ok("trim: linia ramane numai in dreptunghi", len(r) == 1 and sorted((r[0]["a"][0], r[0]["b"][0])) == [0, 60], str(r))
    aprox("  corpul ramane", solid.volum(d.evalueaza()[0][0]["forma"]), 24000)
    d = Document()
    o = d.adauga_figura([C((0, 0), 10), L((-20, 0), (20, 0))])
    d.trim(o["id"], 0, (0, -10))
    for x in (-15, 15):
        sc = d.schita(d.op(o["id"]))
        k = next(i for i, el in enumerate(sc.elemente) if i not in sc.sterse and el["t"] == "L" and
                 min(el["a"][0], el["b"][0]) - 1e-9 <= x <= max(el["a"][0], el["b"][0]) + 1e-9)
        d.trim(o["id"], k, (x, 0))
    P = d.schita(d.op(o["id"])).profile
    ok("cerc taiat de o linie: jumatate de disc", len(P) == 1 and abs(P[0].arie - 50 * PI) < 1e-6, str([p.arie for p in P]))
    d.trim(o["id"], 1, (0, 0)) if 1 not in d.schita(d.op(o["id"])).sterse else None
    for _ in range(9):
        d.anuleaza()
    ok("anuleaza pana la inceput", not d.ops)

    # ---- masuri
    d, s, P = _prof(os.path.join(dt, "placa.dxf"))
    pc = d.puncte_desen(s["id"])
    a, b = _pct(pc, 12, 12), _pct(pc, 108, 68)
    st = lambda: d.stare()["st"]
    m = {f: d.cota(fel=f, a=a, b=b, plan="XY", h=15.0) for f in ("oriz", "vert", "alin")}
    v = lambda k: st()[m[k]["id"]]["cota"]["val"]
    aprox("masura orizontala", v("oriz"), 96)
    aprox("masura verticala", v("vert"), 56)
    aprox("masura aliniata", v("alin"), math.hypot(96, 56))
    l1, l2 = d.adauga_figura([L((0, 0), (50, 0)), L((0, 0), (30, 30))]), None
    ref = lambda i: {"op": l1["id"], "tip": "muchie", "el": i, "la": "start"}
    u = d.cota(fel="unghi", a=ref(0), b=ref(1), s=[1, 1], r=20.0)
    aprox("masura unghiulara", st()[u["id"]]["cota"]["val"], 45)
    d.modifica(u["id"], s=[-1, 1])
    aprox("  celalalt unghi", st()[u["id"]]["cota"]["val"], 135)
    pe = d.cota(fel="alin", a=_pct(pc, 12, 12), b={"pe": ref(0)}, plan="XY", h=0.0)
    aprox("distanta de la un centru la o linie", st()[pe["id"]]["cota"]["val"], 12)
    d.modifica(s["id"], dx=-4.0, dy=3.0)
    aprox("cota urmeaza desenul", st()[pe["id"]]["cota"]["val"], 15)
    ok("orizontala intre puncte pe verticala: explica", "0" in _eroare(lambda: d.masura(
        dict(fel="oriz", a=_pct(pc, 12, 12), b=_pct(pc, 12, 68), plan="XY", h=0.0), st())))
    ok("fara unghi intre paralele", "paralele" in _eroare(lambda: d.masura(
        dict(fel="unghi", a=ref(0), b=ref(0), s=[1, 1], r=1.0), st())))
    d.sterge(l1["id"])
    ok("cotele se sterg cu ce masoara", not [o for o in d.ops if o["id"] in (u["id"], pe["id"])] and m["oriz"]["id"] in [
        o["id"] for o in d.ops])

    # ---- proiectia corpurilor
    d = Document()
    o = d.adauga_figura(drept(0, 0, 60, 40) + [C((30, 20), 8)])
    p = {round(x.arie): x for x in d.schita(o).profile}
    d.extrude(o["id"], p[2400].cheie, 10, "+")
    d.extrude(o["id"], p[round(64 * PI)].cheie, 25, "+", {"tip": "plan", "cota": 10.0})
    pr = lambda pl: [x for _k, f in d.corpuri() for x in solid.proiectie(f, solid.Plan(pl))]
    xy, xz = pr("XY"), pr("XZ")
    ok("proiectia pe XY: laturi si cerc adevarat", any(x["t"] == "C" and abs(x["r"] - 8) < 1e-9 and np.allclose(
        x["c"], (30, 20)) for x in xy) and sum(x["t"] == "L" for x in xy) >= 4, str(xy))
    cap = lambda x: sorted((tuple(np.round(x["a"], 3) + 0.0), tuple(np.round(x["b"], 3) + 0.0)))
    ok("proiectia pe XZ: conturul cilindrului", {tuple(cap(x)) for x in xz if x["t"] == "L"} >= {
        ((22.0, 10.0), (22.0, 35.0)), ((38.0, 10.0), (38.0, 35.0)), ((22.0, 35.0), (38.0, 35.0)), ((0.0, 0.0), (60.0, 0.0))},
        str({tuple(cap(x)) for x in xz if x["t"] == "L"}))
    f = os.path.join(dt, "schimb.dxf")
    schimb.scrie(d, f, "XY")
    k = ezdxf.readfile(f)
    ok("fisierul pentru DXF Manager: numai repere", {e.dxf.layer for e in k.modelspace()} == {"PROIECTIE_3D", "DESEN_3D"} and
       k.units == 4)
    ok("nimic desenat: explica", "nu s-a desenat" in _eroare(lambda: schimb.citeste(d, f, "XY")))
    k.modelspace().add_lwpolyline([(5, 5), (20, 5), (20, 15), (5, 15)], close=True)
    k.modelspace().add_circle((50, 20), 4)
    k.modelspace().add_linear_dim((5, 0), (5, 5), (20, 5)).render()
    k.saveas(f)
    n = len(d.ops)
    o = schimb.citeste(d, f, "XY")
    ok("desenul intors, fara repere", len(d.ops) == n + 1 and sorted(round(x.arie) for x in d.schita(o).profile) == [
        50, 150], str([x.arie for x in d.schita(o).profile]))
    c8 = next(x for x in d.schita(o).profile if round(x.arie) == 50)
    x = d.extrude(o["id"], c8.cheie, 30, "+", {"tip": "schita"})
    schimb.scrie(d, f, "XY", d.op(o["id"]))
    k = ezdxf.readfile(f)
    ok("se redeschide exact, cu cotele lui", len(k.modelspace().query("DIMENSION")) == 1 and
       len(k.modelspace().query("LWPOLYLINE")) == 1)
    k.modelspace().delete_entity(k.modelspace().query("LWPOLYLINE")[0])
    k.modelspace().add_circle((10, 30), 6)
    k.saveas(f)
    o3 = schimb.citeste(d, f, "XY", o["id"])
    ok("modificat: acelasi desen, extrudarea din el ramane", o3["id"] == o["id"] and sorted(
        round(q.arie) for q in d.schita(o3).profile) == [50, 113] and x["id"] in d.stare()["st"] and not d.evalueaza()[1])
    g = os.path.join(dt, "complex.m3d")
    d.salveaza(g)
    ok("fisierul .m3d pastreaza desenul", Document.deschide(g).op(o["id"])["dxf"] == d.op(o["id"])["dxf"])
    pi = d.fa_plan(fel="inclinat", baza="XZ", cota=0.0, axa="y", unghi=25.0, loc=0.0)
    schimb.scrie(d, f, pi["id"])
    ok("proiectie si pe un plan inclinat", len(ezdxf.readfile(f).modelspace()) > 8)


def fereastra(dt, cap=None):
    R = Robot(dt, cap)
    w, v, T, Qt = R.w, R.w.v, R.T, R.Qt
    f, m, pp = w.p_fig, w.p_mas, w.p_plan

    def tab(k):
        w.taburi.setCurrentIndex(k)
        T.qWait(40)

    def but(a):
        T.mouseClick(w.taburi.currentWidget().widgetForAction(a), Qt.LeftButton)
        T.qWait(60)

    def tasta(c, k=Qt.Key_Return):
        R.app.setActiveWindow(w)
        c.setFocus()
        T.keyClick(c, k)
        T.qWait(60)

    def apasa(k):                                # scurtaturile merg numai in fereastra activa
        R.app.setActiveWindow(w)
        T.keyClick(w, k)
    arii = lambda o: sorted(round(p.arie, 3) for p in w.doc.schita(o).profile)
    try:
        ok("taburile", [w.taburi.tabText(k) for k in range(w.taburi.count())] == ["Piesa", "Planuri", "Figuri 2D", "Masura", "Deplasare"])
        ok("planul de lucru la inceput: XY", "XY" in w.st_plan.text())
        v.priveste("sus")
        tab(2)
        R.poza("50_tab_figuri")
        but(w.a_fig["dreptunghi"])
        ok("Dreptunghi: panoul", w.panou.currentWidget() is f and w.a_fig["dreptunghi"].isChecked())
        R.scrie(f.p[0], "0")
        R.scrie(f.p[1], "0")
        tasta(f.p[1])
        ok("dupa colt: marimile", w.cmd["p1"] is not None and f.m[0].isEnabled() and not f.p[0].isEnabled())
        R.scrie(f.m[0], "80")
        R.scrie(f.m[1], "50")
        R.poza("51_dreptunghi")
        tasta(f.m[1])
        o = w.doc.ops[-1]
        ok("dreptunghi 80 x 50 din tastatura", arii(o) == [4000] and o["tip"] == "desen", str(arii(o)))
        ok("comanda ramane pentru urmatorul", w.cmd and w.cmd["p1"] is None)
        v.priveste("sus")
        apasa(Qt.Key_Escape)
        apasa(Qt.Key_C)
        T.qWait(60)
        ok("tasta C: cerc", w.cmd and w.cmd["fel"] == "cerc")
        R.clic((40, 25, 0))
        ok("centrul rotunjit la grila", w.cmd["p1"] is not None and np.allclose(w.cmd["p1"], (40, 25)), str(w.cmd["p1"]))
        R.scrie(f.m[0], "20")
        tasta(f.m[0])
        ok("cerc Ø20 in acelasi desen", len(w.doc.ops) == 1 and arii(w.doc.ops[0]) == [round(100 * PI, 3), 4000])
        R.clic((80, 25, 0))
        ok("centrul agatat de mijlocul laturii", np.allclose(w.cmd["p1"], (80, 25)))
        R.clic((80, 10, 0))
        ok("raza din clic", any(e["t"] == "C" and abs(e["r"] - 15) < 0.6 for e in w.doc.schita(w.doc.ops[0]).elemente),
           str([e.get("r") for e in w.doc.schita(w.doc.ops[0]).elemente]))
        w.a_undo.trigger()
        T.qWait(60)
        ok("Anuleaza in timpul comenzii", arii(w.doc.ops[0]) == [round(100 * PI, 3), 4000] and w.cmd["fel"] == "cerc")
        apasa(Qt.Key_Escape)
        apasa(Qt.Key_L)
        T.qWait(60)
        R.clic((-20, 25, 0))
        R.clic((100, 25, 0))
        ok("linia continua din capat", w.cmd["fel"] == "linie" and w.cmd["p1"] is not None and np.allclose(
            w.cmd["p1"], (100, 25)), str(w.cmd["p1"]))
        R.scrie(f.m[0], "30")
        R.scrie(f.m[1], "90")
        tasta(f.m[1])
        e = w.doc.schita(w.doc.ops[0]).elemente[-1]
        ok("linie cu lungime si unghi", np.allclose(e["b"], (100, 55)), str(e))
        apasa(Qt.Key_Escape)
        ok("Esc: intai se termina lantul", w.cmd is not None and w.cmd["p1"] is None)
        apasa(Qt.Key_Escape)
        ok("  apoi comanda", w.cmd is None)

        # Trim
        v.priveste("sus")
        but(w.a_trim)
        R.misca(R.pixel((-10, 25, 0)))
        ok("trim: bucata se vede inainte", len(v._sub) == 1)
        R.poza("52_trim")
        for x in (-10, 90, 60, 10):
            R.clic((x, 25, 0))
        R.clic((100, 40, 0))
        sc = w.doc.schita(w.doc.ops[0])
        r = [e for i, e in enumerate(sc.elemente) if i not in sc.sterse and i > 3 and e["t"] == "L"]
        ok("trim: ramane numai linia din cerc", len(r) == 1 and sorted((r[0]["a"][0], r[0]["b"][0])) == [30, 50], str(r))
        ok("linia netaiata: stearsa intreaga, spus", "ntreaga" in w.p_trim.mesaj.text(), w.p_trim.mesaj.text())
        R.clic((40, 15, 0))
        ok("cercul taiat de linie: jumatate de disc", arii(w.doc.ops[0]) == [round(50 * PI, 3), 4000], str(arii(w.doc.ops[0])))
        w.a_undo.trigger()
        T.qWait(60)
        apasa(Qt.Key_Escape)
        ok("dupa comanda nu raman coordonate scrise jos", not w.st_coord.text())

        # planuri
        tab(1)
        but(w.a_ppar)
        ok("Plan paralel: panoul", w.panou.currentWidget() is pp and pp.fel == "paralel")
        R.scrie(pp.cota, "30")
        R.poza("53_plan_paralel")
        tasta(pp.cota)
        p1 = w.doc.ops[-1]
        ok("planul nou devine cel de lucru", w.plan_lucru == p1["id"] and p1["cota"] == 30 and p1["nume"] in w.st_plan.text(),
           w.st_plan.text())
        tab(2)
        but(w.a_fig["cerc"])
        ok("se deseneaza privit drept", v.drept_pe(solid.Plan("XY")) or abs(v.renderer.GetActiveCamera(
            ).GetDirectionOfProjection()[2]) > 0.5)
        v.priveste("sus")
        for k, t in enumerate(("40", "25")):
            R.scrie(f.p[k], t)
        tasta(f.p[1])
        R.scrie(f.m[0], "30")
        tasta(f.m[0])
        o = w.doc.ops[-1]
        ok("cercul este in planul ales", o["plan"] == p1["id"] and abs(w.doc.plan(o).o[2] - 30) < 1e-9)
        apasa(Qt.Key_Escape)
        w.doc.extrude(o["id"], w.doc.schita(o).profile[0].cheie, 10, "+")
        w.reface_tot()
        tab(1)
        but(w.a_pinc)
        R.lista(pp.axa, "y")
        R.scrie(pp.unghi, "35")
        v.priveste("izo")
        R.clic((40, 25, 40))
        ok("planul inclinat trece prin punctul ales", pp.cota.valoare() == 40 and pp.loc.valoare() == 40, pp.cota.text())
        R.poza("54_plan_inclinat")
        T.mouseClick(pp.b_ok, Qt.LeftButton)
        T.qWait(60)
        p2 = w.doc.ops[-1]
        ok("plan inclinat", p2["fel"] == "inclinat" and p2["unghi"] == 35 and w.plan_lucru == p2["id"])
        w.a_pdr.trigger()
        ok("Vedere pe plan", v.drept_pe(w.doc.plan_ref(p2["id"])))
        w.modifica(p1["id"])
        R.scrie(pp.cota, "45")
        T.mouseClick(pp.b_ok, Qt.LeftButton)
        T.qWait(60)
        z = solid.plasa(w.doc.corpuri()[0][1], 100)[0][:, 2]
        ok("planul mutat la 45 duce corpul", np.allclose((z.min(), z.max()), (45, 55)), str((z.min(), z.max())))
        but(w.a_plan["XY"])
        ok("inapoi in XY", w.plan_lucru == "XY" and w.a_plan["XY"].isChecked() and "XY" in w.st_plan.text())

        # plan pe suprafata
        n0 = len(w.doc.ops)
        but(w.a_psup)
        ok("Plan pe suprafata asteapta clicul", pp.fel == "suprafata" and not pp.b_ok.isEnabled() and w.a_psup.isChecked())
        v.priveste("izo")
        R.clic((40, 25, 55))
        ok("planul sta pe fata aleasa", pp.b_ok.isEnabled() and "proba" in v.planuri and
           abs(v.planuri["proba"]["plan"].o[2] - 55) < 1e-9, pp.mesaj.text())
        R.poza("54a_plan_suprafata")
        tasta(pp.cota)
        p3 = w.doc.ops[-1]
        ok("plan pe suprafata: plan de lucru", len(w.doc.ops) == n0 + 1 and p3["fel"] == "suprafata" and
           w.plan_lucru == p3["id"] and "Z 55" in w._plan_text(p3), w._plan_text(p3))
        w.modifica(p3["id"])
        R.scrie(pp.cota, "5")
        tasta(pp.cota)
        ok("departarea de suprafata", abs(w.doc.plan_ref(p3["id"]).o[2] - 60) < 1e-9)
        w.a_undo.trigger()
        w.a_undo.trigger()
        ok("anulat, planul de lucru revine la XY", len(w.doc.ops) == n0 and w.plan_activ().ref == "XY")

        # masuri
        tab(3)
        v.priveste("sus")
        v.incadreaza()
        but(w.a_mas["oriz"])
        R.clic((0, 0, 0))
        R.clic((80, 50, 0))
        ok("orizontala: rezultatul in panou", "80 mm" in m.rez.text() and w.cmd["pas"] == "loc", m.rez.text())
        R.misca(R.pixel((40, -15, 0)))
        R.poza("55_masura")
        R.clic((40, -15, 0))
        c1 = w.doc.ops[-1]
        ok("cota ramane pe piesa", c1["tip"] == "cota" and abs(w.doc.stare()["st"][c1["id"]]["cota"]["val"] - 80) < 1e-9 and
           c1["id"] in v.cote and w.cmd["pas"] == "a", str(c1))
        but(w.a_mas["vert"])
        R.clic((80, 25, 0))
        ok("clic pe punctul de pe latura", w.cmd["a"] is not None)
        apasa(Qt.Key_Escape)
        but(w.a_mas["vert"])
        R.clic((80, 38, 0))
        ok("clic pe o linie: lungimea ei", w.cmd["pas"] == "loc" and "50 mm" in m.rez.text(), m.rez.text())
        R.clic((95, 25, 0))
        but(w.a_mas["alin"])
        R.clic((0, 0, 0))
        R.clic((80, 50, 0))
        ok("aliniata", "94,34 mm" in m.rez.text() or "94,3398" in m.rez.text(), m.rez.text())
        R.clic((30, 35, 0))
        but(w.a_mas["unghi"])
        R.clic((20, 0, 0))
        R.clic((0, 12, 0))
        R.misca(R.pixel((14, 14, 0)))
        ok("unghi intre doua laturi", "90°" in m.rez.text(), m.rez.text())
        R.clic((14, 14, 0))
        apasa(Qt.Key_Escape)
        ok("patru cote in arbore", sum(o["tip"] == "cota" for o in w.doc.ops) == 4 and w.cmd is None)
        R.poza("56_cote")
        w._pune_ales(c1["id"])
        w.modifica(c1["id"])
        R.clic((40, -25, 0))
        ok("cota mutata", abs(w.doc.op(c1["id"])["h"] + 25) < 1.0 and w.cmd is None, str(w.doc.op(c1["id"])["h"]))
        n = len(w.doc.ops)
        apasa(Qt.Key_Delete)
        T.qWait(60)
        ok("Del sterge cota aleasa", len(w.doc.ops) == n - 1 and c1["id"] not in v.cote)
        v.priveste("izo")
        T.qWait(60)
        R.poza("57_izo")
        g = os.path.join(dt, "figuri.m3d")
        w.doc.salveaza(g)
        w.primeste([g])
        T.qWait(80)
        ok("deschis la fel", len(v.cote) == 3 and w.plan_lucru == "XY" and len(w.doc.ops) == n - 1)
    finally:
        w.doc.modificat = False
        w.close()


def legatura(dt, cap=None):
    """Desenare complexa, cu DXF Manager adevarat (fereastra lui este transparenta in proba)."""
    R = Robot(dt, cap)
    w, T = R.w, R.T
    try:
        d = desen_complex.cauta(w.setari)
        if d is None:
            ok("DXF Manager nu este pe acest calculator: legatura nu se verifica", True)
            return
        w.PROBA = ("--proba",)
        o = w.doc.adauga_figura(drept(0, 0, 80, 60))
        w.doc.extrude(o["id"], w.doc.schita(o).profile[0].cheie, 15, "+")
        w.reface_tot()

        def astept():
            for _ in range(450):
                if w.dxfm is None:
                    return True
                T.qWait(100)
            return False
        w.taburi.setCurrentIndex(2)
        w.a_complex.trigger()
        ok("se porneste DXF Manager", w.dxfm is not None and not w.a_complex.isEnabled())
        dirt = w.dxfm["dirt"]
        ok("DXF Manager a desenat, a salvat si s-a inchis", astept())
        o = w.doc.ops[-1]
        ok("desenul a aparut in XY", o["tip"] == "desen" and o["plan"] == "XY" and sorted(
            round(p.arie, 2) for p in w.doc.schita(o).profile) == [78.54, 1500], str(o.get("tip")))
        ok("este ales in arbore, butonul este liber", w.a_complex.isEnabled() and o["id"] in w.v.schite and not os.path.exists(dirt))
        R.poza("58_desen_complex")
        p = next(p for p in w.doc.schita(o).profile if p.arie > 1000)
        k = w.doc.evalueaza()[0][0]
        w.doc.gol(schita_id=o["id"], profil=list(p.cheie), fel="simplu",
                  **w.doc.loc_gol({"schita_id": o["id"], "profil": list(p.cheie)}, None, [k["id"]]))
        aprox("bun pentru Gol", solid.volum(w.doc.evalueaza()[0][0]["forma"]), 15 * (4800 - 1500))
        n = len(w.doc.ops)
        w.deschide_dxfm(o["id"])
        ok("redeschis pentru modificare", astept() and len(w.doc.ops) == n and w.doc.ops[-2]["id"] == o["id"])
    finally:
        if w.dxfm:
            w.dxfm["proces"].kill()
            w.dxfm = None
        w.doc.modificat = False
        w.close()
