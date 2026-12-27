"""Verificarea ansamblului din piese .m3d: potrivirile, mecanismele, fisierele si fereastra."""
import json
import math
import os
import time

import numpy as np

from . import potriviri, solid
from .asamblare import Asamblare, Piesa
from .autotest import Robot, aprox, ok
from .autotest_desen import _cerc, _doc, _drept, _gol, placa
from .autotest_rotire import _rau
from .document import Document
from .solid import EroareSolid


def bolt():
    """Ø9 x 30, cu cap Ø14 x 8: axa pe Z, capul de la Z30 la Z38."""
    d, s = _doc([_cerc(0, 0, 4.5), _cerc(50, 0, 7.0)])
    a = d.extrude(s["id"], (0,), 30, "+")
    t = d.adauga_figura([_cerc(0, 0, 7.0)])
    d.extrude(t["id"], (0,), 8, "+", baza={"tip": "fata", "op": a["id"], "fata": "sfarsit"}, uneste=True)
    return d


def bara(L):
    """Bara de mecanism: L x 20 x 10, cu doua gauri Ø8 la distanta L."""
    d, s = _doc(_drept(-10, -10, L + 10, 10) + [_cerc(0, 0, 4), _cerc(L, 0, 4)])
    a = d.extrude(s["id"], (0, 1, 2, 3), 10, "+")["id"]
    for i in (4, 5):
        _gol(d, s, (i,), a, fel="simplu")
    return d


def _p(doc, nume):
    return Piesa(json.dumps(doc.date()), None, nume)


def _cap(x, ref):
    return {"i": x["id"], "ref": ref}


def _cauta(A, x, tip, p=None, r=None):
    """Elementul piesei x de felul dat, cel mai aproape de punctul p (in coordonatele piesei)."""
    els = [e for e in A.piesa(x["id"]).elemente if e["tip"] == tip and (r is None or abs((e.get("r") or 0) - r) < 1e-6)]
    return _cap(x, min(els, key=lambda e: np.linalg.norm(e["p"] - p))["ref"])


def _fata(x, op, nume):
    return _cap(x, {"tip": "fata", "op": op, "fata": nume})


def _derivate(leg, S, h=1e-6):
    """Cea mai mare diferenta dintre derivatele scrise si cele numerice."""
    r0, J, _l = S.ecuatii()
    rau = 0.0
    for k in range(6 * S.n):
        r = []
        for s in (h, -h):
            T, c = {a: M.copy() for a, M in S.T.items()}, S.c.copy()
            x = np.zeros(6 * S.n)
            x[k] = s
            S.misca(x)
            r.append(S.ecuatii()[0])
            S.T, S.c = T, c
        rau = max(rau, float(np.abs((r[0] - r[1]) / (2 * h) - J[:, k]).max()))
    return rau


def calcul(dt):
    A = Asamblare()
    pl, bo = _p(placa(), "placa"), _p(bolt(), "bolt")
    x, b1, b2 = A.adauga([pl, bo, bo])
    ok("piese adaugate: prima este fixata, celelalte langa ea", [q["fixa"] for q in A.instante] == [True, False, False] and
       abs(A.cutie()[0][0] - 10) < 0.01 and b1["T"][0, 3] > 210 and b2["T"][0, 3] > b1["T"][0, 3] and [q["nume"] for q in A.instante] == ["placa:1", "bolt:1", "bolt:2"])
    ok("  aceeasi piesa se tine o singura data", len(A.piese) == 2)
    ok("  miscari libere", A.libere() == {x["id"]: 0, b1["id"]: 6, b2["id"]: 6})
    # ---- insertie: boltul in gaura Ø9 a lamajului (190, 25), cu capul pe fundul lui, la Z 11,4
    sub = _cauta(A, b1, "cerc", np.array([0, 0, 30.0]), 7.0)
    fund = _cauta(A, x, "cerc", np.array([190, 25, 11.4]), 7.0)
    p = A.potriveste(A.propune(sub, fund))
    T = A.inst(b1["id"])["T"]
    ok("insertie: aleasa singura la doua cercuri", p["fel"] == "insertie" and p["nume"] == "Insertie 1")
    ok("  boltul sta in gaura", np.allclose(T[:3, 3], [190, 25, -18.6], atol=1e-3) and np.allclose(T[:3, 2], [0, 0, 1], atol=1e-6), str(T.round(4).tolist()))
    ok("  se mai poate numai roti", A.libere()[b1["id"]] == 1, str(A.libere()))
    A.modifica(p["id"], sens=-p["sens"])
    ok("  intoarsa: cu capul in jos", np.allclose(A.inst(b1["id"])["T"][:3, 2], [0, 0, -1], atol=1e-6))
    A.modifica(p["id"], sens=p["sens"] * -1, val=5.0)
    aprox("  departarea de 5 mm", abs(A.inst(b1["id"])["T"][2, 3] + 18.6), 5, 1e-3)
    n = len(A._undo)
    A.anuleaza()
    A.anuleaza()
    ok("Anuleaza, pas cu pas", len(A._undo) == n - 2 and np.allclose(A.inst(b1["id"])["T"][:3, 3], [190, 25, -18.6], atol=1e-3))
    A.reface()
    ok("  Refa", np.allclose(A.inst(b1["id"])["T"][:3, 2], [0, 0, -1], atol=1e-6))
    A.anuleaza()
    # ---- concentric + suprafete lipite
    A.potriveste(A.propune(_cauta(A, b2, "cerc", np.zeros(3), 4.5), _cauta(A, x, "cerc", np.array([30, 85, 0.0]), 5.0), "concentric"))
    ok("concentric: doua miscari libere", A.libere()[b2["id"]] == 2, str(A.libere()))
    q = A.potriveste(A.propune(_fata(b2, 4, "start"), _fata(x, 2, "sfarsit")))
    T = A.inst(b2["id"])["T"]
    ok("coincident: capul boltului pe fata de sus", q["fel"] == "coincident" and np.allclose(T[:2, 3], [30, 85], atol=1e-3), str(T.round(3).tolist()))
    r = _rau(lambda: A.potriveste(A.propune(_fata(b2, 4, "sfarsit"), _fata(x, 2, "start"))))
    ok("potrivire care se contrazice: se spune si nu se pune", "celelalte" in r and len(A.potriviri) == 3, r)
    ok("piesa fixata: nu se muta", "acelasi" in _rau(lambda: A.propune(sub, sub)) or "diferite" in _rau(lambda: A.propune(sub, sub)))
    # ---- mutarea cu mouse-ul: boltul numai se roteste, placa libera duce boltul cu ea
    S = A.trage_incepe(b1["id"])
    M0 = A.inst(b1["id"])["T"]
    ok("tras: boltul asezat ramane in gaura", (S.trage(b1["id"], M0[:3, 3], M0[:3, 3] + [50.0, 20, 9]) or True) and np.allclose(S.T[b1["id"]][:3, 3], M0[:3, 3], atol=1e-2),
       str(S.T[b1["id"]][:3, 3]))
    ok("  piesa fixata nu se trage", A.trage_incepe(x["id"]) is None)
    A.fixeaza(x["id"], False)
    S = A.trage_incepe(x["id"])
    q0 = np.array([110.0, 55, 20])
    S.trage(x["id"], q0, q0 + [0, 40.0, 0])
    ok("  placa libera se duce cu tot cu bolturi", np.allclose(S.T[x["id"]][:3, 3], [0, 40, 0], atol=0.5) and
       np.allclose(S.T[b1["id"]][:3, 3] - M0[:3, 3], [0, 40, 0], atol=0.5) and S.buna(), str(S.T[b1["id"]][:3, 3] - M0[:3, 3]))
    A.trage_gata(S)
    ok("  un pas de anulat", np.allclose(A.inst(x["id"])["T"][1, 3], 40, atol=0.5) and A.anuleaza() and A.inst(x["id"])["T"][1, 3] == 0)
    A.fixeaza(x["id"], True)
    # ---- fisierul
    f = os.path.join(dt, "ans.m3a")
    A.salveaza(f)
    B = Asamblare.deschide(f)
    ok("salvat si deschis la fel", all(np.array_equal(a["T"], b["T"]) for a, b in zip(A.instante, B.instante)) and
       [q["nume"] for q in B.potriviri] == [q["nume"] for q in A.potriviri] and not B.rele() and B.libere() == A.libere())
    d = Document()
    d.salveaza(os.path.join(dt, "gol.m3d"))
    ok("fisiere gresite: se spune", "ansamblu" in _val(lambda: Asamblare.deschide(os.path.join(dt, "gol.m3d"))) and
       "vizibil" in _val(lambda: Piesa.citeste(os.path.join(dt, "gol.m3d"))) and "piesa" in _val(lambda: Piesa.citeste(f)))
    _mecanism()
    _feluri()
    _actualizare(dt)
    _copiere(dt)
    _fara_rost()
    _atinse()


