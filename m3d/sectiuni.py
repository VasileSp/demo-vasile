"""Sectiunile si detaliile desenului tehnic (fara Qt).

Un traseu de sectionare = puncte puse intr-o vedere (`traseu`): in trepte (treptele le pune programul, pe langa gauri) sau cu bucati
oblice, care se rotesc in planul vederii. Sectiunea se vede din directia uneia din vederile obisnuite (`t`) si ii tine locul, sau
sta pe o vedere noua. Coordonatele ei sunt ale vederii t; la bucatile oblice, distantele se masoara pe traseu.
Un detaliu = ce este intr-un cerc dintr-o vedere, desenat la alta scara (in DXF: marit, cu dimlfac la cote).
Datele stau in `Document.fise[corp]`, punctele ca la cote (`adaosuri.punct`):
  "sectiuni"  [{"id", "v": vederea cu traseul, "p": [punct...], "obl": cu bucati oblice, "sep": pe vedere noua, "loc", "f"}]
  "detalii"   [{"id", "v": vederea, "c": centrul, "r": raza, "s": scara sau None, "loc", "f"}]
Vederile noi au numele "s:id" si "d:id". `Noi` este o parte din `desen_tehnic._Plansa`."""
import math
from types import SimpleNamespace as NS

import numpy as np
import shapely
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools_WireExplorer
from OCP.GeomAbs import GeomAbs_SurfaceType
from OCP.gp import gp_Pnt, gp_Vec
from OCP.TopAbs import TopAbs_Orientation, TopAbs_ShapeEnum
from OCP.TopoDS import TopoDS

from . import adaosuri, solid
from .solid import EroareSolid, List_TopoDS_Shape

LITERE = "ABCDEFGHJKLMNPRSTUVWXYZ"
SCARI_DETALIU = (100, 50, 20, 10, 5, 2, 1, 1 / 2, 1 / 5, 1 / 10, 1 / 20)
TOL = 1e-4


# ============================================================ traseul
def _iesire(p, u, lo, hi):
    """Cat se merge din p, pe directia u, pana la marginea dreptunghiului."""
    t = [((hi if x > 0 else lo)[i] - p[i]) / x for i, x in enumerate(u) if abs(x) > 1e-9]
    return max(min(t), 0.0)


def _sectiune(k, t, i, P):
    """P = [(u, w)]: u pe axa i a vederii t (crescator), w spre privitor."""
    Q = [np.array(P[0], float)]
    for a, b in zip(P[1:], [*P[2:], None]):
        if b is not None:                        # punctele de pe aceeasi dreapta nu fac bucati noi
            x, y = np.subtract(a, Q[-1]), np.subtract(b, a)
            if abs(x[0] * y[1] - x[1] * y[0]) < 1e-9 * max(np.hypot(*x) * np.hypot(*y), 1e-9) and x @ y >= 0:
                continue
        if np.hypot(*np.subtract(a, Q[-1])) > TOL:
            Q.append(np.array(a, float))
    seg = []                                     # bucatile: inceputul, directia, lungimea, unde incepe pe desen
    for a, b in zip(Q, Q[1:]):
        L = float(np.hypot(*(b - a)))
        if b[0] - a[0] > TOL:
            seg.append(NS(p=a, d=(b - a) / L, L=L, s=0.0))
    cot = next((x.p for x in seg[1:]), None)
    if cot is not None:                          # primul cot ramane la locul lui: la piesele rotunde, centrul
        seg[0].s = float(cot[0]) - seg[0].L
    else:
        seg[0].s = float(seg[0].p[0])
    for a, b in zip(seg, seg[1:]):
        b.s = a.s + a.L
    ort = all(abs(x.d[1]) < 1e-9 for x in seg)
    if ort:
        for x in seg:
            x.s = float(x.p[0])
    return NS(v=k, t=t, i=i, P=Q, seg=seg, ort=ort, drum=[(float(x.p[0]), float(x.p[0] + x.L), float(x.p[1])) for x in seg] if ort else None,
              cheie=(k, t, *(round(float(c), 5) for q in Q for c in q)), id=None, lit="A", nume=t)


