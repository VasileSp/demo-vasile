"""Verificarea punctelor importante, a axelor si a copiilor in oglinda, simetrice si circulare (vezi autotest.py)."""
import math
import os

import numpy as np
import shapely
from shapely import affinity

from . import solid
from .autotest import Robot, _dxf, _prof, aprox, ok
from .autotest_goluri import _eroare
from .document import Document


def _la(p, *q):
    return bool(np.allclose(p, [*q, 0.0][:3] if len(q) < 3 else q, atol=1e-6))


def _pct(puncte, *q):
    """Referinta punctului aflat in q."""
    return next((p["ref"] for p in puncte if _la(p["p"], *q)), None)


def _la_fel(a, b):
    return a.symmetric_difference(b).area < 1e-6 * a.area


def calcul(dt):
    d, s, P = _prof(os.path.join(dt, "placa.dxf"))
    d.importa([os.path.join(dt, "capac.dxf")])
    s2 = d.ops[1]
    pr = {p.descriere(): p for p in P}
    placa, c20, dr, f3 = pr["Contur 120 x 80"], pr["Cerc Ø20"], pr["Contur 50 x 30"], pr["Contur 30 x 45"]
    c9 = next(p for p in P if p.descriere() == "Cerc Ø9" and np.allclose(p.lant[0]["c"], (12, 12)))
    st = lambda: d.stare()["st"]
    corpuri = lambda: d.evalueaza()[0]
    pct = d.puncte_desen(s["id"])
    ok("centrul cercului", any(p["fel"] == "centru" and _la(p["p"], 92, 40) and p["text"] == "centru Ø20" for p in pct))
    ok("mijlocul liniei si al arcului", any(p["fel"] == "mijloc" and _la(p["p"], 60, 0) for p in pct) and
       any(p["fel"] == "mijloc" and _la(p["p"], 155, 65) for p in pct))
    ok("capetele", any(p["fel"] == "capat" and _la(p["p"], 170, 20) for p in pct))
    ok("axele desenului nu dau puncte", not any(_la(p["p"], -6, 40) or _la(p["p"], 60, 86) for p in pct))
    ok("punctele se regasesc dupa referinta", all(np.allclose(d.punct(p["ref"], st()).p, p["p"]) for p in pct))

    # axele
    a = d.axe(_pct(pct, 92, 40))
    ok("axe prin centrul cercului", a["plan"] == "XY" and a["nume"] == "Axe 1" and _la(st()[a["id"]]["p0"], 92, 40))
    ok("acelasi punct: aceleasi axe", d.axe(_pct(pct, 92, 40)) is a and len(d.ops) == 3)
    d.modifica(s["id"], dx=5.0)
    ok("axele se muta cu desenul", _la(st()[a["id"]]["p0"], 97, 40))
    d.anuleaza()
    m = d.axe(_pct(pct, 60, 0))
    d.modifica(m["id"], punct=_pct(d.puncte_desen(s2["id"]), 60, 130))
    ok("axele pe alt punct", _la(st()[m["id"]]["p0"], 60, 130))
    ax = {"op": m["id"], "pct": "axe"}
    ok("desenul folosit de axe: se sterg impreuna", d.dependente(s2["id"]) == [m])

    # copii 2D
    k = d.copiaza_2d(din=s["id"], elemente_sursa=list(f3.cheie), mod="oglinda", n=1, pct=ax, pe="y")
    og = lambda p, x: affinity.affine_transform(p, [-1, 0, 0, 1, 2 * x, 0])
    q = k["schita"].profile
    ok("2D in oglinda: forma intoarsa", len(q) == 1 and _la_fel(q[0].poligon, og(f3.poligon, 60)) and
       abs(q[0].arie - f3.arie) < 1e-9 * f3.arie, str(k["c"]))
    d.modifica(s2["id"], dx=5.0)
    ok("copia 2D urmeaza axele", _la_fel(d.op(k["id"])["schita"].profile[0].poligon, og(f3.poligon, 65)))
    d.anuleaza()
    ok("Anuleaza le aduce inapoi", _la_fel(d.op(k["id"])["schita"].profile[0].poligon, og(f3.poligon, 60)))
    k2 = d.copiaza_2d(din=k["id"], elemente_sursa=list(q[0].cheie), mod="liniar", n=1, d=[0, 100])
    d.modifica(s2["id"], dx=5.0)
    ok("si copia copiei", _la_fel(d.op(k2["id"])["schita"].profile[0].poligon,
                                  affinity.translate(og(f3.poligon, 65), 0, 100)))
    for _ in range(3):
        d.anuleaza()

    def L(_d, m):                                # forma nesimetrica pe ambele directii
        m.add_lwpolyline([(10, 10), (40, 10), (40, 20), (20, 20), (20, 50), (10, 50)], close=True)
        m.add_circle((100, 70), 5)
        m.add_line((-20, 0), (-20, 30))
    d2, s3, P3 = _prof(_dxf(dt, "colt.dxf", L))
    lf = next(p for p in P3 if p.descriere().startswith("Contur"))
    p3 = d2.puncte_desen(s3["id"])
    c5 = _pct(p3, 100, 70)
    x = d2.copiaza_2d(din=s3["id"], elemente_sursa=list(lf.cheie), mod="simetric", n=1, pct=c5, pe="y")
    ok("2D simetric: in locul simetric, neintors", _la_fel(x["schita"].profile[0].poligon,
                                                         affinity.translate(lf.poligon, 150, 0)))
    x = d2.copiaza_2d(din=s3["id"], elemente_sursa=list(lf.cheie), mod="simetric", n=1, pct=c5, pe="xy")
    ok("simetric fata de amandoua: 3 copii", x["n"] == 3 and sorted(
        (round(p.xmin, 6), round(p.ymin, 6)) for p in x["schita"].profile) == [(10, 90), (160, 10), (160, 90)],
       str([(p.xmin, p.ymin) for p in x["schita"].profile]))
    x = d2.copiaza_2d(din=s3["id"], elemente_sursa=list(lf.cheie), mod="oglinda", n=1, pct=c5, pe="xy")
    tinta = [affinity.scale(lf.poligon, fx, fy, origin=(100, 70)) for fx, fy in ((-1, 1), (1, -1), (-1, -1))]
    ok("oglinda fata de amandoua", len(x["schita"].profile) == 3 and all(
        any(_la_fel(t, p.poligon) for p in x["schita"].profile) for t in tinta))
    x = d2.copiaza_2d(din=s3["id"], elemente_sursa=list(lf.cheie), mod="circular", n=3, unghi=90.0,
                      pct=_pct(p3, -20, 15), pe="y")
    ok("in cerc, in jurul mijlocului unei linii", all(any(_la_fel(affinity.rotate(lf.poligon, u, origin=(-20, 15)),
                                                                 p.poligon) for p in x["schita"].profile)
                                                    for u in (90, 180, 270)))
    ok("forma asezata pe axa: refuzata", "peste original" in _eroare(lambda: d2.copiaza_2d(
        din=s3["id"], elemente_sursa=[next(i for i, e in enumerate(s3["schita"].elemente) if e["t"] == "C")],
        mod="oglinda", n=1, pct=c5, pe="x")))
    ok("simetria cere axa", "Alegeti axele" in _eroare(lambda: d2.copiaza_2d(
        din=s3["id"], elemente_sursa=list(lf.cheie), mod="oglinda", n=1, pe="x")))

    # goluri si corpuri
    d, s, P = _prof(os.path.join(dt, "placa.dxf"))
    e = d.extrude(s["id"], placa.cheie, 20, "+")
    V0 = placa.arie * 20
    pct = d.puncte_desen(s["id"])
    a = d.axe(_pct(pct, 60, 0))
    b = d.puncte_corp(corpuri()[0])
    ok("punctele corpului: mijloc de muchie sus, muchie verticala, centru de racordare",
       all(_pct(b, *q) for q in ((60, 0, 20), (120, 40, 0), (10, 10, 20))) and
       all(np.allclose(d.punct(p["ref"], st()).p, p["p"]) for p in b), str(len(b)))
    loc = d.loc_gol({"schita_id": s["id"], "profil": list(c9.cheie)}, None, [e["id"]])
    g = d.gol(schita_id=s["id"], profil=list(c9.cheie), fel="surub", surub="lamaj", filet=8, gaura=9.0, lamaj=14.0,
              lamaj_h=8.6, **loc)
    mij = d.axe(_pct(d.puncte_corp(corpuri()[0]), 120, 40, 20))
    ok("axe prin mijlocul unei muchii de corp", _la(st()[mij["id"]]["p0"], 120, 40, 20))
    v1 = math.pi * (49 * 8.6 + 4.5 ** 2 * 11.4)
    c = d.copiaza_corp(g["id"], 1, mod="oglinda", pct={"op": a["id"], "pct": "axe"}, pe="y")
    aprox("golul in oglinda", V0 - solid.volum(corpuri()[0]["forma"]), 2 * v1)
    r = d.refera(corpuri()[0], np.array([108 + 6, 12, 11.4]), np.array([0.0, 0, 1]))
    ok("golul din oglinda da suprafete", r and r["fata"] == "mijloc" and str(r["op"]).startswith(f"{c[0]['id']}:"), str(r))
    d.anuleaza()
    ok("golul scos in afara corpului: refuzat", "nu intalneste" in _eroare(lambda: d.copiaza_corp(
        g["id"], 1, mod="oglinda", pct={"op": a["id"], "pct": "axe"}, pe="x")))
    # 4 gauri dintr-una: axe prin mijlocul placii, luate din mijlocul liniei de contur si din cel al laturii
    d.importa([_dxf(dt, "mij.dxf", lambda _d, m: m.add_circle((60, 40), 3))])
    cen = d.axe(_pct(d.puncte_desen(d.ops[-1]["id"]), 60, 40))
    c = d.copiaza_corp(g["id"], 3, mod="simetric", pct={"op": cen["id"], "pct": "axe"}, pe="xy")
    aprox("4 gauri dintr-una, fata de doua axe", V0 - solid.volum(corpuri()[0]["forma"]), 4 * v1)
    gr = sorted(tuple(np.round(q["p"][:2], 4).tolist()) for q in d.puncte_corp(corpuri()[0])
                if q["text"] == "centru Ø14" and abs(q["p"][2] - 20) < 1e-6)
    ok("in colturile placii", gr == [(12, 12), (12, 68), (108, 12), (108, 68)], str(gr))
    ok("la modificare numarul de copii ramane", "raman 3" in _eroare(lambda: d.modifica_copii(c[0]["id"], pe="y",
                                                                                            mod="oglinda")))
    d.modifica_copii(c[0]["id"], mod="oglinda")
    aprox("aceleasi 4 gauri, in oglinda", V0 - solid.volum(corpuri()[0]["forma"]), 4 * v1)

    # corp intreg, in oglinda fata de o latura a lui, unit cu originalul
    e3 = d.extrude(s["id"], f3.cheie, 12, "+", {"tip": "schita"})
    kc = lambda: next(c for c in corpuri() if e3["id"] in c["membri"])
    lat = _pct(d.puncte_corp(kc()), 170, 35, 12)
    c = d.copiaza_corp(e3["id"], 1, mod="oglinda", pct=lat, pe="y", uneste=True)
    aprox("jumatatea oglindita si unita", solid.volum(kc()["forma"]), 2 * f3.arie * 12)
    ok("un singur corp", c[0]["id"] in kc()["membri"])
    d.modifica_copii(c[0]["id"], uneste=False)
    x = next(q for q in corpuri() if q["id"] == c[0]["id"])
    lo, hi = solid.cutie_exacta(x["forma"])
    ok("corpul din oglinda", np.allclose(lo, (170, 20, 0), atol=1e-5) and np.allclose(hi, (200, 65, 12), atol=1e-5) and
       solid.BRepCheck_Analyzer(x["forma"]).IsValid(), f"{lo} {hi}")
    # normalele fetelor: spre exterior si la corpul oglindit
    bune = [d.refera(x, p, n) for p, n in (q for q in solid.fete(x["forma"]) if q)]
    ok("suprafetele corpului din oglinda se recunosc", all(bune) and len(bune) == 5, str(bune))
    n0 = {q[0]: q[2] for q in d.fete_op(f"{c[0]['id']}:{e3['id']}", x["st"])}
    ok("si privesc in afara", any(np.allclose(n, (1, 0, 0)) for n in n0.values()) and np.allclose(n0["sfarsit"], (0, 0, 1)))
    cale = os.path.join(dt, "oglinda.step")
    solid.scrie_step([x["forma"]], cale)
    aprox("STEP al corpului din oglinda", solid.citeste_step_volum(cale), f3.arie * 12)
    d.modifica(e3["id"], dist=30.0)
    ok("copia urmeaza originalul", abs(solid.cutie_exacta(next(q for q in corpuri() if q["id"] == c[0]["id"])["forma"])[1][2]
                                      - 30) < 1e-5 and not d.evalueaza()[1])
    y = d.copiaza_corp(e3["id"], 1, mod="circular", axa="Z", unghi=180.0, pct=lat)
    lo, hi = solid.cutie_exacta(next(q for q in corpuri() if q["id"] == y[0]["id"])["forma"])
    ok("corp rotit in jurul mijlocului unei muchii", np.allclose(lo, (170, 5, 0), atol=1e-5) and
       np.allclose(hi, (200, 50, 30), atol=1e-5), f"{lo} {hi}")
    z = d.copiaza_corp(e3["id"], 1, mod="simetric", pct=lat, pe="x")
    lo, hi = solid.cutie_exacta(next(q for q in corpuri() if q["id"] == z[0]["id"])["forma"])
    ok("corp simetric, neintors", np.allclose(lo, (140, 5, 0), atol=1e-5) and np.allclose(hi, (170, 50, 30), atol=1e-5),
       f"{lo} {hi}")
    # copia din oglinda se poate monta: elementele ei raman corecte
    cop = f"{c[0]['id']}:{e3['id']}"
    corp = next(q for q in corpuri() if q["id"] == c[0]["id"])
    el = [q for q in d.elemente(corp) if q["tip"] == "cerc" and q["ref"]["op"] == cop and q["ref"]["la"] == "start"]
    ok("cercul copiei pentru montaj", len(el) == 1 and _la(el[0]["p"], 185, 50, 0), str([q["p"] for q in el]))
    tinta = next(q for q in d.elemente_schita(s["id"], st()) if q["text"] == "cerc Ø20")
    rg, bun = d.regula({"id": -1, "tip": "montaj", "corp": cop, "reguli": []}, el[0]["ref"], tinta["ref"])
    mo = d.monteaza(cop, [rg])
    p = d.element(el[0]["ref"], st())["p"]
    ok("copia din oglinda montata", bun and not d.evalueaza()[1] and _la(p, 92, 40, 0), str(p))
    v = [solid.volum(q["forma"]) for q in corpuri()]
    f = os.path.join(dt, "oglinda.m3d")
    d.salveaza(f)
    d3 = Document.deschide(f)
    ok("salvat si deschis la fel", np.allclose(v, [solid.volum(q["forma"]) for q in d3.evalueaza()[0]]) and
       not d3.evalueaza()[1] and mo["id"] in {o["id"] for o in d3.ops})

    # alt plan
    d = Document()
    d.importa([os.path.join(dt, "placa.dxf")], "XZ")
    s = d.ops[0]
    e = d.extrude(s["id"], f3.cheie, 10, "+")
    a = d.axe(_pct(d.puncte_desen(s["id"]), 92, 0, 40))
    ok("in planul XZ axele sunt paralele cu X si Z", a["plan"] == "XZ")
    c = d.copiaza_corp(e["id"], 1, mod="oglinda", pct={"op": a["id"], "pct": "axe"}, pe="x")
    lo, hi = solid.cutie_exacta(d.evalueaza()[0][1]["forma"])
    ok("oglinda in XZ: se schimba Z", np.allclose(lo, (140, -10, 15), atol=1e-5) and np.allclose(hi, (170, 0, 60), atol=1e-5),
       f"{lo} {hi}")
    d.importa([os.path.join(dt, "capac.dxf")])
    ok("axe din alt plan la o forma 2D: refuzate", "planul XZ" in _eroare(lambda: d.copiaza_2d(
        din=d.ops[-1]["id"], elemente_sursa=[0], mod="oglinda", n=1, pct={"op": a["id"], "pct": "axe"}, pe="x")))