def _atinse():
    """Suprafetele la nivel sau lipite; cele lipite chiar se ating, nu sunt numai in acelasi plan."""
    A = Asamblare()
    a, k = A.adauga([_p(placa(), "placa"), _p(_coltar(), "coltar")])
    T0 = k["T"]
    p = A.propune(_fata(k, 2, "sfarsit"), _fata(a, 2, "sfarsit"))
    A.potriveste(p, (np.array([5.0, 5, 0]), np.array([60.0, 80, 20])))
    T, e = k["T"], A.element(p["a"])
    ok("sus pe sus: la nivel, fara sa se intoarca sau sa se duca in alta parte", p["sens"] == 1 and np.allclose(T[:3, :3], np.eye(3), atol=1e-6) and
       np.allclose(T[:2, 3], T0[:2, 3], atol=1e-6) and abs(e["p"][2] - 20) < 1e-6, str(T.round(4).tolist()))
    # doua laterale care se privesc: mai intai in acelasi plan, apoi se ating acolo unde s-a dat clic
    lat = [f for f in A.piesa(k["id"]).doc.fete_op(2, A.piesa(k["id"]).stare["st"]) if isinstance(f[0], int)]
    pl = [f for f in A.piesa(a["id"]).doc.fete_op(2, A.piesa(a["id"]).stare["st"]) if isinstance(f[0], int)]
    f, g = next((u, v) for u in lat for v in pl if u[2] @ v[2] < -0.999 and abs(u[2][1]) > 0.9)
    mij = lambda x, n: A.piesa(x["id"]).urma({"tip": "fata", "op": 2, "fata": n}).mean(axis=(0, 1))
    cu, cv = mij(k, f[0]), mij(a, g[0])
    la = lambda x, q: x["T"][:3, :3] @ q + x["T"][:3, 3]
    p = A.propune(_fata(k, 2, f[0]), _fata(a, 2, g[0]))
    fara = A.incearca(p)[k["id"]]
    A.potriveste(p, (cu, cv))
    T, u, v = k["T"], la(k, cu), la(a, cv)
    ok("fata pe fata laterala: se ating unde s-a dat clic", p["sens"] == -1 and A._se_ating(p) and np.allclose((u - v)[:2], 0, atol=1e-4) and not A.rele(), str(u - v))
    ok("  fara clicuri ramanea departe, in acelasi plan", np.linalg.norm(fara[:3, 3] - T[:3, 3]) > 50, str(fara[:3, 3] - T[:3, 3]))
    ok("  la nivel a ramas", abs(A.element(_fata(k, 2, "sfarsit"))["p"][2] - 20) < 1e-6)
    T = k["T"]
    A.modifica(A.potriviri[-1]["id"], (cu + np.cross(f[2], [0, 0, 1.0]) * 3, cv))
    ok("  daca se ating deja, piesa nu mai aluneca", np.allclose(k["T"], T, atol=1e-6))
    # prima piesa este cea fixata: vine cealalta
    A = Asamblare()
    a, k = A.adauga([_p(placa(), "placa"), _p(_coltar(), "coltar")])
    p = A.propune(_fata(a, 2, g[0]), _fata(k, 2, f[0]))
    A.potriveste(p, (cv, cu))
    ok("  prima aleasa este fixata: vine cealalta", A._se_ating(p) and np.array_equal(a["T"], np.eye(4)) and not A.rele())
    # o suprafata pe doua plane aproape paralele: s-ar intalni la zeci de metri
    e = lambda z, n: {"tip": "fata", "p": np.array([0, 0, z]), "d": np.array(n) / np.linalg.norm(n), "r": None}
    q = {"fel": "coincident", "sens": 1}
    leg = [(q, 1, e(0.0, [0, 0, 1.0]), 2, e(0.0, [0, 0, 1.0])), (q, 1, e(0.0, [0, 0, 1.0]), 2, e(10.0, [0, 1.5e-4, 1.0]))]
    ok("plane aproape paralele: piesa nu pleaca la zeci de metri", not potriviri.Sistem(leg, {1: 0}, {1: np.eye(4), 2: np.eye(4)},
       {1: np.zeros(3), 2: np.zeros(3)}, 100.0).rezolva())