def rand(urme, s, cap, k):
    """Al catelea traseu de pe vedere este s dintre cele cu capatul in acelasi loc: al doilea iese mai in afara, sa nu se
    suprapuna literele."""
    n = 0
    for x in urme:
        if x is s:
            break
        n += x.t == s.t and x.ort and s.ort and abs(x.P[cap][1] - s.P[cap][1]) < 8 * k
    return n


def axele(s):
    """(directia traseului, spre privitor, inaltimea), in 3D."""
    from .desen_tehnic import VEDERI
    v = VEDERI[s.t]
    return (v.x, v.n, v.y) if s.i == 0 else (v.y, v.n, v.x)


def automata(d):
    """Sectiunea aleasa de program (`Desen.drum`), sau None."""
    from .desen_tehnic import VEDERI
    dr = d.drum()
    if dr is None:
        return None
    v = VEDERI[d.V]
    if abs(v.x @ VEDERI[d.T].n) < 1e-9:
        return _sectiune(d.T, d.V, 0, [q for a, b, w in dr for q in ((a, w), (b, w))])
    a, b = sorted((float(d.lim[0] @ v.y), float(d.lim[1] @ v.y)))
    return _sectiune(d.T, d.V, 1, [(a - 10, dr[0][2]), (b + 10, dr[0][2])])


def traseu(d, k, pct, oblic=False):
    """Traseul prin punctele pct (in coordonatele vederii k), dus pana dincolo de piesa."""
    from .desen_tehnic import VEDERI
    v = VEDERI[k]
    X = [v.x * float(q[0]) + v.y * float(q[1]) for q in pct]
    if len(X) < 2 or np.linalg.norm(X[-1] - X[0]) < TOL:
        raise EroareSolid("Traseul are nevoie de cel putin doua puncte diferite.")
    t, i = max(((t, i) for t in ("fata", "sus", "stanga") if t != k for i, e in enumerate((VEDERI[t].x, VEDERI[t].y)) if abs(e @ v.n) < 1e-9),
               key=lambda q: round(abs(float((X[-1] - X[0]) @ (VEDERI[q[0]].x, VEDERI[q[0]].y)[q[1]])), 6))
    e, n = (VEDERI[t].x, VEDERI[t].y)[i], VEDERI[t].n
    U = [np.array([x @ e, x @ n]) for x in X]
    if U[-1][0] < U[0][0]:
        U = U[::-1]
    P = [U[0]]
    for b in U[1:]:
        a, b = P[-1], b.copy()
        for j in (0, 1):
            if abs(b[j] - a[j]) < 1e-3:
                b[j] = a[j]
        if b[0] < a[0]:
            raise EroareSolid("Traseul se intoarce: puneti punctele in ordine, de la un capat la altul.")
        if not oblic and b[0] > a[0] and b[1] != a[1]:
            u = _treapta(d, v, e, n, a, b)
            P += [np.array([u, a[1]]), np.array([u, b[1]])]
        P.append(b)
    lo, hi = (np.array([f(float(d.lim[0] @ z), float(d.lim[1] @ z)) for z in (e, n)]) for f in (min, max))
    for cap, vecin, semn in ((0, 1, -1.0), (-1, -2, 1.0)):       # capetele: pana dincolo de piesa
        w = P[cap] - P[vecin]
        if abs(w[0]) < TOL:                      # incepe cu o treapta
            w = np.array([semn, 0.0])
        w = w / np.hypot(*w)
        q = P[cap] + w * _iesire(P[cap], w, lo - 10, hi + 10)
        P.insert(0, q) if cap == 0 else P.append(q)
    s = _sectiune(k, t, i, P)
    cutie = shapely.box(*(lo + 1e-3), *(hi - 1e-3))
    if not any(shapely.LineString([x.p, x.p + x.d * x.L]).intersects(cutie) for x in s.seg):
        raise EroareSolid("Traseul nu trece prin piesa.")
    return s


