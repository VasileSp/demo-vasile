"""Verificarea golurilor, a stergerii 2D si a copiilor (vezi autotest.py)."""
import math
import os

import numpy as np

from . import gauri, profile, solid
from .autotest import Robot, _dxf, _prof, _vol, aprox, ok
from .document import Document


def _trunchi(r, R, h):
    return math.pi * h / 3 * (r * r + r * R + R * R)


def _forma_mare(p, k, h0, H, n=300):
    """Volumul unui gol cu portiune dreapta h0 si perete inclinat, din ariile sectiunilor (shapely)."""
    return sum(p.poligon.buffer(k * max((i + 0.5) * H / n - h0, 0), quad_segs=64, join_style="mitre").area
               for i in range(n)) * H / n


def _eroare(f):
    try:
        f()
    except solid.EroareSolid as e:
        return str(e)
    return ""


def calcul(dt):
    d, s, P = _prof(os.path.join(dt, "placa.dxf"))
    pr = {p.descriere(): p for p in P}
    placa, c20, c9, dr = pr["Contur 120 x 80"], pr["Cerc Ø20"], pr["Cerc Ø9"], pr["Contur 50 x 30"]
    e = d.extrude(s["id"], placa.cheie, 20, "+")
    V0 = placa.arie * 20
    cu = lambda: solid.volum(d.evalueaza()[0][0]["forma"])

    def gol(p, **k):
        loc = d.loc_gol({"schita_id": s["id"], "profil": list(p.cheie)}, None, [e["id"]])
        return d.gol(schita_id=s["id"], profil=list(p.cheie), **dict(loc, **k))

    loc = d.loc_gol({"schita_id": s["id"], "profil": list(c20.cheie)}, None, [e["id"]])
    ok("golul porneste de sus si coboara", loc == dict(corp=e["id"], sens="-", baza={"tip": "fata", "op": e["id"],
                                                                                  "fata": "sfarsit"}), str(loc))
    ok("forma de langa corp nu are loc", d.loc_gol({"schita_id": s["id"], "profil": list(pr["Contur 30 x 45"].cheie)},
                                                   None, [e["id"]]) is None)
    tg = math.tan
    g = math.radians
    for nume, p, k, scos in (
            ("strapuns drept", c20, dict(fel="simplu"), math.pi * 100 * 20),
            ("drept, adanc 7", c20, dict(fel="simplu", dist=7.0), math.pi * 100 * 7),
            ("conic care se largeste", c20, dict(fel="simplu", dist=8.0, unghi=5.0),
             _trunchi(10, 10 + 8 * tg(g(5)), 8)),
            ("conic care se ingusteaza", c20, dict(fel="simplu", dist=8.0, unghi=-45.0), _trunchi(10, 2, 8)),
            ("stanta din cerc", c20, dict(fel="stanta", drept=6.0, unghi=1.0),
             math.pi * 600 + _trunchi(10, 10 + 14 * tg(g(1)), 14)),
            ("stanta din dreptunghi", dr, dict(fel="stanta", drept=6.0, unghi=1.0), _forma_mare(dr, tg(g(1)), 6, 20)),
            ("stift", c9, dict(fel="stift"), math.pi * 4.5 ** 2 * 20),
            ("surub M8: burghiu 6,8", c9, dict(fel="surub", filet=8), math.pi * 3.4 ** 2 * 20),
            ("trecere M8", c9, dict(fel="surub", surub="trecere", filet=8, gaura=9.0), math.pi * 4.5 ** 2 * 20),
            ("trecere M8 cu lamaj", c9, dict(fel="surub", surub="lamaj", filet=8, gaura=9.0, lamaj=14.0, lamaj_h=8.6),
             math.pi * (49 * 8.6 + 4.5 ** 2 * 11.4)),
            ("lamaj infundat", c20, dict(fel="surub", surub="lamaj", filet=8, gaura=9.0, lamaj=14.0, lamaj_h=5.0,
                                         dist=12.0), math.pi * (49 * 5 + 4.5 ** 2 * 7)),
            ("surub M22 infundat", c20, dict(fel="surub", filet=22, dist=12.0), math.pi * 9.75 ** 2 * 12)):
        gol(p, **k)
        aprox("gol " + nume, V0 - cu(), scos, 1e-5 if p is dr else 1e-6)
        d.anuleaza()
    ok("Anuleaza scoate golul", abs(cu() - V0) < 1e-6 * V0)
    ok("stiftul numai din cerc", "cerc" in _eroare(lambda: gol(dr, fel="stift")))
    ok("portiunea dreapta mai mare decat grosimea", "grosimea" in _eroare(
        lambda: gol(c20, fel="stanta", drept=25.0, unghi=1.0)))
    ok("ingustare pana dispare: mesaj, nu eroare", "prea mari" in _eroare(lambda: gol(c20, fel="simplu", unghi=-40.0)))
    ok("golul care nu a mers nu ramane in arbore", len(d.ops) == 2)
    ok("filetele M3 - M22", list(gauri.FILETE) == [3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 22] and
       gauri.FILETE[10] == (1.5, 8.5) and all(abs(m - pas - b) < 0.11 for m, (pas, b) in gauri.FILETE.items()))
    ok("tabelele au toate suruburile", list(gauri.TRECERE) == list(gauri.LAMAJ) == list(gauri.FILETE) and all(
        gauri.FILETE[m][1] < m < gauri.TRECERE[m] < gauri.LAMAJ[m][0] and gauri.LAMAJ[m][1] > m for m in gauri.FILETE))
    ok("lamajul nu incape in grosime", "putin adanc" in _eroare(
        lambda: gol(c20, fel="surub", surub="lamaj", filet=20, gaura=22.0, lamaj=32.0, lamaj_h=21.5)))
    ok("lamaj mai mic decat gaura", "mai mare" in _eroare(
        lambda: gol(c20, fel="surub", surub="lamaj", filet=8, gaura=9.0, lamaj=8.0, lamaj_h=5.0)))
    x = gol(c9, fel="surub", surub="lamaj", filet=8, gaura=9.0, lamaj=14.0, lamaj_h=8.6)
    corp = d.evalueaza()[0][0]
    cx, cy = c9.lant[0]["c"]
    r = d.refera(corp, np.array([cx + 6, cy, 11.4]), np.array([0.0, 0, 1]))
    ok("fundul lamajului poate fi baza", r == {"tip": "fata", "op": x["id"], "fata": "mijloc"}, str(r))
    el = sorted((round(2 * float(np.linalg.norm(q["linie"][0] - q["p"])), 3), round(float(q["p"][2]), 3))
                for q in d.elemente(corp) if q["tip"] == "cerc" and q["ref"]["op"] == x["id"])
    ok("cercurile lamajului pentru montaj", el == [(9.0, 0.0), (9.0, 11.4), (14.0, 11.4), (14.0, 20.0)], str(el))
    ok("peretii apartin golului", d.op_la(corp, np.array([cx + 4.5, cy, 5.0])) == x["id"] ==
       d.op_la(corp, np.array([cx + 7, cy, 15.0])) and x["nume"] == "Lamaj 1")
    d.anuleaza()
    ok("surubul propus la trecere", gauri.filet_apropiat(9, "trecere") == 8 and gauri.filet_apropiat(14, "lamaj") == 8)
    ok("filetul propus dupa cerc", gauri.filet_apropiat(8.5) == 10 and gauri.filet_apropiat(12) == 12)

    # gaura de stanta facuta din doua goluri: dreptul, apoi conicul din muchia lui
    a = gol(dr, fel="simplu", dist=6.0)
    corp = d.evalueaza()[0][0]
    cont = d.contururi_gol(corp)
    ok("marginile golului se pot alege", sorted(x["ref"]["la"] for x in cont) == ["sfarsit", "start"])
    f = {"sursa": {"op": a["id"], "la": "sfarsit"}}
    loc = d.loc_gol(f, None, [e["id"]])
    ok("din fundul golului se merge mai departe", loc == dict(corp=a["id"], sens="-"), str(loc))
    b = d.gol(**f, **loc, fel="simplu", unghi=1.0)
    aprox("gol conic din muchia altui gol = gaura de stanta", V0 - cu(), _forma_mare(dr, tg(g(1)), 6, 20), 1e-5)
    d.modifica(a["id"], dist=10.0)
    aprox("golul din muchie urmeaza primul gol", V0 - cu(), _forma_mare(dr, tg(g(1)), 10, 20), 1e-5)
    ok("stergerea primului il ia si pe al doilea", [o["id"] for o in d.dependente(a["id"])] == [b["id"]])
    d.sterge(a["id"])
    aprox("dupa stergere placa e intreaga", cu(), V0)

    # fetele si cercurile golului: locuri pentru montaj si baza
    a = gol(c20, fel="simplu", dist=8.0)
    corp = d.evalueaza()[0][0]
    el = [x for x in d.elemente(corp) if x["ref"]["op"] == a["id"] and x["tip"] == "cerc"]
    ok("cercurile golului pentru montaj", sorted(round(float(x["p"][2]), 6) for x in el) == [12.0, 20.0])
    r = d.refera(corp, np.array([92.0, 40, 12]), np.array([0.0, 0, 1]))
    ok("fundul golului poate fi baza", r == {"tip": "fata", "op": a["id"], "fata": "sfarsit"}, str(r))
    x = d.extrude(s["id"], c9.cheie, 5, "+", baza=r)
    aprox("extrudare din fundul golului", solid.puncte(d.calculeaza(x))[:, 2].min(), 12.0)
    d.sterge(x["id"])

    # copii 3D
    V1 = cu()
    aprox("golul de copiat", V0 - V1, math.pi * 800)
    k = d.copiaza_corp(a["id"], 2, mod="liniar", d=[-30.0, 0, 0], c=[0, 0, 0], unghi=0, axa="Z")
    aprox("doua copii ale golului", V0 - cu(), 3 * math.pi * 800)
    ok("fiecare copie este in arbore", [o["nume"] for o in k] == ["Copie 1", "Copie 2"] and len(d.ops) == 5)
    d.modifica(a["id"], dist=5.0)
    aprox("copiile urmeaza originalul", V0 - cu(), 3 * math.pi * 500)
    d.anuleaza()
    ok("copii mutate in afara corpului: refuzate", "nu intalneste" in _eroare(
        lambda: d.modifica_copii(k[0]["id"], d=[0.0, -200, 0])))
    d.modifica_copii(k[1]["id"], d=[-25.0, 0, 0])
    ok("datele se schimba la toate copiile", [o["d"][0] for o in d.ops[-2:]] == [-25.0, -25.0] and not d.evalueaza()[1])
    d.anuleaza()
    ok("copie de gol in afara corpului: refuzata", "nu intalneste" in _eroare(
        lambda: d.copiaza_corp(a["id"], 1, mod="liniar", d=[0.0, 300, 0], c=[0, 0, 0], unghi=0, axa="Z")))
    k = d.copiaza_corp(e["id"], 3, mod="circular", d=[0, 0, 0], c=[200.0, 40, 0], unghi=90.0, axa="Z")
    c = d.evalueaza()[0]
    ok("trei copii ale corpului gaurit", len(c) == 4 and all(abs(solid.volum(x["forma"]) - cu()) < 1e-3 for x in c))
    q = solid.puncte(c[2]["forma"])
    ok("rotirea la 180 de grade", np.allclose(q.min(axis=0), (280, 0, 0), atol=1e-6) and
       np.allclose(q.max(axis=0), (400, 80, 20), atol=1e-6), str(q.min(axis=0)))
    d.anuleaza()
    ok("Anuleaza scoate toate copiile odata", len(d.evalueaza()[0]) == 1)
    k = d.copiaza_corp(e["id"], 1, mod="liniar", d=[0.0, 80, 0], c=[0, 0, 0], unghi=0, axa="Z", uneste=True)
    ok("copia lipita se uneste", len(d.evalueaza()[0]) == 1)
    aprox("volumul unirii", cu(), 2 * (V0 - 3 * math.pi * 800), 1e-6)
    f3 = os.path.join(dt, "goluri.m3d")
    d.salveaza(f3)
    d2 = Document.deschide(f3)
    aprox("salvare si deschidere", solid.volum(d2.evalueaza()[0][0]["forma"]), cu())

    # gol intr-o piesa deja montata: forma se ia tot din desen, golul merge cu piesa
    d, s, P = _prof(os.path.join(dt, "placa.dxf"))
    sup = pr["Contur 30 x 45"]
    e2 = d.extrude(s["id"], sup.cheie, 10, "+")
    e1 = d.extrude(s["id"], placa.cheie, 20, "+")
    rg = []
    for a, b in ((dict(op=e1["id"], tip="cerc", la="start"), dict(op=e2["id"], tip="cerc", la="sfarsit")),):
        c = {x["id"]: x for x in d.evalueaza()[0]}
        ea = next(x for x in d.elemente(c[e1["id"]]) if x["tip"] == "cerc" and x["ref"]["la"] == "start")
        eb = next(x for x in d.elemente(c[e2["id"]]) if x["tip"] == "cerc" and x["ref"]["la"] == "sfarsit")
        rg.append(d.regula({"id": -1, "tip": "montaj", "corp": e1["id"], "reguli": []}, ea["ref"], eb["ref"], None, None)[0])
    d.monteaza(e1["id"], rg)
    c = {x["id"]: x for x in d.evalueaza()[0]}
    T = c[e1["id"]]["st"][e1["id"]]["T"]
    ok("piesa a plecat din loc", not np.allclose(T, np.eye(4)))
    loc = d.loc_gol({"schita_id": s["id"], "profil": list(c20.cheie)}, None, list(c))
    ok("golul merge cu piesa montata", loc and loc.get("cu") == e1["id"] and loc["corp"] == e1["id"], str(loc))
    a = d.gol(schita_id=s["id"], profil=list(c20.cheie), fel="stanta", drept=6.0, unghi=1.0, **loc)
    x = {x["id"]: x for x in d.evalueaza()[0]}[e1["id"]]
    aprox("gaura de stanta in piesa montata", V0 - solid.volum(x["forma"]),
          math.pi * 600 + _trunchi(10, 10 + 14 * tg(g(1)), 14), 1e-6)
    m = np.linalg.inv(T)
    q = solid.puncte(x["forma"]) @ m[:3, :3].T + m[:3, 3]
    q = q[np.hypot(q[:, 0] - 92, q[:, 1] - 40) < 12]
    ok("gaura este la locul ei in piesa, cu muchia taietoare sus", abs(np.hypot(*(q[q[:, 2] > 19.9][:, :2] - (92, 40)).T).max()
       - 10) < 1e-6 and np.hypot(*(q[q[:, 2] < 0.1][:, :2] - (92, 40)).T).max() > 10.2)
    ok("stergerea piesei ia si golul", a["id"] in [o["id"] for o in d.dependente(e1["id"])])

    # stergerea si copierea in desen
    d, s, P = _prof(os.path.join(dt, "placa.dxf"))
    e = d.extrude(s["id"], placa.cheie, 20, "+")
    n = len(P)
    d.sterge_2d({s["id"]: c20.cheie})
    ok("forma stearsa dispare din desen", len(d.schita(s).profile) == n - 1)
    d.sterge_2d({s["id"]: d.elemente_forma(s["id"], placa.cheie, interior=True)})
    ok("forma cu tot ce e in ea", [p.descriere() for p in d.schita(s).profile] == ["Contur 30 x 45"])
    aprox("corpul facut din ea ramane", solid.volum(d.evalueaza()[0][0]["forma"]), V0)
    d.modifica(e["id"], dist=10.0)
    aprox("si se poate modifica", solid.volum(d.evalueaza()[0][0]["forma"]), V0 / 2)
    d.salveaza(f3)
    ok("stergerea se salveaza", len(Document.deschide(f3).schita(Document.deschide(f3).ops[0]).profile) == 1)
    for _ in range(3):
        d.anuleaza()
    ok("Anuleaza aduce formele inapoi", len(d.schita(d.op(s["id"])).profile) == n)
    k = d.copiaza_2d(din=s["id"], elemente_sursa=list(c9.cheie), mod="circular", n=5, c=[60.0, 40], d=[0, 0], unghi=60.0)
    cc = [x["c"] for x in k["schita"].elemente]
    r = math.dist((60, 40), next(x["c"] for x in c9.lant))
    ok("5 copii in cerc", len(cc) == 5 and all(abs(math.dist((60, 40), c) - r) < 1e-9 for c in cc) and
       all(abs(math.dist(cc[i], cc[i + 1]) - r) < 1e-9 for i in range(4)))
    g1 = d.loc_gol({"schita_id": k["id"], "profil": [0]}, None, [e["id"]])
    d.modifica(s["id"], dx=7.0)
    ok("copia 2D se muta cu desenul ei", d.plan(k).o[0] == 7.0 and (g1 is None or "corp" in g1))

    # forme cu arce, elipse si curbe spline
    def curbe(_d, m):
        m.add_lwpolyline([(0, 0), (200, 0), (200, 80), (0, 80)], close=True)
        m.add_ellipse((30, 40), (20, 0), 0.5)
        m.add_spline([(80, 20), (100, 10), (120, 25), (115, 50), (95, 65), (75, 45), (80, 20)])
        m.add_lwpolyline([(150, 30, 0), (180, 30, 1), (180, 50, 0), (150, 50, -0.3)], format="xyb", close=True)
        # raza de 0,1 care intra in gol: se stinge cand peretele se departeaza; apoi o racordare aproape tangenta
        m.add_lwpolyline([(20, 5, 0), (50, 5, 0), (50, 9, 0), (35.1, 9, -0.41421356), (35, 9.1, 0), (35, 15, 0),
                          (20, 15, 0)], format="xyb", close=True)
        m.add_lwpolyline([(60, 5, 0), (68, 5, 0.4150), (72, 9, 0), (72, 15, 0), (60, 15, 0)], format="xyb", close=True)
    d, s, P = _prof(_dxf(dt, "curbe.dxf", curbe))
    e = d.extrude(s["id"], P[-1].cheie, 20, "+")
    for p in P[:-1]:
        loc = d.loc_gol({"schita_id": s["id"], "profil": list(p.cheie)}, None, [e["id"]])
        d.gol(schita_id=s["id"], profil=list(p.cheie), fel="stanta", drept=6.0, unghi=1.0, **loc)
        x = d.evalueaza()[0][0]["forma"]
        aprox(f"stanta din {p.descriere()} ({', '.join(sorted({q['t'] for q in p.lant}))})",
              16000 * 20 - solid.volum(x), _forma_mare(p, tg(g(1)), 6, 20), 1.5e-3)
        d.anuleaza()
    el = next(q for p in P for q in p.lant if q["t"] == "S")
    arce = profile.in_arce(el)
    ab = max(min(abs(math.dist(q, a["c"]) - a["r"]) for a in arce if a["t"] == "A") for q in profile.puncte(el))
    ok("curba in arce: abatere sub 0,002", ab < 0.002, f"{ab:.5f}, {len(arce)} arce")