def _fara_rost():
    """Piesele se rotesc numai cat cere potrivirea si vine numai piesa care vine."""
    def pus(p):
        """Pune potrivirea -> {piesa care s-a miscat: (grade, deplasarea mijlocului)}."""
        T0, out = A.locuri(), {}
        A.potriveste(p)
        for x in A.instante:
            T, V, c = x["T"], T0[x["id"]], A.piesa(x["id"]).mijloc
            d = T[:3, :3] @ c + T[:3, 3] - V[:3, :3] @ c - V[:3, 3]
            u = math.degrees(math.acos(np.clip((np.trace(T[:3, :3] @ V[:3, :3].T) - 1) / 2, -1, 1)))
            if u > 0.01 or np.linalg.norm(d) > 1e-3:
                out[x["id"]] = u, d
        return out

    def c(x, p, tip="cerc"):
        return _cauta(A, x, tip, np.array(p, float))
    A = Asamblare()
    a, b = A.adauga([_p(placa(), "placa")] * 2)
    r = pus(A.propune(c(b, [30, 85, 0]), c(a, [30, 85, 20]), "concentric"))
    ok("gaura pe gaura: placa vine drept, fara sa se roteasca", list(r) == [b["id"]] and r[b["id"]][0] < 0.01 and abs(r[b["id"]][1][1]) < 1e-3, str(r))
    pus(A.propune(_fata(b, 2, "start"), _fata(a, 2, "sfarsit")))
    r = pus(A.propune(c(b, [190, 85, 0]), c(a, [190, 85, 20]), "concentric"))
    ok("  a doua gaura este deja la locul ei: nu se misca nimic", not r and A.libere()[b["id"]] == 0, str(r))
    A = Asamblare()
    a, k = A.adauga([_p(placa(), "placa"), _p(_coltar(), "coltar")])
    r = pus(A.propune(c(k, [0, 0, 0], "punct"), c(a, [10, 5, 20], "punct")))
    ok("varf pe varf: numai deplasare", r[k["id"]][0] < 0.01 and np.allclose(A.inst(k["id"])["T"][:3, 3], [10, 5, 20], atol=1e-6), str(r))
    # bara intre doua placi: capatul al doilea o roteste pe ea, nu aduce placa
    A = Asamblare()
    a, b, k = A.adauga([_p(placa(), "placa")] * 2 + [_p(bara(100), "bara")])
    loc = np.eye(4)
    loc[:3, 3] = [250 - 30, 105 - 25, 0]         # gaura (30, 25) a placii 2 la 100 mm de gaura (190, 25) a placii 1
    A._muta({b["id"]: loc})
    r = pus(A.propune(c(k, [0, 0, 0]), c(a, [190, 25, 20])))
    ok("bara: primul capat", list(r) == [k["id"]] and r[k["id"]][0] < 0.01, str(r))
    r = pus(A.propune(c(k, [100, 0, 0]), c(b, [30, 25, 20])))
    ok("  al doilea capat: se roteste bara, placa a doua ramane pe loc", list(r) == [k["id"]] and abs(r[k["id"]][0] - math.degrees(math.atan2(80, 60))) < 0.01, str(r))
    A.anuleaza()
    loc = loc.copy()
    loc[:3, 3] += [60, -35, 12]
    A._muta({b["id"]: loc})
    r = pus(A.propune(c(k, [100, 0, 0]), c(b, [30, 25, 20])))
    ok("  daca bara nu ajunge, vine placa, fara sa se roteasca", list(r) == [b["id"]] and r[b["id"]][0] < 0.01, str(r))
    # ce este prins numai de piesa care vine merge odata cu ea
    A = Asamblare()
    a, b, k = A.adauga([_p(placa(), "placa")] * 2 + [_p(bolt(), "bolt")])
    pus(A.propune(_fata(b, 2, "start"), _fata(a, 2, "sfarsit")))
    pus(A.propune(c(k, [0, 0, 30]), c(b, [190, 25, 20])))
    r = pus(A.propune(c(b, [30, 85, 0]), c(a, [30, 85, 20]), "concentric"))
    ok("placa vine cu boltul din ea", set(r) == {b["id"], k["id"]} and np.allclose(r[b["id"]][1], r[k["id"]][1], atol=1e-3) and max(v[0] for v in r.values()) < 0.01, str(r))


def _coltar():
    """Bloc 40 x 20 x 10 cu un colt inalt de 25: in oglinda este alta piesa."""
    d, s = _doc(_drept(0, 0, 40, 20) + [_cerc(30, 10, 3)])
    a = d.extrude(s["id"], (0, 1, 2, 3), 10, "+")["id"]
    _gol(d, s, (4,), a, fel="simplu")
    t = d.adauga_figura(_drept(0, 0, 8, 8))
    d.extrude(t["id"], (0, 1, 2, 3), 25, "+", uneste=True)
    return d


def _date(mod, **k):
    return dict(dict(mod=mod, n=1, d=[0.0] * 3, c=[0.0] * 3, unghi=90.0, pe="y", dir=np.eye(3)[2], axe=[np.eye(3)[0], np.eye(3)[1]]), **k)


def _loc(A, x):
    """Cutia piesei la locul ei, din forma adevarata."""
    return np.round(np.array(solid.cutie_exacta(solid.mutat(A.piesa(x["id"]).corpuri[0]["forma"], x["T"]))), 3) + 0.0