def _treapta(d, v, e, n, a, b):
    """Unde coboara traseul de la a la b, fara sa taie alta gaura, daca se poate."""
    zone = []
    for f in d.f:
        if f.fel == "gol" and abs(f.d @ v.n) > 1 - 1e-7:
            zone.append(shapely.Polygon(np.column_stack([f.pts @ e, f.pts @ n])).buffer(0))
    best = (-1.0, (a[0] + b[0]) / 2)
    for t in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8):
        u = a[0] + t * (b[0] - a[0])
        ln = shapely.LineString([(u, a[1]), (u, b[1])])
        x = min((z.distance(ln) for z in zone), default=1e9)
        if x > 1.0:
            return u
        if x > best[0]:
            best = x, u
    return best[1]


# ============================================================ taierea
def _prisma(P, e, n, h, lim):
    """Corpul cu baza P = [(pe e, pe n)], pe toata inaltimea piesei."""
    a, b = sorted((float(lim[0] @ h), float(lim[1] @ h)))
    m = BRepBuilderAPI_MakePolygon()
    for u, w in P:
        m.Add(gp_Pnt(*(float(c) for c in e * u + n * w + h * (a - 10))))
    m.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(m.Wire()).Face(), gp_Vec(*(float(c) for c in h * (b - a + 20)))).Shape()


def _taiate(forme, facut, unealta, v, i, bucati):
    """facut = operatia booleana. -> (formele ramase, [suprafetele taiate ale fiecarui corp])."""
    ramase, taiate = [], []
    for f in forme:
        c = facut()
        for pune, forma in ((c.SetArguments, f), (c.SetTools, unealta)):
            ls = List_TopoDS_Shape()
            ls.Append(forma)
            pune(ls)
        c.SetRunParallel(True)
        c.Build()
        if not c.IsDone():
            raise EroareSolid("Sectiunea nu a putut fi facuta.")
        s = c.Shape()
        if not any(True for _ in solid._exploreaza(s, TopAbs_ShapeEnum.TopAbs_SOLID)):
            taiate.append([])
            continue
        ramase.append(s)
        taiate.append([x for fa in solid._exploreaza(s, TopAbs_ShapeEnum.TopAbs_FACE) for x in _fata_taiata(TopoDS.Face(fa), v, i, bucati)])
    return ramase, taiate


def _fata_taiata(f, v, i, bucati):
    a = BRepAdaptor_Surface(f)
    if a.GetType() != GeomAbs_SurfaceType.GeomAbs_Plane:
        return
    ax = a.Plane().Position()
    n, p = ax.Direction(), ax.Location()
    if abs(n.X() * v.n[0] + n.Y() * v.n[1] + n.Z() * v.n[2]) < 1 - 1e-9:
        return
    w = p.X() * v.n[0] + p.Y() * v.n[1] + p.Z() * v.n[2]
    if not any(abs(w - d[2]) < 1e-6 for d in bucati):
        return
    out = []
    for wr in solid._exploreaza(f, TopAbs_ShapeEnum.TopAbs_WIRE):
        ex, P = BRepTools_WireExplorer(TopoDS.Wire(wr), f), []
        while ex.More():
            e = ex.Current()
            q = solid._linie(e, 0.01)
            P.append(q[::-1] if e.Orientation() == TopAbs_Orientation.TopAbs_REVERSED else q)
            ex.Next()
        if P:
            P = np.vstack(P)
            out.append(np.column_stack([P @ v.x, P @ v.y]))
    m = np.vstack(out).mean(axis=0)[i]
    if any(abs(w - d[2]) < 1e-6 and d[0] - 1e-6 <= m <= d[1] + 1e-6 for d in bucati):
        yield out


def _fara_margini(vaz, i, U):
    """Muchiile facute de cotiturile traseului nu se deseneaza."""
    return [e for e in vaz if not (e[0] == "L" and abs(e[1][i] - e[2][i]) < 1e-6 and any(abs(e[1][i] - u) < 1e-4 for u in U))]