def fereastra(dt, cap=None):
    R = Robot(dt, cap)
    w, Qt, T = R.w, R.Qt, R.T
    ok("Gol, Copiere si Sterge 2D asteapta un desen", not (w.a_gol.isEnabled() or w.a_st2d.isEnabled()
                                                          or w.a_cop.isEnabled()))
    try:
        w.primeste([os.path.join(dt, "placa.dxf")])
        T.qWait(80)
        ok("Gol cere un corp", not w.a_gol.isEnabled() and w.a_st2d.isEnabled())
        R.clic((60, 0, 0))
        R.but(w.a_ext)
        R.scrie(w.p_ext.dist, "20")
        T.keyClick(w.p_ext.dist, Qt.Key_Return)
        T.qWait(60)
        corp = lambda: w.doc.evalueaza()[0][0]
        V0 = solid.volum(corp()["forma"])
        w.v.priveste("sus")
        p = w.p_gol

        # stanta din dreptunghi
        R.but(w.a_gol)
        ok("Gol deschide panoul si asteapta forma", w.cmd["pas"] == "forma" and w.panou.currentWidget() is p
           and not p.fel["stanta"].isVisible())
        R.clic((50, 25, 0))
        ok("dupa forma intreaba felul golului", w.cmd["forma"] and p.fel_ales() is None and p.intrebare.isVisible()
           and p.fel["stanta"].isVisible() and not p.b_ok.isEnabled())
        ok("la un dreptunghi nu apar stift si surub", not p.fel["stift"].isVisible() and not p.fel["surub"].isVisible())
        R.bifa(p.fel["stanta"])
        R.scrie(p.drept, "6")
        R.scrie(p.unghi, "1,5")
        ok("se vede corpul gaurit si golul", len(w.v._prev) == 4 and p.b_ok.isEnabled() and
           solid.volum(w.v.corpuri[2]["forma"]) < V0 - 30000, p.mesaj.text())
        ok("porneste de sus", "Z 20" in p.loc.text(), p.loc.text())
        R.poza("20_stanta")
        T.keyClick(p.unghi, Qt.Key_Return)
        T.qWait(80)
        V1 = solid.volum(corp()["forma"])
        ok("Enter: gaura de stanta in arbore", not w.cmd and w.doc.ops[-1]["fel"] == "stanta" and
           "Stanta 1" in w.arbore.topLevelItem(0).child(2).text(0) and V1 < V0 - 30000)

        # stift si surub din cercuri
        w.v.priveste("sus")
        R.clic((12 + 4.5, 12, 0))
        ok("cercul ales in desen", w.sel and w.sel[1].descriere() == "Cerc Ø9")
        T.keyClick(w, Qt.Key_G)
        T.qWait(60)
        ok("la cerc intreaba: stanta, stift, surub", w.cmd and all(r.isVisible() for r in p.fel.values())
           and p.fel_ales() is None)
        R.poza("21_intrebare")
        R.bifa(p.fel["stift"])
        T.keyClick(w, Qt.Key_Return)
        T.qWait(80)
        aprox("gaura de stift", V1 - solid.volum(corp()["forma"]), math.pi * 4.5 ** 2 * 20)
        V1 = solid.volum(corp()["forma"])
        w.v.priveste("sus")
        R.clic((108 - 4.5, 12, 0))
        R.but(w.a_gol)
        R.bifa(p.fel["surub"])
        ok("filetul propus: M10 (burghiu 8,5)", p.filet.isVisible() and p.filet.currentData() == 10, p.filet.currentText())
        ok("gaura de surub intreaba: tarod, trecere, lamaj", p.surub.isVisible() and p.surub.count() == 3 and
           p.surub.currentData() == "tarod" and p.gaura.valoare() == 8.5 and not p.lamaj.isVisible())
        R.lista(p.surub, "trecere")
        ok("la trecere propune M8, Ø9", p.filet.currentData() == 8 and p.gaura.valoare() == 9 and p.b_ok.isEnabled())
        R.lista(p.surub, "lamaj")
        ok("la lamaj: Ø14 x 8,6 din tabel", p.lamaj.isVisible() and p.lamaj.valoare() == 14 and p.lamaj_h.valoare() == 8.6)
        R.scrie(p.lamaj, "15")
        ok("cota schimbata de mana ramane", w.cmd["op"]["lamaj"] == 15, p.mesaj.text())
        R.poza("22a_lamaj")
        T.keyClick(p.lamaj, Qt.Key_Return)
        T.qWait(80)
        aprox("gaura cu lamaj", V1 - solid.volum(corp()["forma"]), math.pi * (7.5 ** 2 * 8.6 + 4.5 ** 2 * 11.4))
        ok("lamajul in arbore", "Lamaj 1   M8, Ø9 + Ø15 x 8,6" in w.arbore.topLevelItem(0).child(4).text(0),
           w.arbore.topLevelItem(0).child(4).text(0))
        w.modifica(w.doc.ops[-1]["id"])
        T.qWait(40)
        ok("se redeschide cu cotele lui", p.surub.currentData() == "lamaj" and p.lamaj.valoare() == 15 and
           p.gaura.valoare() == 9)
        R.lista(p.surub, "tarod")
        R.lista(p.filet, 12)
        R.poza("22_surub")
        T.mouseClick(p.b_ok, Qt.LeftButton)
        T.qWait(80)
        ok("numele urmeaza felul gaurii", w.doc.ops[-1]["nume"] == "Filet 1", w.doc.ops[-1]["nume"])
        aprox("gaura pentru M12: burghiu 10,2", V1 - solid.volum(corp()["forma"]), math.pi * 5.1 ** 2 * 20)
        V1 = solid.volum(corp()["forma"])

        # Alt gol: lista Peretii are la cercuri si gaurile din meniul Gauri; surubul nu tine cont de cercul desenat
        w.v.priveste("sus")
        R.clic((92, 50, 0))                      # cercul Ø20
        R.but(w.a_gol)
        R.bifa(p.fel["simplu"])
        texte = [p.pereti.itemText(k) for k in range(p.pereti.count()) if p.pereti.itemText(k)]
        ok("Alt gol, cerc: la Peretii apar si gaurile", texte == ["Drepti", "Conici, se largeste", "Conici, se ingusteaza"] +
           [t for t, _f, _s in w.p_gauri.FELURI.values()], str(texte))
        gol = lambda: V1 - solid.volum(next(c for c in w.doc.stare(None, w.cmd["ops"])["corpuri"])["forma"])
        R.lista(p.pereti, "trecere")
        ok("  de trecere: M8, nu dupa Ø20", p.filet.isVisible() and p.filet.currentData() == 8 and p.gaura.valoare() == 9 and
           not p.surub.isVisible() and p.pereti.isVisible() and w.cmd["op"]["surub"] == "trecere", f"{p.filet.currentText()} {p.mesaj.text()}")
        R.lista(p.filet, 6)
        R.lista(p.pereti, "lamaj")
        ok("  surubul ales ramane la alta gaura", p.filet.currentData() == 6 and p.lamaj.isVisible() and p.lamaj.valoare() == 11)
        aprox("  gaura cu lamaj din tabel", gol(), math.pi * (5.5 ** 2 * 6.5 + 3.3 ** 2 * 13.5))
        R.poza("22b_alt_gol_gauri")
        R.lista(p.pereti, "tarod")
        aprox("  pentru tarod: burghiul", gol(), math.pi * 2.5 ** 2 * 20)
        R.lista(p.pereti, "stift")
        aprox("  stiftul are diametrul cercului", gol(), math.pi * 100 * 20)
        R.lista(p.pereti, "stanta")
        ok("  gaura de stanta", p.drept.isVisible() and p.unghi.isVisible() and w.cmd["op"]["fel"] == "stanta")
        R.lista(p.pereti, "simplu")
        aprox("  gaura simpla", gol(), math.pi * 100 * 20)
        ok("  fara unghi", w.cmd["op"]["unghi"] == 0 and not p.unghi.isVisible())
        R.lista(p.pereti, "tarod")
        R.bifa(p.fel["surub"])
        ok("Gaura de surub propune mai departe dupa cerc", p.surub.isVisible() and p.filet.currentData() in (20, 22), p.filet.currentText())
        R.bifa(p.fel["simplu"])
        ok("  inapoi la Alt gol: surubul ales acolo", p.filet.currentData() == 6)
        w._gol_forme([next({"schita_id": w.doc.ops[0]["id"], "profil": list(q.cheie)} for q in w.doc.schita(w.doc.ops[0]).profile
                           if q.lant[0]["t"] == "L" or len(q.lant) > 1)])
        ok("alta forma, care nu e cerc: gaurile nu apar, felul se intreaba", p.pereti.count() == 3 and p.fel_ales() is None and not p.b_ok.isEnabled())
        R.bifa(p.fel["simplu"])
        ok("  numai drept sau conic", p.pereti.isVisible() and p.pereti.currentData() == 0 and not p.filet.isVisible())
        T.keyClick(p, Qt.Key_Escape)
        T.qWait(40)

        # gol infundat, apoi conic din muchia lui; de pe cealalta parte
        w.v.priveste("sus")
        R.clic((92, 50, 0))
        R.but(w.a_gol)
        R.bifa(p.fel["simplu"])
        R.lista(p.strapuns, False)
        R.scrie(p.dist, "0")
        ok("adancimea 0 este refuzata", not p.b_ok.isEnabled())
        R.scrie(p.dist, "5")
        T.mouseClick(p.b_int, Qt.LeftButton)
        T.qWait(40)
        ok("Din partea cealalta: porneste de jos", "Z 0" in p.loc.text() and w.cmd["loc"]["sens"] == "+", p.loc.text())
        T.mouseClick(p.b_int, Qt.LeftButton)
        T.qWait(40)
        T.keyClick(p.dist, Qt.Key_Return)
        T.qWait(80)
        aprox("gol infundat 5 mm", V1 - solid.volum(corp()["forma"]), math.pi * 500)
        V1 = solid.volum(corp()["forma"])
        g = w.doc.ops[-1]
        w.v.priveste("izo")
        R.but(w.a_gol)
        R.clic((92 - 10 * math.sqrt(0.5), 40 + 10 * math.sqrt(0.5), 15))
        ok("muchia din fundul golului se alege", w.cmd["forma"] == {"sursa": {"op": g["id"], "la": "sfarsit"}},
           str(w.cmd["forma"]))
        R.bifa(p.fel["simplu"])
        R.lista(p.pereti, 1)
        R.scrie(p.unghi, "3")
        R.poza("23_din_muchie")
        T.keyClick(p.unghi, Qt.Key_Return)
        T.qWait(80)
        aprox("conic din muchia golului", V1 - solid.volum(corp()["forma"]),
              _trunchi(10, 10 + 15 * math.tan(math.radians(3)), 15))
        V1 = solid.volum(corp()["forma"])
        w.modifica(w.doc.ops[-1]["id"])
        T.qWait(40)
        ok("golul se redeschide cu datele lui", w.cmd and p.fel_ales() == "simplu" and p.unghi.valoare() == 3
           and p.b_ok.isEnabled())
        T.keyClick(w, Qt.Key_Escape)
        T.qWait(40)
        aprox("Esc nu schimba nimic", solid.volum(corp()["forma"]), V1)

        # copierea unui gol si a corpului
        c = w.p_cop
        w._pune_ales(4)
        w.a_c3.trigger()
        T.qWait(40)
        ok("copierea pleaca de la golul ales in arbore", w.cmd["ce"] == {"sursa": 4} and "Stift 1" in c.ce.text())
        R.scrie(c.d[1], "56")
        R.poza("24_copie_gol")
        T.keyClick(c.d[1], Qt.Key_Return)
        T.qWait(80)
        aprox("copia gaurii de stift", V1 - solid.volum(corp()["forma"]), math.pi * 4.5 ** 2 * 20)
        w._pune_ales(None)
        w.a_c3.trigger()
        T.qWait(40)
        R.clic((60, 5, 20))
        ok("clic pe corp: se copiaza corpul", w.cmd["ce"] == {"sursa": 2}, str(w.cmd["ce"]))
        R.scrie(c.d[0], "-140")
        c.n.setValue(2)
        T.qWait(200)
        ok("previzualizarea copiilor", len(w.v._prev) == 4 and c.b_ok.isEnabled(), c.mesaj.text())
        T.mouseClick(c.b_ok, Qt.LeftButton)
        T.qWait(80)
        ok("doua corpuri noi", len(w.v.corpuri) == 3 and not w.cmd)
        w.v.incadreaza()
        R.poza("25_copii_corp")
        R.but(w.a_undo)
        ok("Anuleaza: un singur pas", len(w.v.corpuri) == 1)

        # copierea unei forme 2D in cerc
        w.v.priveste("sus")
        R.clic((140, 30, 0))
        ok("forma 30 x 45", w.sel and w.sel[1].descriere() == "Contur 30 x 45")
        w.a_c2.trigger()
        T.qWait(40)
        R.lista(c.mod, "circular")
        T.mouseClick(c.b_centru, Qt.LeftButton)
        R.clic((102, 40, 0))
        ok("centrul luat din cercul Ø20", c.c[0].valoare() == 92 and c.c[1].valoare() == 40, c.c[0].text())
        c.n.setValue(4)
        T.qWait(200)
        ok("copii peste original: refuzate", not c.b_ok.isEnabled() and "original" in c.mesaj.text(), c.mesaj.text())
        c.n.setValue(3)
        T.qWait(200)
        R.poza("26_copie_2d")
        T.mouseClick(c.b_ok, Qt.LeftButton)
        T.qWait(80)
        k = w.doc.ops[-1]
        ok("copia 2D: 3 profile noi in desen", k["tip"] == "copie2d" and len(k["schita"].profile) == 3
           and k["id"] in w.v.schite)
        w.v.incadreaza()
        R.clic((155 - 63 - 55, 40 + 63 - 63 + 0, 0))
        w._alege(None)
        w._pune_ales(k["id"])
        T.qWait(30)
        w.modifica(k["id"])
        c.n.setValue(1)
        T.qWait(200)
        T.mouseClick(c.b_ok, Qt.LeftButton)
        T.qWait(60)
        ok("copia 2D se modifica", len(w.doc.op(k["id"])["schita"].profile) == 1)

        # stergerea formelor 2D
        w.v.priveste("sus")
        n = len(w.v.schite[1]["schita"].profile)
        R.but(w.a_st2d)
        ok("Sterge 2D deschide panoul", w.panou.currentWidget() is w.p_st and not w.p_st.b_ok.isEnabled())
        R.clic((102, 40, 0))
        R.clic((60, 0, 0))
        ok("doua forme de sters, corpurile raman", len(w.cmd["ales"]) == 2 and "raman" in w.p_st.mesaj.text(),
           w.p_st.mesaj.text())
        R.poza("27_sterge_2d")
        R.clic((60, 0, 0))
        ok("al doilea clic o scoate din lista", len(w.cmd["ales"]) == 1)
        T.keyClick(w, Qt.Key_Return)
        T.qWait(60)
        ok("cercul Ø20 nu mai este in desen", len(w.v.schite[1]["schita"].profile) == n - 1)
        ok("golul facut din el ramane", not w.doc.evalueaza()[1])
        w.v.priveste("sus")
        R.but(w.a_st2d)
        R.lista(w.p_st.ce, "linie")
        R.clic((60, 83, 0))
        ok("o axa se poate sterge singura", len(w.cmd["ales"]) == 1 and len(w.cmd["ales"][0][1]) == 1)
        T.keyClick(w, Qt.Key_Escape)
        T.qWait(30)
        w._pune_ales(1)
        T.qWait(30)
        ok("panoul desenului spune ce s-a sters", w.p_imp.b_inapoi.isVisible())
        T.mouseClick(w.p_imp.b_inapoi, Qt.LeftButton)
        T.qWait(60)
        ok("Adu inapoi", len(w.v.schite[1]["schita"].profile) == n)
        w._pune_ales(None)
        w.v.priveste("sus")
        R.clic((140, 30, 0))
        T.keyClick(w, Qt.Key_Delete)
        T.qWait(40)
        ok("Del pe o forma: o propune la stergere", w.cmd and w.cmd["tip"] == "sterge2d" and len(w.cmd["ales"]) == 1)
        T.keyClick(w, Qt.Key_Escape)
    finally:
        w.doc.modificat = False
        w.close()