def _copiere(dt):
    A = Asamblare()
    pl, b = A.adauga([_p(placa(), "placa"), _p(bolt(), "bolt")])
    A.potriveste(A.propune(_cauta(A, b, "cerc", np.array([0, 0, 30.0]), 7.0), _cauta(A, pl, "cerc", np.array([190, 25, 20.0]), 7.0)))
    T0, n = A.inst(b["id"])["T"], len(A._undo)
    c = A.copiaza_la(b["id"], A.copii(b["id"], _date("liniar", n=3, d=[-40.0, 0.0, 0.0])))
    ok("copii in linie", [x["nume"] for x in c] == ["bolt:2", "bolt:3", "bolt:4"] and np.allclose([x["T"][:3, 3] - T0[:3, 3] for x in c],
                                                                                              [[-40, 0, 0], [-80, 0, 0], [-120, 0, 0]]))
    ok("  un pas de anulat, piese libere, fara potriviri", len(A._undo) == n + 1 and A.libere()[c[0]["id"]] == 6 and len(A.potriviri) == 1 and len(A.piese) == 2)
    ok("  numere noi, fara repetari", len({x["id"] for x in A.instante} | {A.potriviri[0]["id"]}) == 6)
    A.anuleaza()
    c = A.copii(b["id"], _date("circular", n=3, c=[110.0, 55.0, 0.0]))
    ok("in cerc in jurul mijlocului placii", np.allclose([T[:2, 3] for T in c], [[140, 135], [30, 85], [80, -25]]), str(c[0].round(3).tolist()))
    r = _rau(lambda: A.copii(b["id"], _date("circular", n=4, c=[110.0, 55.0, 0.0])))
    ok("  a patra ar veni peste piesa: se spune", "peste piesa" in r, r)
    A = Asamblare()
    p, k = A.adauga([_p(placa(), "placa"), _p(_coltar(), "coltar")])
    x0 = _loc(A, k)
    P = [float(x0[0][0]) - 10.0, 0.0, 0.0]
    V = solid.volum(A.piesa(k["id"]).corpuri[0]["forma"])
    o = A.copiaza_la(k["id"], A.copii(k["id"], _date("oglinda", c=P)))[0]
    q = _loc(A, o)
    ok("in oglinda", A.in_oglinda(o) and np.allclose(q, [[P[0] - 50, 0, 0], [P[0] - 10, 20, 25]]), str(q))
    f = solid.mutat(A.piesa(o["id"]).corpuri[0]["forma"], o["T"])
    aprox("  acelasi volum", solid.volum(f), V)
    e = A.element(_cauta(A, o, "cerc", np.array([30, 10, 10.0]), 3.0))
    ok("  gaura ei este in locul simetric", np.allclose(e["p"][:2], [P[0] - 40, 10]), str(e["p"]))
    s = A.copii(k["id"], _date("simetric", c=P))[0]
    ok("simetric, fara oglindire", np.allclose(s[:3, :3], np.eye(3)) and np.allclose(s[:3, 3] - k["T"][:3, 3], [-60, 0, 0], atol=2e-3), str(s[:3, 3]))
    ok("  amandoua axele: trei copii", len(A.copii(k["id"], _date("simetric", c=[P[0], 50.0, 0], pe="xy"))) == 3)
    # piesa in oglinda se potriveste ca oricare alta si ramane in oglinda
    ref = _cauta(A, o, "cerc", np.array([30, 10, 0.0]), 3.0)
    A.potriveste(A.propune(ref, _cauta(A, p, "cerc", np.array([30, 85, 20.0]), 5.0), "insertie"))
    T, e = A.inst(o["id"])["T"], A.element(ref)
    ok("  potrivita pe placa", not A.rele() and np.allclose(e["p"], [30, 85, 20], atol=1e-3) and A.in_oglinda(A.inst(o["id"])) and
       np.allclose(T[:3, :3] @ T[:3, :3].T, np.eye(3), atol=1e-9), str(e["p"]))
    f = os.path.join(dt, "ogl.m3a")
    A.salveaza(f)
    B = Asamblare.deschide(f)
    ok("  salvata si deschisa la fel", np.array_equal(B.inst(o["id"])["T"], T) and json.load(open(f, encoding="utf-8"))["ansamblu"] == 2 and not B.rele())


def fereastra_copiere(dt, cap):
    from PySide6 import QtCore
    from PySide6.QtTest import QTest
    from .fereastra_ans import FereastraAnsamblu
    Qt = QtCore.Qt
    r = Robot(dt, cap)
    w = r.w
    fis = {}
    for n, d in (("placa", placa()), ("coltar", _coltar())):
        fis[n] = os.path.join(dt, n + ".m3d")
        d.salveaza(fis[n])
    f = FereastraAnsamblu(w, w.setari)
    try:
        f.setAttribute(Qt.WA_ShowWithoutActivating)
        f.move(-6000, 0)
        f.raise_ = f.activateWindow = lambda: None
        f.show()
        QTest.qWait(200)
        w.f_ans = r.w = f
        r.app.setActiveWindow(f)
        clic, misca, pixel, poza, A, p = r.clic, r.misca, r.pixel, r.poza, f.ans, f.p_cop
        ok("Copiere: fara piese nu se poate", not f.a_cop.isEnabled())
        f.primeste([fis["placa"], fis["coltar"]])
        QTest.qWait(50)
        pl, k = A.instante
        x0 = k["T"][0, 3]
        f.pune_ales(None)
        f.a_cop.trigger()
        ok("fara piesa aleasa: o cere", f.cmd["pas"] == "ce" and p.isVisible() and not p.b_ok.isEnabled() and f.a_cop.isChecked() and not f.a_potr.isChecked())
        clic((x0 + 25, 4, 10))
        ok("  aleasa cu clic", f.cmd["i"] == k["id"] and "coltar:1" in p.ce.text() and "pasul" in p.mesaj.text(), p.mesaj.text())
        r.scrie(p.d[1], "30")
        p.n.setValue(3)
        QTest.qWait(250)
        ok("copiile se vad inainte de OK", sum(q < 0 for q in f.v.piese) == 3 and len(A.instante) == 2 and p.b_ok.isEnabled() and "3 copii" in p.mesaj.text(), p.mesaj.text())
        f.v.incadreaza()
        poza("95_copiere_linie")
        QTest.keyClick(p, Qt.Key_Return)
        QTest.qWait(50)
        ok("  Enter: trei piese noi", f.cmd is None and len(A.instante) == 5 and all(q > 0 for q in f.v.piese) and len(f.v.piese) == 5 and
           f.arbore.topLevelItem(0).childCount() == 5 and "3 copii puse" in f.st_text.text(), f.st_text.text())
        ok("  la locul lor", np.allclose([x["T"][1, 3] for x in A.instante[2:]], [30, 60, 90]))
        f.a_undo.trigger()
        ok("  Anuleaza le ia pe toate", len(A.instante) == 2 and len(f.v.piese) == 2)
        # ---- in cerc, in jurul unei gauri a placii
        f.v.priveste("sus")
        f.v.incadreaza()
        f.pune_ales(k["id"])
        f.copiere("circular")
        ok("in cerc: cere centrul", f.cmd["i"] == k["id"] and f.cmd["pas"] == "centru" and p.b_centru.isChecked())
        q = (190 - 7 / math.sqrt(2), 25 - 7 / math.sqrt(2), 20)
        misca(pixel(q))
        ok("  cercul de sub cursor se vede", (f.v._cheie_sub or ("",))[0] == "el", str(f.v._cheie_sub))
        clic(q)
        ok("  centrul gaurii", p.c[0].valoare() == 190 and p.c[1].valoare() == 25 and p.axa.currentText() == "Z" and f.cmd["pas"] == "gata" and
           len(f.cmd["T"]) == 1 and "placa:1" in p.b_centru.text(), p.b_centru.text())
        p.n.setValue(3)
        QTest.qWait(250)
        f.v.priveste("izo")
        f.v.incadreaza()
        poza("96_copiere_cerc")
        T = [t.copy() for t in f.cmd["T"]]
        dr = k["T"][:2, 3] - [190, 25]
        ok("  copiile", np.allclose(T[1][:2, 3], [190 - dr[0], 25 - dr[1]]) and len(T) == 3)
        p.n.setValue(4)
        QTest.qWait(250)
        ok("  a patra peste piesa: OK oprit", not p.b_ok.isEnabled() and "peste piesa" in p.mesaj.text() and not any(q < 0 for q in f.v.piese), p.mesaj.text())
        # ---- in oglinda
        r.lista(p.mod, "oglinda")
        ok("in oglinda fata de aceeasi gaura", p.plan.isVisible() and p.pe.isVisible() and not p.n.isVisible() and p.b_ok.isEnabled() and len(f.cmd["T"]) == 1,
           p.mesaj.text())
        r.lista(p.pe, "xy")
        ok("  amandoua axele", len(f.cmd["T"]) == 3)
        poza("97_copiere_oglinda")
        p.b_ok.click()
        QTest.qWait(50)
        t = [f.arbore.topLevelItem(0).child(j).text(0) for j in range(5)]
        ok("  in arbore", len(A.instante) == 5 and sum("in oglinda" in x for x in t) == 2, str(t))
        o = max((x for x in A.instante if A.in_oglinda(x)), key=lambda x: (x["T"][:3, :3] @ [20, 15, 10] + x["T"][:3, 3])[0])
        f.v.priveste("sus")
        f.v.incadreaza()
        clic(tuple(o["T"][:3, :3] @ [20, 15, 10] + o["T"][:3, 3]))
        ok("  piesa in oglinda se alege cu clic", f._oid() == o["id"])
        ok("  STEP", len(A.forme()) == 5 and all(solid.volum(s) > 0 for s in A.forme()))
        f.copiere("simetric")
        QTest.keyClick(p, Qt.Key_Escape)
        QTest.qWait(30)
        ok("Esc renunta", f.cmd is None and len(A.instante) == 5 and f.panou.isHidden() and all(q > 0 for q in f.v.piese))
        f.copiere("liniar")
        f.potriveste()
        ok("Potrivire inchide copierea", f.cmd and not f.cmd.get("cop") and f.panou.currentWidget() is f.p and f.a_potr.isChecked() and not f.a_cop.isChecked())
        f._renunta()
    finally:
        f.ans.modificat = w.doc.modificat = False
        f.close()
        w.close()