def taie(d, s):
    """-> (liniile vazute, suprafetele taiate ale fiecarui corp), in coordonatele sectiunii."""
    from .desen_tehnic import VEDERI, vedere
    v = VEDERI[s.t]
    e, n, h = axele(s)
    if s.ort:                                    # se scoate partea dinspre privitor
        sus = max(float(q @ n) for q in d.lim) + 1e3
        P = [q for a, b, w in s.drum for q in ((a, w), (b, w))]
        unealta = _prisma([*P, (P[-1][0], sus), (P[0][0], sus)], e, n, h, d.lim)
        ramase, hasuri = _taiate(d.forme, BRepAlgoAPI_Cut, unealta, v, s.i, s.drum)
        vaz = vedere(ramase, v, False)[0] if ramase else []
        return _fara_margini(vaz, s.i, [x[1] for x in s.drum[:-1]]), hasuri
    vaz, hasuri, mare = [], [[] for _ in d.forme], float(np.linalg.norm(d.lim[1] - d.lim[0])) + 100
    for j, x in enumerate(s.seg):                # fiecare bucata: ce este in spatele ei, privit drept pe ea, apoi puse cap la cap
        E, N = e * x.d[0] + n * x.d[1], n * x.d[0] - e * x.d[1]
        w = NS(n=N, x=E, y=v.y) if s.i == 0 else NS(n=N, x=v.x, y=E)
        a, b, c = float(x.p @ x.d), float(x.p @ x.d) + x.L, float(x.p @ (-x.d[1], x.d[0]))
        a1, b1 = a - (mare if j == 0 else 0), b + (mare if j == len(s.seg) - 1 else 0)
        unealta = _prisma([(a1, c), (b1, c), (b1, c - 2 * mare), (a1, c - 2 * mare)], E, N, h, d.lim)
        ramase, ta = _taiate(d.forme, BRepAlgoAPI_Common, unealta, w, s.i, [(a1, b1, c)])
        if not ramase:
            continue
        muta = np.eye(2)[s.i] * (x.s - a)
        els = _fara_margini(vedere(ramase, w, False)[0], s.i, [u for u, mg in ((a, j > 0), (b, j < len(s.seg) - 1)) if mg])
        vaz += [("L", q[1] + muta, q[2] + muta) if q[0] == "L" else ("A", q[1] + muta, *q[2:]) if q[0] == "A" else ("P", q[1] + muta) for q in els]
        for l, fete in zip(hasuri, ta):
            l += [[P + muta for P in bucle] for bucle in fete]
    return vaz, hasuri


def axe(d, s):
    """Axele gaurilor si ale corpurilor de rotatie din planul sectiunii: [(capetele, forma)]."""
    e, n, h = axele(s)
    out = []
    for f in d.f:
        P = d.capete_axa(f)
        if P is None:
            continue
        if s.ort and f.fel == "rev":
            if abs(f.d @ n) < 1e-7:
                out.append((_pereche(s, P @ e, P @ h), f))
            continue
        Q = np.column_stack([P @ e, P @ n])
        for x in s.seg:
            r = Q - x.p
            u = r @ x.d
            if np.abs(r @ (-x.d[1], x.d[0])).max() < 1e-3 and -1e-6 <= u[0] <= x.L + 1e-6:
                out.append((_pereche(s, u + x.s, P @ h), f))
                break
    return out


def _pereche(s, u, h):
    return np.column_stack([u, h] if s.i == 0 else [h, u])