def fereastra(dt, cap=None):
    R = Robot(dt, cap)
    w, Qt, T = R.w, R.Qt, R.T
    v, c = w.v, w.p_cop
    corp = lambda: w.doc.evalueaza()[0][0]
    peste = lambda *q: (R.misca(R.pixel(q)), T.qWait(30))
    ales = lambda: v._cheie_p and v._tine_p[1]
    fel = lambda: sorted({p["fel"] for p in v._tine_p[0]})
    try:
        ok("Axe asteapta un desen", not w.a_axe.isEnabled())
        w.primeste([os.path.join(dt, "placa.dxf")])
        T.qWait(80)
        v.priveste("sus")
        peste(102, 40, 0)
        ok("cercul de sub cursor isi arata centrul", len(v._tine_p[0]) == 1 and fel() == ["centru"])
        peste(92.3, 40, 0)
        ok("aproape de centru: numele si coordonatele", ales() and ales()["text"] == "centru Ø20   X 92  Y 40",
           str(ales()))
        R.poza("30_centru")
        peste(47, 25, 0)
        ok("mijlocul liniei", ales() and ales()["fel"] == "mijloc" and fel() == ["capat", "mijloc"], str(ales()))
        R.clic((50, 25.0, 0))
        peste(200, 100, 0)
        ok("forma aleasa isi pastreaza punctele", len(v._tine_p[0]) == 12 and ales() is None, str(len(v._tine_p[0])))
        R.poza("31_puncte")
        T.keyClick(w, Qt.Key_Escape)
        ok("Esc le ascunde", not v._tine_p[0])

        # Axe
        R.but(w.a_axe)
        ok("Axe arata toate punctele", w.cmd["tip"] == "axe" and len(v._tine_p[0]) > 25 and
           w.panou.currentWidget() is w.p_axe)
        R.clic((102, 40, 0))
        ok("clic pe cerc: axe prin centrul lui", len(v.axe) == 1 and np.allclose(v.axe[2]["p"], (92, 40, 0)))
        R.clic((60, 0, 0))
        ok("clic pe mijlocul unei linii: inca doua", len(v.axe) == 2 and np.allclose(v.axe[3]["p"], (60, 0, 0)) and w.cmd)
        a, b = v.axe[2]["capete"]
        ok("axele trec de tot desenul", a[0][0] < 0 and a[1][0] > 170 and b[0][1] < 0 and b[1][1] > 80 and a[0][1] == 40)
        R.poza("32_axe")
        T.keyClick(w, Qt.Key_Return)
        T.qWait(40)
        ok("axele in arbore", w.cmd is None and "Axe 1   centru Ø20 (X 92  Y 40)" ==
           w.arbore.topLevelItem(0).child(1).text(0), w.arbore.topLevelItem(0).child(1).text(0))
        R.clic((92, 83, 0))
        ok("clic pe axa o alege", w._oid() == 2)
        T.keyClick(w, Qt.Key_Delete)
        T.qWait(40)
        ok("Del sterge axele", len(v.axe) == 1 and len(w.doc.ops) == 2)

        # copie 2D in oglinda: o singura pereche de axe se ia singura
        R.clic((140, 30, 0))
        w.a_c2.trigger()
        T.qWait(40)
        R.lista(c.mod, "oglinda")
        ok("axele se iau singure", c.pct == {"op": 3, "pct": "axe"} and c.b_ok.isEnabled() and c.pe.isVisible() and
           not c.n.isVisible() and not c.unghi.isVisible(), c.mesaj.text())
        q = R.pixel((-35, 40, 0))
        ok("copia din afara ecranului este adusa in vedere", 0 < q.x() < v.width() and 0 < q.y() < v.height(), str(q))
        R.poza("33_oglinda_2d")
        T.mouseClick(c.b_centru, Qt.LeftButton)
        T.qWait(40)
        R.clic((25, 0, 0))
        ok("clic pe axa paralela cu X", c.pe.currentData() == "x" and c.pct == {"op": 3, "pct": "axe"} and
           w.cmd["bun"]["pe"] == "x", str(w.cmd.get("bun")))
        R.lista(c.pe, "y")
        T.mouseClick(c.b_ok, Qt.LeftButton)
        T.qWait(80)
        k = w.doc.ops[-1]
        ok("copia in oglinda", k["tip"] == "copie2d" and abs(k["schita"].profile[0].xmin + 50) < 1e-9 and not w.cmd)
        ok("arborele spune cum", "in oglinda" in w.arbore.topLevelItem(0).child(2).toolTip(0),
           w.arbore.topLevelItem(0).child(2).toolTip(0))
        w.modifica(k["id"])
        T.qWait(40)
        ok("se redeschide", c.mod.currentData() == "oglinda" and c.pe.currentData() == "y" and c.b_ok.isEnabled())
        R.lista(c.mod, "simetric")
        T.mouseClick(c.b_ok, Qt.LeftButton)
        T.qWait(60)
        ok("trecuta pe simetric", w.doc.op(k["id"])["mod"] == "simetric" and
           abs(w.doc.op(k["id"])["schita"].profile[0].xmin + 50) < 1e-9)
        R.but(w.a_undo)
        R.but(w.a_undo)
        ok("Anuleaza", len(w.doc.ops) == 2)

        # corpul gaurit: gol in oglinda si copii in cerc
        R.clic((60, 0, 0))
        R.but(w.a_ext)
        R.scrie(w.p_ext.dist, "20")
        T.keyClick(w.p_ext.dist, Qt.Key_Return)
        T.qWait(60)
        v.priveste("sus")
        R.clic((12 + 4.5, 12, 0))
        R.but(w.a_gol)
        R.bifa(w.p_gol.fel["stift"])
        T.keyClick(w, Qt.Key_Return)
        T.qWait(80)
        V1 = solid.volum(corp()["forma"])
        g = w.doc.ops[-1]
        v.priveste("izo")
        T.keyClick(w, Qt.Key_Escape)
        peste(75, 0, 20)
        ok("muchia corpului isi arata punctele", any(np.allclose(p["p"], (60, 0, 20)) and p["fel"] == "mijloc"
                                                    for p in v._tine_p[0]), str([p["p"] for p in v._tine_p[0]]))
        peste(60, 0, 20)
        ok("mijlocul muchiei", ales() and ales()["fel"] == "mijloc" and "Z 20" in ales()["text"], str(ales()))
        R.poza("34_muchie")
        w._pune_ales(g["id"])
        w.a_c3.trigger()
        T.qWait(40)
        R.lista(c.mod, "oglinda")
        ok("golul in oglinda: previzualizare", len(v._prev) == 2 and c.b_ok.isEnabled(), c.mesaj.text())
        R.poza("35_oglinda_gol")
        T.keyClick(w, Qt.Key_Return)
        T.qWait(80)
        aprox("a doua gaura", V1 - solid.volum(corp()["forma"]), math.pi * 4.5 ** 2 * 20)

        w._pune_ales(4)
        w.a_c3.trigger()
        T.qWait(40)
        R.lista(c.mod, "circular")
        ok("copierea in cerc cere punctul", w.cmd["pas"] == "centru" and c.b_centru.isChecked() and
           len(v._tine_p[0]) > 25)
        R.clic((120, 40, 20))
        ok("mijlocul muchiei drepte este centrul", c.c[0].valoare() == 120 and c.c[1].valoare() == 40 and
           c.axa.currentText() == "Z" and w.cmd["pas"] == "gata", c.b_centru.text())
        R.scrie(c.unghi, "180")
        ok("corpul rotit se vede", c.b_ok.isEnabled() and len(v._prev) == 2, c.mesaj.text())
        R.poza("36_cerc_corp")
        T.mouseClick(c.b_ok, Qt.LeftButton)
        T.qWait(80)
        lo, hi = solid.cutie_exacta(w.doc.evalueaza()[0][1]["forma"])
        ok("copia in jurul mijlocului muchiei", np.allclose(lo, (120, 0, 0), atol=1e-4) and
           np.allclose(hi, (240, 80, 20), atol=1e-4), f"{lo} {hi}")
        w.modifica(w.doc.ops[-1]["id"])
        T.qWait(40)
        R.scrie(c.c[0], "130")
        ok("centrul scris de mana inlocuieste punctul", c.pct is None and "mana" in c.b_centru.text() and
           w.cmd["bun"] and w.cmd["bun"]["c"][0] == 130)
        T.keyClick(w, Qt.Key_Escape)
        T.qWait(40)
        ok("dupa Esc nu raman semne", not v._tine_p[0] and not v._ales_axa and not v._prev)
        w.modifica(3)
        T.qWait(40)
        v.priveste("sus")
        R.clic((102, 40, 0))
        ok("axele mutate pe alt punct", not w.cmd and w.doc.op(3)["punct"]["pct"] == "centru" and
           np.allclose(v.axe[3]["p"], (92, 40, 0)))
        ok("golul din oglinda se muta cu ele: acum cade langa placa si arborele spune asta",
           [("nu intalneste" in x) for x in w.doc.evalueaza()[1].values()] == [True], str(w.doc.evalueaza()[1]))
    finally:
        w.doc.modificat = False
        w.close()