def _val(f):
    try:
        f()
    except (ValueError, EroareSolid) as e:
        return str(e)
    return ""


def _mecanism():
    """Patrulater articulat inchis: baza 100, manivela 30, biela 90, balansier 60."""
    A = Asamblare()
    q = A.adauga([_p(bara(L), f"bara{L}") for L in (100, 30, 90, 60)])
    e = lambda x, u, z: _cauta(A, x, "cerc", np.array([u, 0, z]), 4.0)
    A.potriveste(A.propune(e(q[1], 0, 0), e(q[0], 0, 10)))
    A.potriveste(A.propune(e(q[3], 0, 0), e(q[0], 100, 10)))
    A.potriveste(A.propune(e(q[2], 0, 0), e(q[1], 30, 10)))
    A.potriveste(A.propune(e(q[2], 90, 0), e(q[3], 60, 10)))
    n = A.libere()
    ok("mecanism inchis: patru articulatii, o singura miscare", not A.rele() and [n[x["id"]] for x in q] == [0, 1, 1, 1], f"{A.rele()} {n}")
    loc = lambda S, x, u: S.T[x["id"]][:3, :3] @ [u, 0, 0.0] + S.T[x["id"]][:3, 3]
    S = A.trage_incepe(q[1]["id"])
    v0, bune, t0 = [], 0, time.perf_counter()
    for k in range(48):                          # manivela, dusa cu mouse-ul o tura intreaga
        c = loc(S, q[1], 30)
        a = math.atan2(c[1], c[0]) + math.radians(7.5)
        bune += S.trage(q[1]["id"], c, np.array([30 * math.cos(a), 30 * math.sin(a), c[2]]))
        v0.append(math.degrees(a))
    t = (time.perf_counter() - t0) / 48
    B, C = loc(S, q[1], 30), loc(S, q[3], 60)
    ok("  manivela face tura intreaga, celelalte o urmeaza", bune == 48 and abs(np.linalg.norm(B[:2] - C[:2]) - 90) < 0.02 and
       abs(np.linalg.norm(C[:2] - [100, 0]) - 60) < 0.02, f"{bune} {np.linalg.norm(B - C)}")
    ok("  o miscare de mouse, sub 40 ms", t < 0.04, f"{t * 1000:.0f} ms")