# ============================================================ detaliul
def decupeaza(els, c, r):
    """Ce ramane din linii in cercul (c, r)."""
    out = []
    for e in els:
        if e[0] == "L":
            t = _in_cerc(e[1], e[2], c, r)
            if t and (t[1] - t[0]) * np.hypot(*(e[2] - e[1])) > 1e-5:
                out.append(("L", e[1] + (e[2] - e[1]) * t[0], e[1] + (e[2] - e[1]) * t[1]))
        elif e[0] == "A":
            D = float(np.hypot(*(c - e[1])))
            if D + e[2] <= r:
                out.append(e)
            elif abs(D - e[2]) < r and D > 1e-9:
                m = math.degrees(math.atan2(*(c - e[1])[::-1]))
                g = math.degrees(math.acos(min(max((D * D + e[2] ** 2 - r * r) / (2 * D * e[2]), -1), 1)))
                for q in (-720, -360, 0, 360, 720):
                    a, b = max(e[3], m - g + q), min(e[4], m + g + q)
                    if b - a > 1e-6:
                        out.append(("A", e[1], e[2], a, b))
        else:
            sir = []
            for a, b in zip(e[1], e[1][1:]):
                t = _in_cerc(a, b, c, r)
                if t is None or t[1] - t[0] < 1e-9:
                    continue
                p, q = a + (b - a) * t[0], a + (b - a) * t[1]
                if sir and np.hypot(*(sir[-1][-1] - p)) < 1e-9:
                    sir[-1].append(q)
                else:
                    sir.append([p, q])
            out += [("P", np.array(x)) for x in sir]
    return out


def _in_cerc(a, b, c, r):
    u, w = b - a, a - c
    A, B, C = float(u @ u), float(u @ w), float(w @ w) - r * r
    D = B * B - A * C
    if A < 1e-18 or D <= 0:
        return None
    t0, t1 = max((-B - math.sqrt(D)) / A, 0.0), min((-B + math.sqrt(D)) / A, 1.0)
    return (t0, t1) if t1 > t0 else None


def hasura_in_cerc(bucle, c, r):
    p = shapely.Polygon()
    for P in bucle:
        if len(P) > 2:
            p = p.symmetric_difference(shapely.Polygon(P).buffer(0))
    p = p.intersection(shapely.Point(*c).buffer(r, 64))
    return [[np.array(x.coords) for x in (g.exterior, *g.interiors)] for g in getattr(p, "geoms", [p]) if g.geom_type == "Polygon" and g.area > 1e-6]


# ============================================================ ce s-a cerut -> ce se pune pe plansa
def pregateste(d, ad, vederi, automat, note):
    """Traseele puse de utilizator si sectiunea programului.
    -> (vederile, {vederea: sectiunea care ii tine locul}, [sectiunile pe vederi noi])."""
    loc, noi, vederi = {}, [], list(vederi)
    for m in ad.get("sectiuni") or []:
        if m["v"] not in vederi:
            note.append("O sectiune nu se arata: vederea pe care este traseul nu este bifata.")
            continue
        try:
            s = traseu(d, m["v"], [adaosuri.unde(d, m["v"], q) for q in m["p"]], bool(m.get("obl")))
            d.linii(s.t, s)
        except EroareSolid as e:
            note.append(f"O sectiune nu se arata: {str(e)[0].lower()}{str(e)[1:]}")
            continue
        s.id, s.date = m["id"], m
        if not m.get("sep") and s.t not in loc and (s.ort or _rotita_la_loc(d, s, vederi)):
            loc[s.t] = s
            if s.t not in vederi:
                vederi.append(s.t)
        else:
            s.nume = f"s:{s.id}"
            noi.append(s)
    if automat and d.V in vederi and d.V not in loc:
        s = automata(d)
        if s is not None:
            loc[d.V] = s
    for lit, s in zip(LITERE, sorted((*loc.values(), *noi), key=lambda s: (s.t != d.V or s.nume != s.t, s.id or 0))):
        s.lit = lit
    from .desen_tehnic import VEDERI
    return [k for k in VEDERI if k in vederi], loc, noi


def _rotita_la_loc(d, s, vederi):
    """Sectiunea rotita poate tine locul vederii numai la piesele rotunde, cu cotul in centru: atunci cotele raman adevarate."""
    from .desen_tehnic import VEDERI
    rot = d._rotund(s.v)
    e, n, _h = axele(s)
    if rot is None or len(s.seg) != 2 or np.hypot(*(s.seg[1].p - (rot[0] @ e, rot[0] @ n))) > 1e-3 or len(s.P) != 3:
        return False
    c = d.cotele([k for k in VEDERI if k in vederi or k == s.t])[s.t]
    return not (c.x if s.i == 0 else c.y)