def _feluri():
    """Fiecare fel de potrivire, masurat pe formele mutate, din pozitii intamplatoare."""
    A = Asamblare()
    x, y = A.adauga([_p(placa(), "placa"), _p(bolt(), "bolt")])
    rng = np.random.default_rng(5)
    Z = {"tip": "axa", "op": 2, "el": 0, "la": ""}
    sus, fata, axa, cap = _fata(x, 2, "sfarsit"), _fata(x, 2, 0), _cap(y, Z), _fata(y, 4, "sfarsit")
    muchie = _cauta(A, x, "muchie", np.array([110, 5, 20.0]))
    varf = _cauta(A, x, "punct", np.array([10, 5, 20.0]))
    cerc = _cauta(A, y, "cerc", np.array([0, 0, 38.0]), 7.0)

    def pune(a, b, fel, **d):
        Q = np.eye(4)
        q = np.linalg.qr(rng.normal(size=(3, 3)))[0]
        Q[:3, :3], Q[:3, 3] = q * np.sign(np.linalg.det(q)), rng.normal(size=3) * 150
        A.inst(y["id"])["T"] = Q
        A.potriviri = []
        p = dict(A.propune(a, b, fel), **d)
        leg = A._leg([p])
        S = A._sistem(leg, {y["id"]: 0, x["id"]: 1})
        der = _derivate(leg, S)
        if der > 1e-5:
            ok(f"derivatele potrivirii {fel}", False, str(der))
        A.potriveste(p)
        T = A.inst(y["id"])["T"]
        return T[:3, 2], T[:3, 3]                # directia si capatul de jos ale axei boltului
    d, o = pune(axa, sus, "tangent")
    ok("tangent: boltul culcat pe placa", abs(d[2]) < 1e-4 and abs(abs(o[2] - 20) - 4.5) < 0.01, f"{d} {o}")
    d, o = pune(cap, sus, "distanta", val=12.0, sens=-1)
    ok("distanta intre suprafete", np.allclose(d, [0, 0, -1], atol=1e-4) and abs((o + 38 * d)[2] - 32) < 0.01, f"{d} {o}")
    d, o = pune(cap, sus, "distanta", val=-12.0, sens=-1)
    ok("  negativa: de partea cealalta", abs((o + 38 * d)[2] - 8) < 0.01)
    d, o = pune(cap, fata, "unghi", val=30.0)
    ok("unghi de 30 de grade", abs(float(d @ [0, -1, 0]) - math.cos(math.radians(30))) < 1e-4, str(d))
    d, o = pune(axa, fata, "unghi", val=30.0, sens=1)
    ok("  intre axa si suprafata", abs(float(d @ [0, -1, 0]) - 0.5) < 1e-4, str(d))
    d, o = pune(axa, muchie, "paralel")
    ok("paralel cu o muchie", abs(abs(d[0]) - 1) < 1e-6, str(d))
    d, o = pune(axa, sus, "paralel")
    ok("  axa paralela cu suprafata", abs(d[2]) < 1e-4)
    d, o = pune(axa, sus, "perpendicular")
    ok("perpendicular pe suprafata", abs(abs(d[2]) - 1) < 1e-6)
    d, o = pune(axa, muchie, "distanta", val=25.0)
    ok("distanta dintre axa si muchie", abs(abs(d[0]) - 1) < 1e-6 and abs(np.hypot(o[1] - 5, o[2] - 20) - 25) < 0.01, f"{d} {o}")
    d, o = pune(cerc, varf, "coincident")
    ok("centrul cercului in varf", np.allclose(o + 38 * d, [10, 5, 20], atol=0.01), str(o + 38 * d))
    d, o = pune(cerc, varf, "distanta", val=40.0)
    ok("  la distanta de varf", abs(np.linalg.norm(o + 38 * d - [10, 5, 20]) - 40) < 0.01)
    d, o = pune(varf, axa, "distanta", val=9.0)
    v = np.array([10, 5, 20.0]) - o
    ok("distanta de la varf la axa", abs(np.linalg.norm(v - d * (v @ d)) - 9) < 0.01)
    d, o = pune(axa, varf, "coincident")
    ok("varful pe axa", np.linalg.norm(np.cross(np.array([10, 5, 20.0]) - o, d)) < 0.01)
    M0 = A.inst(y["id"])["T"].copy()
    A.potriviri = []
    A.potriveste(A.propune(cap, sus, "blocat"))
    ok("blocat: ramane cum este, fara miscari libere", np.allclose(A.inst(y["id"])["T"], M0, atol=1e-6) and A.libere()[y["id"]] == 0)
    A.fixeaza(x["id"], False)
    S = A.trage_incepe(x["id"])
    S.trage(x["id"], np.zeros(3), rot=[0, 0, 0.4])
    a, b = S.T[x["id"]], S.T[y["id"]]
    ok("  rotita impreuna cu cealalta", abs(potriviri.math.atan2(a[1, 0], a[0, 0]) - 0.4) < 0.01 and np.allclose(np.linalg.inv(a) @ b, M0, atol=0.01), str(a.round(3).tolist()))


def _actualizare(dt):
    """Piesa modificata pe disc: gaura mutata, potrivirea o urmeaza; apoi gaura stearsa."""
    f, g = os.path.join(dt, "bara.m3d"), os.path.join(dt, "bolt.m3d")
    bara(60).salveaza(f)
    bolt().salveaza(g)
    A = Asamblare()
    x, y = A.adauga([Piesa.citeste(f), Piesa.citeste(g)])
    A.potriveste(A.propune(_cauta(A, y, "cerc", np.array([0, 0, 30.0]), 7.0), _cauta(A, x, "cerc", np.array([60, 0, 10.0]), 4.0)))
    ok("nimic schimbat pe disc", not A.schimbate())
    bara(75).salveaza(f)
    ok("piesa schimbata pe disc se vede", list(A.schimbate().values()) == [f])
    noi, erori = A.actualizeaza()
    ok("Actualizeaza: boltul urmeaza gaura", noi == ["bara"] and not erori and not A.rele() and np.allclose(A.inst(y["id"])["T"][:2, 3], [75, 0], atol=0.01),
       f"{noi} {erori} {A.rele()} {A.inst(y['id'])['T'][:3, 3]}")
    d = bara(75)
    d.sterge([o for o in d.ops if o["tip"] == "gol"][1]["id"])
    d.salveaza(f)
    A.actualizeaza()
    r = A.rele()
    ok("gaura stearsa din piesa: potrivirea spune de ce", len(r) == 1 and "nu mai exista" in next(iter(r.values())), str(r))
    A.anuleaza()
    ok("  anulat", not A.rele())
    A.sterge(x["id"])
    ok("piesa stearsa ia potrivirile cu ea", not A.potriviri and len(A.piese) == 1)
    s = os.path.join(dt, "ans.step")
    solid.scrie_step(A.forme(), s)
    aprox("STEP: volumul", solid.citeste_step_volum(s), sum(solid.volum(q) for q in A.forme()), 1.0)