class Noi:
    # self: _Plansa
    def _noile(self, sectiuni, detalii):
        """Vederile noi: marimea lor pe hartie."""
        from .desen_tehnic import _capete
        self.noi, lit = [], len(self.sec) + len(sectiuni)
        for s in sectiuni:
            a, b = _capete(self.d.linii(s.t, s)[0])
            self.noi.append(NS(nume=s.nume, a=a, b=b, f=1.0, sec=s, det=None, date=s.date, baza=s.t if s.ort else None, langa=(s.v, None),
                               text=f"{s.lit} - {s.lit}"))
        for m in detalii:
            p = next((x for x in self.noi if x.nume == m["v"]), None)
            baza = p.baza if p else m["v"]
            if p is None and m["v"] not in self.v:
                self.avertismente.append("Un detaliu nu se arata: vederea pe care este cercul nu este bifata.")
                continue
            c, r = adaosuri.unde(self.d, baza, m["c"]), float(m["r"])
            s = m.get("s") or self.scara_detaliu(r)
            l = LITERE[lit % len(LITERE)]
            lit += 1
            from .desen_tehnic import text_scara
            self.noi.append(NS(nume=f"d:{m['id']}", a=c - r, b=c + r, f=s / self.s, sec=None, det=NS(v=m["v"], c=c, r=r, lit=l, id=m["id"]),
                               date=m, baza=baza, langa=(m["v"], c), text=f"Detaliu {l}  ({text_scara(s)})"))
        for x in self.noi:
            x.w, x.h = (x.b - x.a) * self.s * x.f

    def scara_detaliu(self, r):
        """Scara standard, cel putin dubla fata de a plansei, la care cercul are cel mult 60 mm pe hartie."""
        s = [x for x in SCARI_DETALIU if x > self.s * 1.9] or [SCARI_DETALIU[0]]
        return next((x for x in s if 2 * r * x <= 60), s[-1])

    def _aseaza_noile(self, ocup, fixe):
        """fixe = cele duse de utilizator la locul lor. -> au incaput?"""
        from .desen_tehnic import latime
        ok, (x0, y0, x1, y1) = True, self.cadru
        for x in self.noi:
            if fixe != bool(x.date.get("loc") and x.date.get("f") == self.f):
                continue
            lat = max(x.w, latime(x.text, 5))
            W, H = lat + 8, x.h + 17
            if fixe:
                p = np.array(x.date["loc"], float)
                p = np.maximum(np.minimum(p, (x1 - x.w, y1 - x.h - 10)), (x0, y0))
            else:
                k, c = x.langa
                r = self.v[k]
                dorit = self.loc[k] + ((c if c is not None else (r.a + r.b) / 2) - r.a) * self.s * r.f
                best = None
                for q in adaosuri.spatii(self.cadru, ocup):
                    if q[2] - q[0] < W or q[3] - q[1] < H:
                        continue
                    m = np.maximum(np.minimum(dorit, (q[2] - W / 2 - 1e-6, q[3] - H / 2 - 1e-6)), (q[0] + W / 2, q[1] + H / 2))
                    e = float(np.hypot(*(m - dorit)))
                    if best is None or e < best[0] - 1e-6:
                        best = e, m
                ok = ok and best is not None
                m = best[1] if best else np.array([x0 + W / 2, y0 + H / 2])
                p = m - (x.w / 2, H / 2 - 4)
            self.v[x.nume], self.loc[x.nume] = x, tuple(p)
            ocup.append((p[0] + x.w / 2 - W / 2, p[1] - 4, p[0] + x.w / 2 + W / 2, p[1] - 4 + H))
        return ok

    def baza(self, n):
        """Vederea obisnuita in ale carei coordonate este vederea n; None la sectiunile rotite."""
        return n if ":" not in n else self.v[n].baza

    # ---- desenarea
    def _pe_foaie(self, n):
        """Din coordonatele vederii in ale desenului."""
        r = self.v[n]
        o = np.array(self.loc[n]) * self.k
        return lambda q: (np.asarray(q, float) - r.a) * r.f + o

    def _continut(self, n, k):
        """Tot ce se vede in vederea n: ([(linia, stratul, atribute)], hasurile). k = 1 / scara la care se deseneaza."""
        r = self.v[n]
        if r.det:
            els, has = self._continut(r.det.v, k)
            c, q = r.det.c, r.det.r
            return [(x, s, at) for e, s, at in els for x in decupeaza([e], c, q)], [[y for b in fete for y in hasura_in_cerc(b, c, q)] for fete in has]
        t = r.sec.t if r.sec else n
        vaz, asc, has = self.d.linii(t, r.sec)
        els = [(e, "CONTUR", {}) for e in vaz]
        if self.asc and not r.sec:
            els += [(e, "CONSTRUCTIE", {"linetype": "ASCUNS_HIDDEN"}) for e in asc]
        return els + self._axele(n, k), has

    def _deseneaza_continut(self, n):
        r, f = self.v[n], self._pe_foaie(n)
        els, has = self._continut(n, self.k / r.f)
        for e, strat, at in els:
            if r.det and strat == "CONTUR":      # marit, deci nu este contur de prelucrat
                strat, at = "CONSTRUCTIE", {"color": 7, "lineweight": 50}
            self._linie(e, strat, f, r.f, **at)
        for i, fete in enumerate(has):
            for bucla in fete:
                h = self.m.add_hatch(dxfattribs={"layer": "SECTIUNE", "hatch_style": 0})
                h.set_pattern_fill("ANSI31", scale=0.8 * self.k * (1 + 0.3 * (i // 2)), angle=90 * (i % 2))
                for P in bucla:
                    h.paths.add_polyline_path([f(q) for q in P], is_closed=True)

    def _nou(self, n):
        """O vedere noua, cu titlul ei si, la detaliu, cu cercul de pe vederea din care este luat."""
        from .desen_tehnic import latime
        r, k, s = self.v[n], self.k, self.s
        self._deseneaza_continut(n)
        x, y = self.loc[n]
        t = np.array([x + r.w / 2, y + r.h + 3])
        self._text(r.text, t, 5, "SECTIUNE", la="BOTTOM_CENTER")
        L = latime(r.text, 5) / 2
        cap = [(t + (-L, 2.5), t + (L, 2.5), 3.0)]
        if r.det:
            D, at = r.det, {"layer": "SECTIUNE"}
            c = self._pe_foaie(n)(D.c)
            self.m.add_circle(c, D.r * r.f, dxfattribs=at)
            cap += self._cerc_ob(c * s, D.r * r.f * s)
            c, q = self._pe_foaie(D.v)(D.c), D.r * self.v[D.v].f
            self.m.add_circle(c, q, dxfattribs=at)
            P, p = [], self.v[D.v]               # litera: pe cat se poate in afara piesei
            for u in ((0.7071, 0.7071), (-0.7071, 0.7071), (0, 1), (1, 0), (-1, 0), (0.7071, -0.7071), (-0.7071, -0.7071), (0, -1)):
                l = c + (q + 3.2 * k) * np.array(u)
                z = self.in_vedere(D.v, l * s)
                P.append((bool(np.all(z > p.a) and np.all(z < p.b)), len(P), tuple(l)))
            l = np.array(min(P)[2])
            self._text(D.lit, l * s, 4, "SECTIUNE", la="MIDDLE_CENTER")
            self._ob(("c", D.id), *self._cerc_ob(c * s, q * s), (l * s, l * s, 2.5))
        self._ob(("e", n), *cap)

    @staticmethod
    def _cerc_ob(c, r):
        u = np.linspace(0, 2 * math.pi, 33)
        P = c + r * np.column_stack([np.cos(u), np.sin(u)])
        return [(a, b, 0.8) for a, b in zip(P, P[1:])]

    # ---- traseul pe vederea lui
    def urma(self, s):
        """Traseul in coordonatele vederii lui: NS(Q = punctele, cu capetele iesite din piesa; priv = [directia privirii la capete];
        lit = locurile literelor)."""
        from .desen_tehnic import VEDERI
        r, v, k = self.v[s.v], VEDERI[s.v], self.k
        e, n, _h = axele(s)
        M = np.array([[e @ v.x, e @ v.y], [n @ v.x, n @ v.y]])
        Q = [q @ M for q in s.P]
        priv = []
        for cap, vecin, x in ((0, 1, s.seg[0]), (-1, -2, s.seg[-1])):
            u = Q[cap] - Q[vecin]
            u = u / np.hypot(*u)
            m = (9 + 8 * rand(r.urme, s, cap, k)) * k
            Q[cap] = Q[vecin] + u * _iesire(Q[vecin], u, r.a - m, r.b + m)
            priv.append(np.array([x.d[1], -x.d[0]]) @ M)
        lit = []
        for q, w, p in ((Q[0], Q[1], priv[0]), (Q[-1], Q[-2], priv[1])):
            u = (w - q) / np.hypot(*(w - q))
            lit.append(q + u * 1.5 * k + p * 3.5 * k - u * 3.4 * k)
        return NS(Q=Q, priv=priv, lit=lit)

    def _urma(self, s):
        """Urma planului de sectiune, cu sageti si litere."""
        k, f, t = self.k, self._pe_foaie(s.v), self.urma(s)
        Q = t.Q
        self.m.add_lwpolyline([f(q) for q in Q], dxfattribs={"layer": "SECTIUNE", "linetype": "AXA_CENTER"})
        gros = lambda a, b: self.m.add_line(f(a), f(b), dxfattribs={"layer": "SECTIUNE", "lineweight": 50})
        for j, q in enumerate(Q[1:-1], 1):       # la fiecare cot, colt ingrosat
            for w in (Q[j - 1], Q[j + 1]):
                gros(q, q + (w - q) * min(4 * k / np.hypot(*(w - q)), 0.45))
        for q, w, p, l in ((Q[0], Q[1], t.priv[0], t.lit[0]), (Q[-1], Q[-2], t.priv[1], t.lit[1])):
            u = (w - q) / np.hypot(*(w - q))
            gros(q, q + u * 6 * k)
            a = q + u * 1.5 * k
            self._sageata(f(a), f(a + p * 7 * k), "SECTIUNE")
            self._text(s.lit, f(l) * self.s, 4, "SECTIUNE", la="MIDDLE_CENTER")
        P = [f(q) * self.s for q in Q]
        self._ob(("s", s.id), *((a, b, 0.8) for a, b in zip(P, P[1:])), *((f(l) * self.s, f(l) * self.s, 2.5) for l in t.lit))

    # ---- de ce se agata cotele
    def _agatari(self, n):
        r = self.v[n]
        if not r.det:
            return adaosuri.agatari(self.d, r.sec.t if r.sec else n, r.sec, self.asc)
        D = r.det
        cheie = "agatari", D.v, self.v[D.v].sec and self.v[D.v].sec.cheie, self.asc, tuple(D.c), D.r
        if cheie not in self.d._gata:
            g = self._agatari(D.v)
            P = [(p, x) for p, x in zip(g.P, g.fel) if np.hypot(*(p - D.c)) <= D.r + 1e-9]
            L, intreg = [], []
            for a, b in g.L:
                for _l, p, q in decupeaza([("L", a, b)], D.c, D.r):
                    L.append((p, q))
                    capete = [np.hypot(*(p - a)) < 1e-6, np.hypot(*(q - b)) < 1e-6]
                    intreg.append(all(capete))
                    P += [(z, "pe linie") for z, x in zip((p, q), capete) if not x]
            C = [("A", *c) for c in g.C]
            C = [c[1:] for c in C if decupeaza([c], D.c, D.r)]
            self.d._gata[cheie] = NS(P=np.array([p for p, _x in P]).reshape(-1, 2), fel=[x for _p, x in P], L=L, C=C, axe=g.axe, intreg=intreg)
        return self.d._gata[cheie]