def fereastra(dt, cap):
    from PySide6 import QtCore
    from PySide6.QtTest import QTest
    from .fereastra_ans import FereastraAnsamblu
    Qt = QtCore.Qt
    r = Robot(dt, cap)
    w = r.w
    fis = {}
    for n, d in (("placa", placa()), ("bolt", bolt()), ("bara", bara(60))):
        fis[n] = os.path.join(dt, n + ".m3d")
        d.salveaza(fis[n])
    f = FereastraAnsamblu(w, w.setari)
    try:
        ok("Ansamblu: butonul se poate apasa si fara nicio piesa", w.a_ans.isEnabled() and not w.a_mon.isEnabled())
        f.setAttribute(Qt.WA_ShowWithoutActivating)
        f.move(-6000, 0)
        f.raise_ = f.activateWindow = lambda: None           # sa nu ia locul ferestrei in care lucreaza utilizatorul
        f.show()
        QTest.qWait(200)
        w.f_ans = f
        w.a_ans.trigger()
        ok("  o singura fereastra Ansamblu", w.f_ans is f)
        r.w = f
        r.app.setActiveWindow(f)
        clic, misca, pixel, poza, A = r.clic, r.misca, r.pixel, r.poza, f.ans
        ok("gol: se spune ce este de facut", "Adauga piese" in f.st_text.text() and not f.a_potr.isEnabled())
        f.primeste([fis["placa"], fis["bolt"], fis["bolt"]])
        QTest.qWait(50)
        x, b1, b2 = A.instante
        rad = f.arbore.topLevelItem(0)
        ok("trei piese in arbore si in vedere", rad.childCount() == 3 and "(fixata)" in rad.child(0).text(0) and "6 miscari" in rad.child(1).text(0) and
           len(f.v.corpuri) == 3, rad.child(1).text(0))
        poza("90_ansamblu_piese")
        f.a_potr.trigger()
        p = f.p
        ok("Potrivire: cere un element", f.cmd["pas"] == "a" and p.isVisible() and not p.b_ok.isEnabled())
        T = b1["T"]
        q = T[:3, 3] + [7, 0, 38]                # marginea capului de bolt
        misca(pixel(q))
        ok("cercul de sub cursor se vede", (f.v._cheie_sub or ("",))[0] == "el", str(f.v._cheie_sub))
        cb = _cauta(A, b1, "cerc", np.array([0, 0, 30.0]), 7.0)
        cp = _cauta(A, x, "cerc", np.array([190, 25, 20.0]), 7.0)
        f.v.priveste("fata")
        f.v.incadreaza()
        clic(tuple(T[:3, 3] + [0, -7, 30]))      # cercul de sub cap, vazut din fata
        ok("elementul de pe piesa care vine", f.cmd["a"] and f.cmd["a"]["i"] == b1["id"] and f.cmd["pas"] == "b", str(f.cmd["a"]))
        f.cmd["a"] = cb
        f.v.priveste("izo")
        f._arata()
        poza("91_potrivire_locul")
        clic((190 - 7 / math.sqrt(2), 25 - 7 / math.sqrt(2), 20))
        ok("insertie facuta singura din doua cercuri", f.cmd["id"] and A.potriviri[0]["fel"] == "insertie" and A.potriviri[0]["b"]["ref"] == cp["ref"] and
           np.allclose(A.inst(b1["id"])["T"][:3, 3], [190, 25, -10], atol=0.01), f"{A.potriviri} {p.mesaj.text()}")
        ok("  vederea a mutat piesa", np.allclose(f.v.corpuri[b1["id"], 0]["T"], A.inst(b1["id"])["T"]) and "asezata" not in p.mesaj.text().split("\n")[0], p.mesaj.text())
        ok("  numai felurile care se potrivesc", p.feluri["concentric"].isEnabled() and not p.feluri["tangent"].isEnabled() and not p.val.isHidden())
        poza("92_insertie")
        p.b_int.click()
        ok("Intoarce", np.allclose(A.inst(b1["id"])["T"][:3, 2], [0, 0, -1], atol=1e-6))
        p.b_int.click()
        r.scrie(p.val, "3")
        QTest.qWait(200)
        aprox("departarea scrisa", A.inst(b1["id"])["T"][2, 3], -7, 0.01)
        p.feluri["concentric"].click()
        ok("alt fel, pe aceleasi elemente", A.potriviri[0]["fel"] == "concentric" and A.potriviri[0]["nume"] == "Concentric 1" and p.val.isHidden())
        p.feluri["insertie"].click()
        QTest.keyClick(p, Qt.Key_Return)
        QTest.qWait(50)
        n = len(A._undo)
        ok("Enter = gata; un singur pas de anulat", f.cmd is None and f.panou.isHidden() and n == 2 and len(A.potriviri) == 1, str(n))
        t = f.arbore.topLevelItem(1).child(0).text(0)
        ok("  in arbore", t.startswith("Insertie 1") and "bolt:1 - placa:1" in t and "1 miscare" in f.arbore.topLevelItem(0).child(1).text(0), t)
        poza("93_ansamblu_montat")
        # ---- alt fel porneste de unde era piesa, nu de unde a dus-o primul
        T0 = b2["T"].copy()
        f.potriveste()
        f.cmd.update(a=_cauta(A, b2, "cerc", np.array([0, 0, 30.0]), 7.0), b=_cauta(A, x, "cerc", np.array([30, 85, 20.0]), 5.0), pas=None)
        f._incearca()
        f._arata()
        p.feluri["paralel"].click()
        ok("alt fel: piesa porneste de unde era", A.potriviri[-1]["fel"] == "paralel" and np.allclose(A.inst(b2["id"])["T"], T0, atol=1e-6), str(A.inst(b2["id"])["T"]))
        p.feluri["distanta"].click()
        ok("  distanta propusa este cea de la inceput", p.val.valoare() > 10 and np.allclose(A.inst(b2["id"])["T"], T0, atol=0.02), str(p.val.valoare()))
        f._renunta()
        x, b1, b2 = A.instante
        ok("  Renunta", len(A.potriviri) == 1 and np.allclose(A.inst(b2["id"])["T"], T0))
        # ---- Renunta si Esc
        f.potriveste("coincident")
        f.cmd["a"] = _fata(b2, 4, "start")
        f.cmd["pas"] = "b"
        f._arata()
        ok("felul cerut din meniu", p.feluri["coincident"].isChecked() and f._tipuri() == {"fata", "muchie", "axa", "punct", "cerc"}, str(f._tipuri()))
        T0 = b2["T"].copy()
        clic((60, 80, 20))
        ok("suprafetele se lipesc", len(A.potriviri) == 2 and abs(A.inst(b2["id"])["T"][2, 3] + 10) < 0.01, f"{A.inst(b2['id'])['T']} {p.mesaj.text()}")
        QTest.keyClick(p, Qt.Key_Escape)
        QTest.qWait(30)
        ok("Esc: potrivirea in lucru se renunta", not f.cmd and len(A.potriviri) == 1 and np.allclose(A.inst(b2["id"])["T"], T0))
        # ---- contradictie: ramane de ales alt fel
        f.potriveste()
        f.cmd.update(a=_fata(b1, 4, "sfarsit"), pas="b")
        f._arata()
        clic((60, 80, 20))
        ok("potrivire imposibila: se spune, OK oprit", f.cmd["rau"] and not p.b_ok.isEnabled() and len(A.potriviri) == 1 and "celelalte" in p.mesaj.text(), p.mesaj.text())
        p.feluri["paralel"].click()
        ok("  alt fel merge", not f.cmd["rau"] and A.potriviri[-1]["fel"] == "paralel", p.mesaj.text())
        f._renunta()
        # ---- cu mouse-ul: la nivel, apoi intoarsa; lipita, se atinge unde s-a dat clic
        x, b1, b2 = A.instante
        T0 = b2["T"].copy()
        f.potriveste()
        for q, z in ((b2["T"][:3, 3] + [0, 0, 38], 15), (np.array([60.0, 80, 20]), 30)):
            f.v.camera.focal_point, f.v.camera.position = tuple(q), tuple(q + [300, -300, 300])
            f.v.camera.parallel_scale = z
            f.v.renderer.ResetCameraClippingRange()
            f.v.randeaza()
            clic(tuple(q))
        T = A.inst(b2["id"])["T"]
        ok("clic sus si sus: la nivel, boltul nu se intoarce", f.cmd["p"] and abs(T[2, 3] + 18) < 0.01 and np.allclose(T[:2, 3], T0[:2, 3], atol=0.01) and
           "la nivel" in p.mesaj.text(), f"{T} {p.mesaj.text()}")
        p.b_int.click()
        T = A.inst(b2["id"])["T"]
        ok("  Intoarce: lipite, unde s-a dat clic", abs(T[2, 3] - 58) < 0.01 and np.allclose(T[:2, 3], [60, 80], atol=1.5) and "lipite" in p.mesaj.text(), f"{T} {p.mesaj.text()}")
        # insertia de la b1 nu mai lasa capul in jos: se pune singur celalalt sens
        f._renunta()
        x, b1, b2 = A.instante
        f.potriveste("paralel")
        f.cmd.update(a=_fata(b1, 4, "sfarsit"), b=_fata(x, 2, "start"), pas=None)
        q = dict(A.propune(f.cmd["a"], f.cmd["b"], "paralel"), sens=1)
        f._sau_intors(q, True, lambda z: f.cmd.update(p=z) or A.incearca(z))
        ok("sensul propus nu se poate: se incearca celalalt", f.cmd["p"]["sens"] == -1)
        f._renunta()
        # ---- mouse-ul: Muta
        f.a_muta.trigger()
        f.v.priveste("sus")
        f.v.incadreaza()
        T0 = A.inst(b2["id"])["T"].copy()

        def trage(a, b):
            q0, q1 = pixel(a), pixel(b)
            QTest.mousePress(f.v, Qt.LeftButton, Qt.NoModifier, q0)
            for k in (0.3, 0.6, 1.0):
                misca(QtCore.QPoint(round(q0.x() + (q1.x() - q0.x()) * k), round(q0.y() + (q1.y() - q0.y()) * k)), Qt.LeftButton)
            QTest.mouseRelease(f.v, Qt.LeftButton, Qt.NoModifier, q1)
            QTest.qWait(30)
        c = T0[:3, 3] + [0, 0, 38]
        trage(tuple(c), tuple(c + [-60, 30, 0]))
        d = A.inst(b2["id"])["T"][:3, 3] - T0[:3, 3]
        ok("Muta: piesa merge dupa mouse, fara sa se roteasca", np.allclose(d, [-60, 30, 0], atol=0.6) and np.allclose(A.inst(b2["id"])["T"][:3, :3], T0[:3, :3], atol=0.02), str(d))
        T1 = A.inst(b1["id"])["T"].copy()
        trage((190, 25, 28), (150, 60, 28))
        ok("  cea potrivita ramane la locul ei", np.allclose(A.inst(b1["id"])["T"][:3, 3], T1[:3, 3], atol=0.02) and not A.rele())
        cam = np.array(f.v.renderer.GetActiveCamera().GetPosition())
        trage((60, 80, 20), (90, 90, 20))
        ok("  piesa fixata: se roteste vederea", not np.allclose(cam, f.v.renderer.GetActiveCamera().GetPosition()) and np.allclose(A.inst(x["id"])["T"], np.eye(4)))
        f.a_rot.trigger()
        f.v.priveste("sus")
        f.v.incadreaza()
        c = A.inst(b2["id"])["T"][:3, 3] + [0, 0, 38]
        trage(tuple(c), tuple(c + [20, 0, 0]))
        ok("Roteste", f.mod == "roteste" and np.linalg.norm(A.inst(b2["id"])["T"][:3, :3] - T0[:3, :3]) > 0.05)
        QTest.keyClick(f, Qt.Key_Escape)
        ok("  Esc iese", f.mod is None and f.v.prinde is None)
        # ---- fixeaza, inca una, ascunde, salveaza, deschide
        f.pune_ales(b2["id"])
        f.a_fix.trigger()
        ok("Fixeaza", A.inst(b2["id"])["fixa"] and A.libere()[b2["id"]] == 0)
        f.a_copie.trigger()
        ok("Inca una", len(A.instante) == 4 and A.instante[-1]["nume"] == "bolt:3" and len(A.piese) == 2 and f._oid() == A.instante[-1]["id"])
        f.arbore.topLevelItem(0).child(3).setCheckState(0, Qt.Unchecked)
        QTest.qWait(50)
        ok("piesa ascunsa", len(f.v.corpuri) == 3)
        s = os.path.join(dt, "montaj.m3a")
        ok("salvat", f._scrie(s) and "montaj" in f.windowTitle() and not f.windowTitle().startswith("*"))
        bolt2 = bolt()
        bolt2.modifica([o for o in bolt2.ops if o["tip"] == "extrude"][1]["id"], dist=12.0)
        bolt2.salveaza(fis["bolt"])
        w.deschide(s)
        ok("deschis din fereastra principala; se spune ce s-a schimbat", f.ans is not A and len(f.ans.instante) == 4 and "bolt" in f.st_text.text() and
           "Actualizeaza" in f.st_text.text(), f.st_text.text())
        f.a_act.trigger()
        ok("Actualizeaza", "bolt" in f.st_text.text() and not f.ans.rele() and abs(solid.cutie(f.ans.piesa(b1["id"]).corpuri[0]["forma"])[1][2] - 42) < 0.05,
           f"{f.st_text.text()} {f.ans.rele()} {solid.cutie(f.ans.piesa(b1['id']).corpuri[0]['forma'])}")
        f.v.priveste("izo")
        f.modifica(f.ans.potriviri[0]["id"])
        ok("dublu-clic pe potrivire o redeschide", f.cmd and f.cmd["id"] == f.ans.potriviri[0]["id"] and p.val.valoare() == f.ans.potriviri[0]["val"])
        poza("94_modifica_potrivirea")
        f._gata()
        f.modifica(b1["id"])
        ok("dublu-clic pe piesa o deschide in program", w.doc.cale and os.path.basename(w.doc.cale) == "bolt.m3d")
        f.pune_ales(b1["id"])
        f.ans.potriviri and f.ans.sterge(f.ans.potriviri[0]["id"])
        f.reface()
        ok("stergere", not f.ans.potriviri and f.arbore.topLevelItemCount() == 1)
    finally:
        f.ans.modificat = w.doc.modificat = False
        f.close()
        w.close()
