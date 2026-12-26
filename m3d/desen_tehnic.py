"""Desenul tehnic facut singur din corpurile 3D: vederi (dispunere europeana), sectiune, axe, cote, chenar si indicator.

`Desen(doc, corp)` pregateste piesa (sau, cu corp = None, toate corpurile vizibile la un loc); `fa(optiuni)` da plansa ca
document ezdxf: piesa in marime naturala (1 mm = 1 unitate), iar chenarul, textele si sagetile marite cu inversul scarii.
Straturile sunt cele pe care DXF Manager si importul de aici le stiu ca nu sunt contur: AXE, CONSTRUCTIE (linii ascunse,
vederea izometrica), COTE, FILET, SECTIUNE, TABEL (chenarul). Piesa vazuta este pe CONTUR.

Vederile se fac cu HLR (OpenCASCADE). Cotele nu se ghicesc din linii: vin din elementele parametrice ale corpului
(`Document.elemente`), deci numai muchii si cercuri care exista, cu valoarea lor exacta; fiecare cota se pune o singura data,
in vederea in care forma se vede in marime adevarata.
"""
import math
from collections import Counter, OrderedDict
from functools import lru_cache
from types import SimpleNamespace as NS

import ezdxf
import numpy as np
import shapely
from ezdxf.fonts import fonts
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepLib import BRepLib
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools_WireExplorer
from OCP.GCPnts import GCPnts_TangentialDeflection
from OCP.GeomAbs import GeomAbs_CurveType, GeomAbs_SurfaceType
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.TopAbs import TopAbs_Orientation, TopAbs_ShapeEnum
from OCP.TopoDS import TopoDS

from . import adaosuri, profile, solid
from .adaosuri import Adaosuri
from .profile import nr

R2, R3 = math.sqrt(2), math.sqrt(3)
VEDERI = OrderedDict((k, NS(nume=k, text=t, n=np.array(n, float), x=np.array(x, float), y=np.cross(n, x))) for k, t, n, x in (
    ("fata", "Din fata", (0, -1, 0), (1, 0, 0)), ("sus", "De sus", (0, 0, 1), (1, 0, 0)),
    ("stanga", "Din stanga", (-1, 0, 0), (0, -1, 0)), ("izo", "Izometrica", (1 / R3, -1 / R3, 1 / R3), (1 / R2, 1 / R2, 0))))
# directia gaurilor -> (vederea in care se vad ca cercuri, vederea care se sectioneaza)
PERECHI = {2: ("sus", "fata"), 1: ("fata", "stanga"), 0: ("stanga", "fata")}
FORMATE = OrderedDict((("A4", (210, 297)), ("A3", (420, 297)), ("A2", (594, 420)), ("A1", (841, 594)), ("A0", (1189, 841))))
SCARI = (5, 2, 1, 1 / 2, 1 / 2.5, 1 / 5, 1 / 10, 1 / 20, 1 / 50, 1 / 100)
MINIM = {"A4": 1, "A3": 1 / 2.5, "A2": 1 / 5, "A1": 1 / 10, "A0": 0}      # formatul automat: primul la care scara nu scade sub
MATERIALE = OrderedDict((("S235JR (OL37)", 7.85), ("C45", 7.85), ("42CrMo4", 7.85), ("1.2379", 7.7), ("1.2842", 7.85),
                         ("Aluminiu EN AW-6082", 2.7), ("Alama CuZn39Pb3", 8.47), ("Cupru", 8.96), ("Bronz CuSn8", 8.8),
                         ("Textolit", 1.4)))
INDICATOR = (180, 40)
FONT = "arial.ttf"
H = 2.5                                          # inaltimea cotelor pe hartie [mm]
PIERDUTE = "%d cote puse de mana nu se arata: punctele lor nu mai sunt pe desen (piesa sau vederile s-au schimbat)."
PAS = 7.0                                        # distanta dintre liniile de cota
FAC = 1e-3                                       # sub atat, doua valori sunt aceeasi cota
EPS = 1e-6


def text_scara(s):
    return f"{nr(s)}:1" if s >= 1 else f"1:{nr(1 / s)}"


@lru_cache(4096)
def latime(text, h=H):
    return fonts.make_font(FONT, h).text_width(text)


# ============================================================ vederile
def _defl(marime):
    return min(max(marime * 1e-4, 0.002), 0.05)


def _elemente(comp, defl):
    """Muchiile unui rezultat HLR (sunt in planul XY) ca linii, cercuri, arce sau linii frante."""
    out = []
    if comp is None or comp.IsNull():
        return out
    BRepLib.BuildCurves3d_s(comp)
    for ed in solid._exploreaza(comp, TopAbs_ShapeEnum.TopAbs_EDGE):
        ed = TopoDS.Edge(ed)
        if BRep_Tool.Degenerated_s(ed):
            continue
        c = BRepAdaptor_Curve(ed)
        u0, u1 = c.FirstParameter(), c.LastParameter()
        pt = lambda u: np.array([(q := c.Value(u)).X(), q.Y()])
        t = c.GetType()
        if t == GeomAbs_CurveType.GeomAbs_Line:
            out.append(("L", pt(u0), pt(u1)))
        elif t == GeomAbs_CurveType.GeomAbs_Circle:
            k = c.Circle()
            o, r = np.array([k.Location().X(), k.Location().Y()]), k.Radius()
            a, m, b = (math.degrees(math.atan2(*(pt(u) - o)[::-1])) % 360 for u in (u0, (u0 + u1) / 2, u1))
            if u1 - u0 > 2 * math.pi - 1e-6:
                a, b = 0.0, 360.0
            elif (m - a) % 360 > (b - a) % 360:  # parcurs invers
                a, b = b, a
            out.append(("A", o, r, a, a + ((b - a) % 360 or 360.0)))
        else:
            d = GCPnts_TangentialDeflection(c, 0.1, defl)
            P = np.array([(q.X(), q.Y()) for q in (d.Value(i) for i in range(1, d.NbPoints() + 1))])
            v = np.linalg.svd(P - P.mean(axis=0), full_matrices=False)[2]
            if np.ptp(P @ v[1]) < 1e-4:          # curba vazuta din muchie
                s = P @ v[0]
                out.append(("L", P[int(s.argmin())], P[int(s.argmax())]))
            else:
                out.append(("P", P))
    return [e for e in out if e[0] != "L" or np.hypot(*(e[2] - e[1])) > 1e-4]


def _reuniune(iv, tol):
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1] + tol:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _fara(iv, scos, tol):
    """Intervalele iv din care se scot cele din `scos`."""
    for c, d in scos:
        iv = [x for a, b in iv for x in ((a, min(b, c)), (max(a, d), b)) if x[1] - x[0] > tol]
    return iv


def _curata(vaz, asc):
    """HLR da aceeasi linie in bucati si de mai multe ori: se leaga, iar ce este ascuns sub o linie vazuta dispare."""
    linii, arce, alte = {}, {}, {}
    for s, els in enumerate((vaz, asc)):
        for e in els:
            if e[0] == "L":
                d = (e[2] - e[1]) / np.hypot(*(e[2] - e[1]))
                if d[0] < -1e-7 or (abs(d[0]) <= 1e-7 and d[1] < 0):
                    d = -d
                k = (*(np.round(d, 5) + 0.0), round(float(d[0] * e[1][1] - d[1] * e[1][0]), 2) + 0.0)
                x = linii.setdefault(k, (d, e[1], ([], [])))
                x[2][s].append(tuple(sorted((float((e[1] - x[1]) @ x[0]), float((e[2] - x[1]) @ x[0])))))
            elif e[0] == "A":
                x = arce.setdefault((*(np.round(e[1], 2) + 0.0), round(e[2], 2)), (e[1], e[2], ([], [])))
                a, b = e[3] % 360, e[3] % 360 + e[4] - e[3]
                x[2][s].extend([(a, b)] if b <= 360 else [(a, 360.0), (0.0, b - 360)])
            else:
                P = e[1]
                k = (len(P), frozenset(map(tuple, np.round(P[[0, len(P) // 2, -1]] if len(P) % 2 else P[[0, -1]], 2) + 0.0)))
                alte.setdefault(k, (P, s))
    out = [[], []]
    for d, p, (v, a) in linii.values():
        v = _reuniune(v, 1e-3)
        for s, iv in ((0, v), (1, _fara(_reuniune(a, 1e-3), v, 2e-3))):
            out[s] += [("L", p + d * x, p + d * y) for x, y in iv]
    for c, r, (v, a) in arce.values():
        t = math.degrees(1e-3 / r)
        v = _reuniune(v, t)
        for s, iv in ((0, v), (1, _fara(_reuniune(a, t), v, 3 * t))):
            iv = [list(x) for x in iv]
            if len(iv) > 1 and iv[0][0] <= t and iv[-1][1] >= 360 - t:      # arcul trece prin unghiul 0
                iv[0][0] = iv.pop()[0] - 360
            out[s] += [("A", c, r, x, y) for x, y in iv]
    for P, s in alte.values():
        out[s].append(("P", P))
    return out


def vedere(forme, v, ascunse=True):
    """-> (liniile vazute, liniile ascunse), in coordonatele vederii: x = p . v.x, y = p . v.y."""
    a = HLRBRep_Algo()
    for f in forme:
        a.Add(f)
    a.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*map(float, v.n)), gp_Dir(*map(float, v.x)))))
    a.Update()
    a.Hide()
    s = HLRBRep_HLRToShape(a)
    d = _defl(max(solid.diagonala(f) for f in forme))
    vaz = _elemente(s.VCompound(), d) + _elemente(s.OutLineVCompound(), d)
    asc = _elemente(s.HCompound(), d) + _elemente(s.OutLineHCompound(), d) if ascunse else []
    return _curata(vaz, asc)


def _capete(els):
    P = []
    for e in els:
        if e[0] == "A":
            u = np.radians(np.linspace(e[3], e[4], 25))
            P.append(np.column_stack([e[1][0] + e[2] * np.cos(u), e[1][1] + e[2] * np.sin(u)]))
        else:
            P.append(np.array(e[1:3]) if e[0] == "L" else e[1])
    P = np.vstack(P)
    return P.min(axis=0), P.max(axis=0)


# ============================================================ sectiunea
def sectiune(forme, v, drum, lim):
    """Corpurile taiate de planul (sau planurile, in trepte) din `drum` = [(u0, u1, w)]: se scoate partea dinspre privitor.
    u = pe v.x, w = pe v.n. -> (formele ramase, [conturile suprafetelor taiate ale fiecarui corp])."""
    t = np.cross(v.n, v.x)
    P = [q for a, b, w in drum for q in ((a, w), (b, w))]
    P += [(P[-1][0], lim[1] @ np.abs(v.n) + np.abs(lim[0]) @ np.abs(v.n) + 1e3)]
    P += [(P[0][0], P[-1][1])]
    jos = min(lim[0] @ t, lim[1] @ t) - 10
    m = BRepBuilderAPI_MakePolygon()
    for a, b in P:
        m.Add(gp_Pnt(*(float(c) for c in v.x * a + v.n * b + t * jos)))
    m.Close()
    unealta = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(m.Wire()).Face(), gp_Vec(
        *(float(c) for c in t * (abs(float((lim[1] - lim[0]) @ t)) + 20)))).Shape()
    ramase, taiate = [], []
    for f in forme:
        c = BRepAlgoAPI_Cut(f, unealta)
        if not c.IsDone():
            raise solid.EroareSolid("Sectiunea nu a putut fi facuta.")
        s = c.Shape()
        if not any(True for _ in solid._exploreaza(s, TopAbs_ShapeEnum.TopAbs_SOLID)):
            taiate.append([])
            continue
        ramase.append(s)
        taiate.append([x for fa in solid._exploreaza(s, TopAbs_ShapeEnum.TopAbs_FACE) for x in _fata_taiata(TopoDS.Face(fa), v, drum)])
    return ramase, taiate


def _fata_taiata(f, v, drum):
    a = BRepAdaptor_Surface(f)
    if a.GetType() != GeomAbs_SurfaceType.GeomAbs_Plane:
        return
    ax = a.Plane().Position()
    n, p = ax.Direction(), ax.Location()
    if abs(n.X() * v.n[0] + n.Y() * v.n[1] + n.Z() * v.n[2]) < 1 - 1e-9:
        return
    w = p.X() * v.n[0] + p.Y() * v.n[1] + p.Z() * v.n[2]
    if not any(abs(w - d[2]) < 1e-6 for d in drum):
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
    m = np.vstack(out).mean(axis=0)[0]
    if any(abs(w - d[2]) < 1e-6 and d[0] - 1e-6 <= m <= d[1] + 1e-6 for d in drum):
        yield out


# ============================================================ piesa
class Desen:
    def __init__(self, doc, corp=None):
        self.doc = doc
        c = [c for c in doc.evalueaza()[0] if doc.op(c["id"])["vizibil"]]
        self.corpuri = [x for x in c if corp is None or x["id"] == corp]
        if not self.corpuri:
            raise solid.EroareSolid("Niciun corp nu este vizibil.")
        self.ansamblu = len(self.corpuri) > 1
        self.forme = [x["forma"] for x in self.corpuri]
        b = [solid.cutie_exacta(f) for f in self.forme]
        self.lim = np.min([x[0] for x in b], axis=0).round(6) + 0.0, np.max([x[1] for x in b], axis=0).round(6) + 0.0
        self._gata = {}                          # vederile calculate deja
        self._formele()
        self._directia()

    def nume(self):
        o = self.doc.op(self.corpuri[0]["id"])
        return "Ansamblu" if self.ansamblu else o["nume"]

    def volum(self):
        return sum(self.doc.volum_corp(c) for c in self.corpuri)

    def _formele(self):
        """Extrudarile, golurile si corpurile de rotatie care se vad inca pe corp."""
        self.f = []
        for c in self.corpuri:
            st, noi = c["st"], []
            for k in self.doc._cu_geometrie(c):
                s = st[k]
                if "rev" in s:
                    g = self.doc._geo_rev(k, st)
                    h = g.sr(g.p.pts)[1]
                    noi.append(NS(fel="rev", d=g.dir(g.r.d), a=g.pct([g.r.p2], 0.0)[0], r=float(h.max()), gol=float(h.min()) > 1e-3,
                                  k=k, corp=c, s=s, g=g, plin=g.r.plin, probe=None))
                    continue
                g, p = self.doc._geo(k, st), s["p"]["start"]
                cerc = p.lant[0]["t"] == "C"
                q = p.lant[0]["c"] if cerc else p.poligon.centroid.coords[0]
                a, b = (g.pct([q], s["h"][x])[0] for x in ("start", "sfarsit"))
                noi.append(NS(fel="gol" if g.gol else "ext", d=(b - a) / np.linalg.norm(b - a), a=a, b=b, cerc=cerc, k=k, corp=c, s=s,
                              r=p.lant[0]["r"] if cerc else None, g=g, pts=g.pct(p.pts, s["h"]["start"]), profil=p,
                              probe=[g.pct(s["p"][x].pts, s["h"][x]) for x in ("start", "sfarsit")]))
            pr = [q for f in noi if f.probe for q in f.probe]
            da = iter(self.doc._pe_corp(c["forma"], pr))
            for f in noi:
                if f.probe is None or any([next(da), next(da)]):
                    self.f.append(f)

    def _directia(self):
        """Directia in care se uita vederea principala: cele mai multe gauri, altfel cele mai multe corpuri."""
        ax = lambda f: next((i for i in range(3) if abs(f.d[i]) > 1 - 1e-7), None)
        for f in self.f:
            f.ax = ax(f)
        n = Counter(f.ax for f in self.f if f.fel == "gol" and f.ax is not None) or \
            Counter(f.ax for f in self.f if f.ax is not None)
        self.D = max((2, 1, 0), key=lambda i: n[i])
        self.T, self.V = PERECHI[self.D]

    def implicite(self):
        """Ce se bifeaza singur: vederile de care este nevoie si sectiunea."""
        numai_rev = all(f.fel == "rev" and f.ax == self.D and f.plin for f in self.f)
        ved = {self.V} if numai_rev else {self.T, self.V}
        alt = {f.ax for f in self.f if f.fel != "rev" or not f.plin} - {self.D}
        if alt or self.ansamblu:
            ved |= {"fata", "sus", "stanga"} if self.ansamblu or len(alt - {None}) != 1 else {
                PERECHI[next(iter(alt - {None}))][0]} | ved
        return dict(vederi=[k for k in VEDERI if k in ved or k == "izo"], sectiune=self._drum_implicit(), ascunse=not self._drum_implicit())

    def _drum_implicit(self):
        """Sectiunea se propune daca sunt gauri de aratat, dar nu ascunde gauri facute din partea privitorului."""
        gauri = [f for f in self.f if (f.fel == "gol" or f.fel == "rev" and f.gol) and f.ax is not None]
        v = int(np.argmax(np.abs(VEDERI[self.V].n)))
        arbore = any(f.fel == "rev" and not f.gol and f.ax != self.D for f in self.f)        # arborii nu se sectioneaza in lung
        return bool(gauri) and not arbore and not any(f.fel == "gol" and f.ax == v for f in gauri) and self.drum() is not None

    # ---- pe unde trece sectiunea
    def _text_gol(self, f):
        """Felul gaurii, asa cum se scrie pe desen."""
        o, s = f.s["op"], f.s
        ad = "" if s["strapuns"] else f" x {nr(abs(s['h']['sfarsit'] - s['h']['start']))} adanc"
        d = f"Ø{nr(2 * f.r)}" if f.cerc else ""
        curb = not f.cerc and _are_curbe(f.profil)               # elipsa, spline: marimea se scrie, nu are muchii de cotat
        contur = f.profil.descriere() if curb else "Contur"
        if o["fel"] == "surub":
            v = o.get("surub") or "tarod"
            return f"M{o['filet']}{ad}" if v == "tarod" else f"Ø{nr(o['gaura'])}{ad} (M{o['filet']})" if v == "trecere" else \
                f"Ø{nr(o['gaura'])}{ad} / Ø{nr(o['lamaj'])} x {nr(o['lamaj_h'])} (M{o['filet']})"
        if o["fel"] == "stift":
            return d + " stift"
        if o["fel"] == "stanta":
            return f"{d or contur}: {nr(o['drept'])} drept, apoi {nr(o['unghi'])}°"
        return (d or (contur if ad or o.get("unghi") or curb else "")) + ad + (f", perete {nr(o['unghi'])}°" if o.get("unghi") else "")

    def drum(self):
        """[(u0, u1, w)]: planul sectiunii, in trepte daca trebuie, ca sa treaca prin cat mai multe feluri de gauri."""
        if "drum" in self._gata:
            return self._gata["drum"]
        v = VEDERI[self.V]
        a, b = sorted((float(self.lim[0] @ v.x), float(self.lim[1] @ v.x)))
        a, b, feluri, toate = a - 10, b + 10, {}, []
        for f in self.f:
            if f.fel == "rev" and f.gol and f.ax is not None and abs(f.d @ v.n) < 1e-7:
                feluri.setdefault("rev", []).append(NS(u=float(f.a @ v.x), w=float(f.a @ v.n), a=a, b=b, zona=None))
            elif f.fel == "gol" and f.ax == self.D:
                P = np.column_stack([f.pts @ v.x, f.pts @ v.n])
                q = NS(u=float(f.a @ v.x), w=float(f.a @ v.n), a=float(P[:, 0].min()), b=float(P[:, 0].max()), zona=shapely.Polygon(P).buffer(0))
                if not f.cerc and not q.zona.contains(shapely.Point(q.u, q.w)):
                    q.u, q.w = q.zona.representative_point().coords[0]
                toate.append(q.zona)
                feluri.setdefault(self._text_gol(f) + ("" if f.cerc else f.profil.descriere()), []).append(q)
        self._gata["drum"] = self._alege_drum(list(feluri.values()), toate, a, b) if feluri else None
        return self._gata["drum"]

    @staticmethod
    def _alege_drum(feluri, toate, a, b):
        def prin(q, w):
            return abs(q.w - w) < 1e-3 or (q.zona is not None and len(q.zona.exterior.coords) < 40 and shapely.LineString(
                [(q.a - 1, w), (q.b + 1, w)]).intersection(q.zona).length > 0.6 * (q.b - q.a))
        W = sorted({round(q.w, 4) for g in feluri for q in g})
        drept = max(((sum(any(prin(q, w) for q in g) for g in feluri), sum(prin(q, w) for g in feluri for q in g), w) for w in W[:200]))
        if drept[0] == len(feluri):
            return [(a, b, drept[2])]
        arb = shapely.STRtree(toate)

        stiute = {}

        def treapta(p, q):
            k = id(p), id(q)
            if k not in stiute:
                stiute[k] = _treapta(p, q)
            return stiute[k]

        def _treapta(p, q):
            """Unde coboara planul de la p la q, fara sa taie alta gaura."""
            if q.a - p.b < 1.0:
                return None
            for t in (0.5, 0.35, 0.65, 0.2, 0.8):
                u = p.b + t * (q.a - p.b)
                ln = shapely.LineString([(u, p.w), (u, q.w)])
                if not any(toate[i].distance(ln) < 0.2 for i in arb.query(ln.buffer(0.3))):
                    return u
            return None
        bun, pasi = [(drept[0], 0, 0.0), None], [0]

        def cauta(i, luate):
            pasi[0] += 1
            if pasi[0] > 3000 or len(luate) + len(feluri) - i < bun[0][0]:
                return
            if i == len(feluri) or len(luate) == 5:
                s, tr, urc = sorted(luate, key=lambda q: q.u), [], 0.0
                for p, q in zip(s, s[1:]):
                    if abs(p.w - q.w) > 1e-3:
                        u = treapta(p, q)
                        if u is None:
                            return
                        tr.append((u, p.w, q.w))
                        urc += abs(p.w - q.w)
                n = (len(luate), -len(tr), -urc)
                if n > bun[0]:
                    cap = [a, *(t[0] for t in tr), b]
                    w = [s[0].w, *(t[2] for t in tr)]
                    bun[:] = n, [(cap[k], cap[k + 1], w[k]) for k in range(len(w))]
                return
            g = feluri[i]
            for q in g[:: max(len(g) // 8, 1)][:8]:
                if all(q.a > p.b or q.b < p.a or abs(p.w - q.w) < 1e-3 for p in luate):
                    cauta(i + 1, luate + [q])
            cauta(i + 1, luate)
        cauta(0, [])
        return bun[1] or [(a, b, drept[2])]

    # ---- liniile unei vederi
    def linii(self, k, taiat=False):
        """-> (vazute, ascunse, suprafetele taiate ale fiecarui corp)."""
        if (k, taiat) not in self._gata:
            v, forme, hasuri = VEDERI[k], self.forme, []
            if taiat:
                forme, hasuri = sectiune(self.forme, v, self.drum(), self.lim)
            vaz, asc = vedere(forme, v, k != "izo" and not taiat)
            if taiat:                            # muchiile facute de treptele planului nu se deseneaza
                U = [d[1] for d in self.drum()[:-1]]
                vaz = [e for e in vaz if not (e[0] == "L" and abs(e[1][0] - e[2][0]) < 1e-6 and any(abs(e[1][0] - u) < 1e-4 for u in U))]
            self._gata[k, taiat] = vaz, asc, hasuri
        return self._gata[k, taiat]

    # ======================================================== cotele
    def _rotund(self, k):
        """Centrul (3D) si raza, daca piesa se vede rotunda in vederea k."""
        v = VEDERI[k]
        a, b = sorted((self.lim[0] @ v.x, self.lim[1] @ v.x)), sorted((self.lim[0] @ v.y, self.lim[1] @ v.y))
        for f in self.f:
            if (f.fel == "rev" and f.plin or f.fel == "ext" and f.cerc) and abs(f.d @ v.n) > 1 - 1e-9 and all(
                    abs(x[1] - x[0] - 2 * f.r) < 1e-3 and abs(sum(x) / 2 - f.a @ u) < 1e-3 for x, u in ((a, v.x), (b, v.y))):
                return f.a, f.r
        return None

    def _pe_cerc(self, f, k):
        """Gaurile la fel ca f (lista) sunt egal impartite in jurul centrului piesei rotunde? -> raza cercului lor."""
        v, rot = VEDERI[k], self._rotund(k)
        if rot is None or len(f) < 3:
            return None
        Q = np.array([[(x.a - rot[0]) @ v.x, (x.a - rot[0]) @ v.y] for x in f])
        r = np.hypot(*Q.T)
        u = np.sort(np.degrees(np.arctan2(Q[:, 1], Q[:, 0])) % 360)
        pas = np.diff(np.append(u, u[0] + 360))
        return float(r.mean()) if np.ptp(r) < 1e-3 and np.ptp(pas) < 1e-3 and r.mean() > 1e-3 else None

    def _grupe(self, k):
        """Gaurile care se vad ca forme adevarate in vederea k, dupa felul lor: [(textul, [gaurile])]."""
        g = OrderedDict()
        for f in sorted((f for f in self.f if f.fel == "gol" and abs(f.d @ VEDERI[k].n) > 1 - 1e-7), key=lambda f: -(f.r or 0)):
            t = self._text_gol(f)
            if t and f.d @ VEDERI[k].n > 0 and not f.s["strapuns"]:
                t += " (din partea cealalta)"
            g.setdefault((t, f.cerc or f.profil.descriere()), []).append(f)
        return [(t, x) for (t, _c), x in g.items()]

    def cotele(self, vederi, tabel=False):
        """Cotele fiecarei vederi, fiecare o singura data -> {vederea: NS(x, y = {valoarea: punctul}, diam, note, cruci, axe)}.
        tabel = gaurile rotunde sunt in tabelul de gauri: nici locul, nici felul lor nu se mai scriu in vederi."""
        out = {k: NS(x={}, y={}, diam=[], note=[], cruci=[], axe=[], cercuri=[], filete=[], zero=[None, None]) for k in vederi if k != "izo"}
        luate = set()

        def pune(k, i, q, tare=False):
            """Coordonata i (0 = x, 1 = y) a punctului 3D q, in vederea k."""
            v = VEDERI[k]
            u, unde = (v.x, v.y)[i], (out[k].x, out[k].y)[i]
            c = int(np.argmax(np.abs(u)))
            cheie, val = (c, round(float(q[c]), 3)), round(float(q @ u), 3) + 0.0
            p = (float(q @ v.x), float(q @ v.y), tare)
            if val in unde and cheie in luate:   # aceeasi cota: linia ei porneste din punctul cel mai apropiat de ea;
                x = unde[val]                    # coltul cutiei de incadrare (tare) numai daca nu e altul
                if not tare and (x[2] == 1 or p[1 - i] < x[1 - i]):
                    unde[val] = (*p[:2], 2 if x[2] else 0)
            elif cheie not in luate:
                luate.add(cheie)
                unde[val] = (*p[:2], 1 if tare else 0)

        for k in out:
            self._cruci(k, out[k])
        if self.ansamblu:
            for k in out:
                for i in (0, 1):
                    self._gabarit(k, i, out, pune)
            return out
        c = self.corpuri[0]
        el = self.doc.elemente(c)
        st = c["st"]
        # diametrele corpurilor de rotatie, unde axa lor se vede in lungime
        dia = {}
        for e in el:
            if e["tip"] == "cerc" and e["ref"]["la"] == "rot":
                for k in sorted(out, key=lambda k: k != self.V):
                    v = VEDERI[k]
                    if any(abs(e["d"] @ u) > 1 - 1e-7 for u in (v.x, v.y)) and st[e["ref"]["op"]]["rev"].plin:
                        cheie = round(e["r"], 3)
                        if cheie not in dia:
                            dia[cheie] = k
                            out[k].diam.append((float(e["p"] @ v.x), float(e["p"] @ v.y), e["r"], abs(e["d"] @ v.x) > 0.5))
                        break
        axa = {}                                 # coordonata -> locul axei piesei de rotatie: de la ea se coteaza
        for f in self.f:
            if f.fel == "rev" and f.ax is not None and f.plin:       # diametrul spune si marimea totala
                for i in range(3):
                    if i != f.ax and abs(self.lim[1][i] - self.lim[0][i] - 2 * f.r) < 1e-3 and \
                            abs(self.lim[1][i] + self.lim[0][i] - 2 * f.a[i]) < 1e-3:
                        luate |= {(i, round(float(self.lim[j][i]), 3)) for j in (0, 1)} | {(i, round(float(f.a[i]), 3))}
                        axa[i] = float(f.a[i])
        ordine = [k for k in (self.T, self.V, *out) if k in out]
        ordine = list(dict.fromkeys(ordine))
        for k in ordine:
            v, o = VEDERI[k], out[k]
            rot = self._rotund(k)
            for i, u in enumerate((v.x, v.y)):
                j = int(np.argmax(np.abs(u)))
                if j in axa:
                    o.zero[i] = axa[j] * float(u[j])
            if rot is not None:
                o.zero = [float(rot[0] @ v.x), float(rot[0] @ v.y)]
                for i, u in enumerate((v.x, v.y)):
                    j = int(np.argmax(np.abs(u)))
                    luate |= {(j, round(float(self.lim[m][j]), 3)) for m in (0, 1)} | {(j, round(float(rot[0][j]), 3))}
            for i in (0, 1):
                self._gabarit(k, i, out, pune)
            # gaurile: felul lor si locul centrelor
            for t, g in self._grupe(k):
                if tabel and g[0].cerc:
                    continue
                r = self._pe_cerc(g, k) if g[0].cerc else None
                if r:
                    o.cercuri.append((o.zero[0], o.zero[1], r))
                if t:
                    o.note.append(((f"{len(g)} x " if len(g) > 1 else "") + t + (f" pe Ø{nr(2 * r)}" if r else ""),
                                   [(float(f.a @ v.x), float(f.a @ v.y), f.r or 0.0, f.pts) for f in g]))
                if not r and (g[0].cerc or _are_curbe(g[0].profil)):
                    for f in g:
                        pune(k, 0, f.a)
                        pune(k, 1, f.a)
            self._din_elemente(k, el, st, o, pune)
        return out

    def _gabarit(self, k, i, out, pune):
        """Marimea totala, in prima vedere in care incape."""
        v = VEDERI[k]
        u, w = (v.x, v.y) if i == 0 else (v.y, v.x)
        for j in (0, 1):
            P = np.where(u > 0.5, self.lim[j], np.where(u < -0.5, self.lim[1 - j], 0.0)) + np.where(
                np.abs(w) > 0.5, np.where(w > 0, self.lim[0], self.lim[1]), 0.0)
            pune(k, i, P, True)

    def _din_elemente(self, k, el, st, o, pune):
        """Muchiile si arcele care se vad in marime adevarata: locul lor; razele, ca note."""
        v, raze, centre = VEDERI[k], OrderedDict(), set()
        for e in el:
            g = st[e["ref"]["op"]]
            gol = g["op"]["tip"] == "gol"
            if gol and g["op"].get("unghi") and e["ref"]["la"] != "start":
                continue                         # marginile de jos ale peretilor inclinati: le spune nota gaurii
            if e["tip"] == "muchie":
                a, b = e["linie"][0], e["linie"][-1]
                d = np.array([(b - a) @ v.x, (b - a) @ v.y])
                if np.hypot(*d) < 1e-5 or abs((b - a) @ v.n) > 1e-5:
                    continue                     # vazuta din capat sau inclinata fata de vedere
                if abs(d[0]) > 1e-5:
                    for q in (a, b) if abs(d[1]) > 1e-5 else (min((a, b), key=lambda q: q @ v.x),):
                        pune(k, 1, q)
                if abs(d[1]) > 1e-5:
                    for q in (a, b) if abs(d[0]) > 1e-5 else (min((a, b), key=lambda q: q @ v.y),):
                        pune(k, 0, q)
            elif e["tip"] == "cerc" and abs(e["d"] @ v.n) < 1e-7 and not (gol and g["p"]["start"].lant[0]["t"] == "C"):
                for i, u in enumerate((v.x, v.y)):           # disc vazut din muchie: inaltimea lui
                    if abs(e["d"] @ u) > 1 - 1e-7:
                        L = e["linie"] @ (v.y, v.x)[i]
                        pune(k, i, e["linie"][int(L.argmin())])
            elif e["tip"] == "cerc" and e["ref"]["la"] == "rot":
                if not g["rev"].plin and abs(e["d"] @ v.n) > 1 - 1e-7:       # rotirea partiala: raza, nu diametrul
                    q, m = (float(e["p"] @ v.x), float(e["p"] @ v.y)), e["linie"][len(e["linie"]) // 2]
                    t = "R" + nr(e["r"])
                    if (t, q) not in centre:
                        centre.add((t, q))
                        raze.setdefault(t, []).append((*q, e["r"], False, (float(m @ v.x), float(m @ v.y))))
            elif e["tip"] == "cerc" and abs(e["d"] @ v.n) > 1 - 1e-7:
                x = next((q[e["ref"]["el"]] for q in [dict(zip(p.idx, p.lant)) for p in g["p"].values()] if e["ref"]["el"] in q), None)
                q = (round(float(e["p"] @ v.x), 3), round(float(e["p"] @ v.y), 3))
                if x is None or gol and x["t"] == "C" or any(_din_curba(p, e["ref"]["el"]) for p in g["p"].values()):
                    continue
                t = ("Ø" + nr(2 * x["r"])) if x["t"] == "C" else "R" + nr(x["r"])
                m = e["linie"][len(e["linie"]) // 2]
                if (t, q) not in centre:
                    centre.add((t, q))
                    raze.setdefault(t, []).append((*q, x["r"], x["t"] == "C", (float(m @ v.x), float(m @ v.y))))
                if x["t"] == "C" or profile.dxf.arc_unghi(x) > math.radians(100):
                    pune(k, 0, e["p"])
                    pune(k, 1, e["p"])
        for f in self.f:                         # razele din profilul corpurilor de rotatie, pe conturul de sus al vederii
            if f.fel != "rev" or abs(f.d @ v.n) > 1e-7 or k != self.V:
                continue
            for i, x in zip(f.g.p.idx, f.g.p.lant):
                if x["t"] != "A" or _din_curba(f.g.p, i) or not any(self.doc._pe_corp(f.corp["forma"], [f.g.pct([x["m"]], 0.0)])):
                    continue
                L, R = f.g.sr([x["c"], x["m"]])
                P = f.g.pct([f.g.r.p2 + f.g.r.d2 * a for a in L], 0.0)
                w = v.y if abs(f.d @ v.x) > 0.5 else v.x
                C, M = (P[j] + w * R[j] for j in (0, 1))
                raze.setdefault("R" + nr(x["r"]), []).append((float(C @ v.x), float(C @ v.y), x["r"], False, (float(M @ v.x), float(M @ v.y))))
        for t, g in raze.items():
            o.note.append(((f"{len(g)} x " if len(g) > 1 else "") + t, g))

    def _cruci(self, k, o):
        """Liniile de axa: cruci la cercuri, axe la gauri si la corpurile de rotatie vazute din lateral."""
        v = VEDERI[k]
        for f in self.f:
            q = (float(f.a @ v.x), float(f.a @ v.y))
            if abs(f.d @ v.n) > 1 - 1e-7:
                if f.fel == "rev" or f.cerc:
                    o.cruci.append((*q, f.r))
                op = f.s["op"]
                if f.fel == "gol" and op["fel"] == "surub" and op.get("surub") in (None, "tarod") and f.d @ v.n < 0:
                    o.filete.append((*q, float(op["filet"]) / 2))
            elif abs(f.d @ v.n) < 1e-7:
                if f.fel == "rev":
                    s = f.g.sr(f.g.p.pts)[0]
                    P = f.g.pct([f.g.r.p2 + f.g.r.d2 * s.min(), f.g.r.p2 + f.g.r.d2 * s.max()], 0.0)
                elif f.cerc:
                    P = np.array([f.a, f.b])
                else:
                    continue
                o.axe.append((np.column_stack([P @ v.x, P @ v.y]), f))

    # ======================================================== plansa
    def fa(self, vederi=None, sectiune=None, ascunse=None, cote=True, format=None, scara=None, date=None,
           adaos=None, mana=True):
        """-> (documentul ezdxf, NS(scara, format, w, h, note, incape, plansa)); format / scara None = alese singure.
        adaos = ce a pus utilizatorul (vezi `adaosuri`); mana = False: fara cotele lui (`_Plansa.strat` le da separat)."""
        im = self.implicite()
        vederi = [k for k in VEDERI if k in (im["vederi"] if vederi is None else vederi)] or [self.V]
        sectiune = (im["sectiune"] if sectiune is None else sectiune) and self.V in vederi and self.drum() is not None
        ascunse = im["ascunse"] if ascunse is None else ascunse
        ad = adaos or {}
        tab = ad.get("tabel") is not None and any(f.fel == "gol" and f.cerc for f in self.f)
        k = "cote", tab, *vederi
        if k not in self._gata:
            self._gata[k] = self.cotele(vederi, tab)
        c = self._gata[k] if cote else {k: NS(**{**vars(x), "x": {}, "y": {}, "diam": [], "note": []}) for k, x in self._gata[k].items()}
        zero, rau = adaosuri.zerouri(self, vederi, c, ad.get("origine") or {})
        rand = adaosuri.randuri(self, vederi, zero, bool(ad["tabel"].get("grup"))) if tab else []
        lipsa = sum(f.fel == "gol" and f.cerc for f in self.f) - sum(r.cate for r in rand)
        if tab and lipsa:
            rau.append("O gaura rotunda nu este in tabel: axa ei nu este dreapta pe nicio vedere bifata." if lipsa == 1 else
                       f"{lipsa} gauri rotunde nu sunt in tabel: axele lor nu sunt drepte pe nicio vedere bifata.")
        ad = NS(date=ad, zero=zero, rand=rand, tabel=adaosuri.tabel(rand), cotat=cote, scoase={tuple(x) for x in ad.get("scoase") or []},
                cote=(ad.get("cote") or []) if mana else [], rau=rau)
        bune = []
        for f in [format] if format else FORMATE:
            for s in [scara] if scara else SCARI:
                p = _Plansa(self, vederi, c, sectiune, ascunse, f, s, date or {}, ad)
                if p.incape or scara:
                    bune.append(p)
                    break
            if bune and (format or scara and bune[-1].incape or not scara and bune[-1].s >= MINIM[f] - 1e-9):
                break
        if not bune:                             # nici la cea mai mica scara
            bune = [_Plansa(self, vederi, c, sectiune, ascunse, format or "A0", scara or SCARI[-1], date or {}, ad)]
        p = bune[-1]
        return p.deseneaza(), NS(scara=p.s, format=p.f, w=p.W, h=p.HH, note=p.avertismente, incape=p.incape, plansa=p)


class _Plansa(Adaosuri):
    """O asezare a vederilor pe hartie, la un format si o scara date. Tot ce este aici in mm este pe hartie; k = 1 / scara duce
    in unitatile desenului."""

    def __init__(self, d, vederi, cote, sectiune, ascunse, f, s, date, ad):
        self.d, self.vederi, self.cote, self.sect, self.asc = d, vederi, cote, sectiune, ascunse
        self.f, self.s, self.k, self.date = f, s, 1 / s, date
        self.W, self.HH = FORMATE[f]
        self.cadru = (20, 10, self.W - 10, self.HH - 10)
        self.ind = (self.W - 10 - INDICATOR[0], 10, self.W - 10, 10 + INDICATOR[1])
        self.avertismente = []
        self.ad, self.ob, self.tab, self.m, self.dwg2 = ad, [], None, None, None
        self.v = {k: self._masoara(k) for k in vederi if k != "izo"}
        self.incape = self._aseaza()

    # ---- cat loc cere fiecare vedere
    def _sir(self, val, zero, lung, jos):
        """Cum se cotaza o directie: [(valoarea, punctul)] si daca se scriu ca linii de cota sau in coordonate."""
        v = sorted(val.items())
        n = sum(abs(x - zero) > FAC for x, _p in v)
        coord = n > 4 or (zero > min([x for x, _p in v] or [zero]) + FAC and n > 1)
        if coord:
            loc = max(int(lung * self.s * 1.15 / (H * 1.6)), 6)
            if len(v) > loc:                     # nu incap toate: raman capetele si cele mai rare
                tari = [x for x in v if x[1][2]]
                rest = [x for x in v if not x[1][2]]
                v = sorted(tari + rest[:: max(math.ceil(len(rest) / max(loc - len(tari), 1)), 1)])
                self.avertismente.append("Nu au incaput toate cotele: mariti scara sau formatul.")
        return NS(v=v, coord=coord, zero=zero)

    def _masoara(self, k):
        d, c, v = self.d, self.cote[k], VEDERI[k]
        a = np.array([min(d.lim[0] @ u, d.lim[1] @ u) for u in (v.x, v.y)])
        b = np.array([max(d.lim[0] @ u, d.lim[1] @ u) for u in (v.x, v.y)])
        r = NS(nume=k, a=a, b=b, w=(b[0] - a[0]) * self.s, h=(b[1] - a[1]) * self.s, st=3.0, dr=3.0, jos=3.0, sus=3.0)
        z = self.ad.zero[k]
        for i, camp, lung in ((0, "x", r.w), (1, "y", r.h)):
            val = getattr(c, camp)
            if z.centru[i] and self.ad.cotat:        # centrul piesei rotunde, fata de originea aleasa
                val = {**val, round(float(c.zero[i]), 3): (*((c.zero[0], a[1]) if i == 0 else (a[0], c.zero[1])), False)}
            setattr(r, camp, self._sir(val, float(z.p[i]), lung * self.k, i == 0))
        r.taie = None
        if self.sect and k == d.T and d.T in self.vederi:                  # urma planului de sectiune
            r.taie = [np.array([(VEDERI[d.V].x * u + VEDERI[d.V].n * w) @ m for m in (v.x, v.y)]) for a1, b1, w in d.drum()
                      for u in (a1, b1)]
            r.oriz = abs(VEDERI[d.V].x @ v.x) > 0.5
            if r.oriz:
                r.st = r.dr = 14.0
            else:
                r.jos = r.sus = 14.0
        r.jos0, r.st0 = r.jos + (4 if r.jos < 5 else 0), r.st + (4 if r.st < 5 else 0)
        for s, camp in ((r.x, "jos"), (r.y, "st")):
            n = sum(abs(x - s.zero) > FAC for x, _p in s.v)
            if s.coord:
                s.lung = max(latime(nr(x - s.zero)) for x, _p in s.v) + 6
                setattr(r, camp, getattr(r, camp + "0") + s.lung + 2)
            elif n:
                setattr(r, camp, getattr(r, camp + "0") + n * PAS + 2)
        for s, cu, a1, b1, m0, m1 in ((r.x, "x", a[0], b[0], "st", "dr"), (r.y, "y", a[1], b[1], "jos", "sus")):
            if s.coord:                          # numerele departate pot iesi din dreptul piesei
                t = _departeaza(sorted({x for x, _p in s.v} | {s.zero}), H * 1.6 * self.k)
                setattr(r, m0, max(getattr(r, m0), (a1 - t[0]) * self.s + 2))
                setattr(r, m1, max(getattr(r, m1), (t[-1] - b1) * self.s + 2))
        # diametrele corpurilor de rotatie: pe partea opusa cotelor, cel mai mic langa piesa
        r.diam = sorted(c.diam, key=lambda q: q[2])
        n = [sum(q[3] == o for q in r.diam) for o in (True, False)]
        r.dr0, r.sus0 = max(r.dr, 6), max(r.sus, 6)
        if n[0]:
            r.dr = r.dr0 + n[0] * PAS + 3
        if n[1]:
            r.sus = r.sus0 + n[1] * PAS + 3
        r.nota0 = max(r.dr + (4 if r.taie is not None and r.oriz else 0), 9.0)
        if c.note:
            r.dr = r.nota0 + 6 + max(latime(t) for t, _g in c.note) + 2
            r.sus = max(r.sus, 5.0)
            r.inalt = len(c.note) * H * 2.2
            r.sus = max(r.sus, min(r.inalt - r.h, 60))
        if self.sect and k == d.V:
            r.sus += 9                           # titlul A-A
        return r

    # ---- locul vederilor (dispunerea europeana: de sus, sub cea din fata; din stanga, in dreapta ei)
    def _aseaza(self):
        x0, y0, x1, y1 = self.cadru
        v = self.v
        col = [[k for k in ("fata", "sus") if k in v], [k for k in ("stanga",) if k in v]]
        rand = [[k for k in ("fata", "stanga") if k in v], [k for k in ("sus",) if k in v]]
        ax = lambda ks, f: max((f(v[k]) for k in ks), default=0.0)
        cl = [NS(st=ax(c, lambda r: r.st), w=ax(c, lambda r: r.w), dr=ax(c, lambda r: r.dr)) for c in col]
        rd = [NS(sus=ax(c, lambda r: r.sus), h=ax(c, lambda r: r.h), jos=ax(c, lambda r: r.jos)) for c in rand]
        wt, ht = sum(c.st + c.w + c.dr for c in cl), sum(r.sus + r.h + r.jos for r in rd)
        lx, ly = x1 - x0 - wt, y1 - y0 - ht
        gx, gy = min(max(lx, 0) / 3, 18), min(max(ly, 0) / 3, 14)
        ok = lx >= 0 and ly >= 0
        self.loc = {}
        xc = x0 + gx + cl[0].st
        xs = [xc, xc + cl[0].w + cl[0].dr + (gx if col[0] else 0) + cl[1].st]
        yr = y1 - gy - rd[0].sus - rd[0].h
        ys = [yr, yr - rd[0].jos - (gy if rand[0] else 0) - rd[1].sus - rd[1].h]
        for k, r in v.items():
            i, j = int(k == "stanga"), int(k == "sus")
            self.loc[k] = (xs[i], ys[j] + (rd[j].h - r.h))
        ocup = [(self.loc[k][0] - r.st, self.loc[k][1] - r.jos, self.loc[k][0] + r.w + r.dr, self.loc[k][1] + r.h + r.sus) for k, r in v.items()]
        ocup.append(self.ind)
        for a in range(len(ocup)):
            for b in range(a):
                p, q = ocup[a], ocup[b]
                if p[0] < q[2] - 0.01 and q[0] < p[2] - 0.01 and p[1] < q[3] - 0.01 and q[1] < p[3] - 0.01:
                    ok = False
        ok = ok and all(o[0] >= x0 - 0.01 and o[1] >= y0 - 0.01 and o[2] <= x1 + 0.01 and o[3] <= y1 + 0.01 for o in ocup)
        self.izo = None
        if self.ad.tabel:
            ok = self._aseaza_tabel(ocup) and ok
            t = self.tab
            ocup.append((t.x - 2, t.y - t.h - 2, t.x + t.w + 2, t.y + 2))
        if "izo" in self.vederi:
            self._aseaza_izo(ocup)
        return ok

    def _aseaza_izo(self, ocup):
        """Vederea izometrica, in cel mai mare loc ramas liber; se micsoreaza daca nu incape."""
        a, b = _capete(self.d.linii("izo")[0])
        w, h = b - a
        best = (0.0, None, 0.0)
        for a0, b0, a1, b1 in adaosuri.spatii(self.cadru, ocup):
            s = min((a1 - a0 - 12) / w, (b1 - b0 - 12) / h, self.s)
            if s > best[0] + 1e-9 or abs(s - best[0]) < 1e-9 and best[1] and (a1 - a0) * (b1 - b0) < best[2]:
                best = (s, ((a0 + a1) / 2 - w * s / 2, (b0 + b1) / 2 - h * s / 2), (a1 - a0) * (b1 - b0))
        if best[1] and max(w, h) * best[0] >= 22:
            self.izo = NS(s=best[0], loc=best[1], a=a)
        else:
            self.avertismente.append("Vederea izometrica nu a incaput: alegeti un format mai mare.")

    # ======================================================== desenarea
    def _document(self):
        """Un DXF gol, cu straturile, liniile si stilurile plansei."""
        k = self.k
        d = ezdxf.new("R2010")
        d.units = 4
        d.header["$LTSCALE"], d.header["$DIMSCALE"], d.header["$LWDISPLAY"] = k, k, 1
        d.linetypes.add("AXA_CENTER", [12.0, 8.0, -1.5, 1.0, -1.5], description="Axa ____ _ ____")
        d.linetypes.add("ASCUNS_HIDDEN", [4.0, 2.8, -1.2], description="Linie ascunsa _ _ _")
        for n, c, g, lt in (("CONTUR", 7, 50, "CONTINUOUS"), ("AXE", 1, 18, "AXA_CENTER"), ("CONSTRUCTIE", 8, 25, "CONTINUOUS"),
                            ("COTE", 5, 18, "CONTINUOUS"), ("FILET", 3, 18, "CONTINUOUS"), ("SECTIUNE", 6, 18, "CONTINUOUS"),
                            ("TABEL", 7, 25, "CONTINUOUS"), ("TABEL_GAURI", 7, 18, "CONTINUOUS")):
            d.layers.add(n, color=c, linetype=lt, lineweight=g)
        d.styles.add("SCRIS", font=FONT)
        st = d.dimstyles.duplicate_entry("Standard", "COTE")
        for n, x in dict(dimscale=k, dimtxt=H, dimasz=2.5, dimexe=1.2, dimexo=0.8, dimgap=0.7, dimtad=1, dimdec=3, dimzin=8, dimdsep=44,
                         dimtih=0, dimtoh=0, dimtxsty="SCRIS", dimlfac=1.0, dimblk="", dimtix=0, dimtofl=1).items():
            st.dxf.set(n, x)
        return d

    def deseneaza(self):
        k = self.k
        d = self.dwg = self._document()
        self.m = d.modelspace()
        for v in self.v:
            self._vedere(v)
        if self.izo:
            i = self.izo
            f = i.s / self.s                     # la alta scara, se micsoreaza desenul insusi
            for e in self.d.linii("izo")[0]:
                self._linie(e, "CONSTRUCTIE", lambda q: (np.asarray(q) - i.a) * f + np.array(i.loc) * k, f)
        if self.tab:
            self._tabelul()
        for v in self.v:
            if self.ad.zero[v].pus or self.tab and any(r.k == v for r in self.ad.rand):
                self._semnul(v)
        for v in self.ad.rau:
            self.avertismente.append(f"Originea aleasa in vederea \"{VEDERI[v].text}\" nu mai este pe piesa: alegeti alta." if v in VEDERI else v)
        n = self.cote_mana(self.ad.cote)
        if n:
            self.avertismente.append(PIERDUTE % n)
        self._chenar()
        from ezdxf import zoom
        zoom.window(self.m, (0, 0), (self.W * k, self.HH * k))
        d.header["$EXTMIN"], d.header["$EXTMAX"] = (0, 0, 0), (self.W * k, self.HH * k, 0)
        return d

    def _linie(self, e, strat, f, marit=1.0, **at):
        at = dict(at, layer=strat)
        if e[0] == "L":
            self.m.add_line(f(e[1]), f(e[2]), dxfattribs=at)
        elif e[0] == "A" and e[4] - e[3] > 360 - 1e-6:
            self.m.add_circle(f(e[1]), e[2] * marit, dxfattribs=at)
        elif e[0] == "A":
            self.m.add_arc(f(e[1]), e[2] * marit, e[3], e[4], dxfattribs=at)
        else:
            self.m.add_lwpolyline([f(q) for q in e[1]], dxfattribs=at)

    def _text(self, t, p, h=H, strat="COTE", unghi=0.0, la="LEFT", latimea=None):
        """p pe hartie; latimea = cat loc are (textul lung se ingusteaza)."""
        from ezdxf.enums import TextEntityAlignment as A
        at = dict(layer=strat, style="SCRIS", rotation=unghi)
        if latimea and latime(t, h) > latimea:
            at["width"] = max(latimea / latime(t, h), 0.4)
        self.m.add_text(t, height=h * self.k, dxfattribs=at).set_placement((p[0] * self.k, p[1] * self.k), align=A[la])

    def _vedere(self, n):
        k, r, c, d = self.k, self.v[n], self.cote[n], self.d
        o = np.array(self.loc[n]) * k - r.a
        f = lambda q: np.asarray(q, float) + o
        taiat = self.sect and n == d.V
        vaz, asc, hasuri = d.linii(n, taiat)
        for e in vaz:
            self._linie(e, "CONTUR", f)
        if self.asc and not taiat:
            for e in asc:
                self._linie(e, "CONSTRUCTIE", f, linetype="ASCUNS_HIDDEN")
        for i, fete in enumerate(hasuri):
            for bucla in fete:
                h = self.m.add_hatch(dxfattribs={"layer": "SECTIUNE", "hatch_style": 0})
                h.set_pattern_fill("ANSI31", scale=0.8 * k * (1 + 0.3 * (i // 2)), angle=90 * (i % 2))
                for P in bucla:
                    h.paths.add_polyline_path([f(q) for q in P], is_closed=True)
        self._axele(n, f, taiat)
        if r.taie is not None:
            self._urma(r, f)
        if taiat:
            self._text("A - A", (self.loc[n][0] + r.w / 2, self.loc[n][1] + r.h + r.sus - 7), 5, "SECTIUNE", la="BOTTOM_CENTER")
        self._coteaza(r, c, f)

    def _axele(self, n, f, taiat):
        c, k = self.cote[n], self.k
        ax = lambda a, b: self.m.add_line(f(a), f(b), dxfattribs=dict(layer="AXE") if np.hypot(*(np.subtract(b, a))) > 14 * k else
                                          dict(layer="AXE", linetype="CONTINUOUS"))
        pus = {}
        for x, y, r in c.cruci:
            q = (round(x, 3), round(y, 3))
            pus[q] = max(pus.get(q, 0), r)
        for (x, y), r in pus.items():
            m = r + 2.5 * k
            ax((x - m, y), (x + m, y))
            ax((x, y - m), (x, y + m))
        for x, y, r in c.cercuri:
            self.m.add_circle(f((x, y)), r, dxfattribs={"layer": "AXE"})
        for x, y, r in c.filete:
            self.m.add_arc(f((x, y)), r, 280, 550, dxfattribs={"layer": "FILET"})
        lin, v = {}, VEDERI[n]
        for P, g in c.axe:
            if taiat and not any(abs(float(g.a @ v.n) - w) < 1e-3 and a - 1e-6 <= float(g.a @ v.x) <= b + 1e-6 for a, b, w in self.d.drum()) \
                    and g.fel != "rev":
                continue                         # gaura nu este in planul sectiunii
            if not taiat and not self.asc and g.fel == "gol":
                continue
            oriz = abs(P[1][0] - P[0][0]) > abs(P[1][1] - P[0][1])
            i = 0 if oriz else 1
            lin.setdefault((oriz, round(float(P[0][1 - i]), 3)), []).extend([float(P[0][i]), float(P[1][i])])
            op = g.s["op"]
            if taiat and g.fel == "gol" and op["fel"] == "surub" and op.get("surub") in (None, "tarod"):
                R = float(op["filet"]) / 2
                for s in (-R, R):
                    w = np.array([0, s]) if oriz else np.array([s, 0])
                    self.m.add_line(f(P[0] + w), f(P[1] + w), dxfattribs={"layer": "FILET"})
        for (oriz, x), u in lin.items():
            a, b = min(u) - 3 * k, max(u) + 3 * k
            ax((a, x), (b, x)) if oriz else ax((x, a), (x, b))

    def _urma(self, r, f):
        """Urma planului de sectiune, cu sageti si litere."""
        k, P = self.k, [np.array(q) for q in r.taie]
        i = 0 if r.oriz else 1
        s = 1 if P[-1][i] > P[0][i] else -1
        P[0][i] = (r.a if s > 0 else r.b)[i] - s * 9 * k
        P[-1][i] = (r.b if s > 0 else r.a)[i] + s * 9 * k
        Q = [P[0]] + [q for a, q in zip(P, P[1:]) if np.hypot(*(q - a)) > 1e-6]
        self.m.add_lwpolyline([f(q) for q in Q], dxfattribs={"layer": "SECTIUNE", "linetype": "AXA_CENTER"})
        gros = lambda a, b: self.m.add_line(f(a), f(b), dxfattribs={"layer": "SECTIUNE", "lineweight": 50})
        for j, q in enumerate(Q[1:-1], 1):       # la fiecare cot, colt ingrosat
            for w in (Q[j - 1], Q[j + 1]):
                L = np.hypot(*(w - q))
                gros(q, q + (w - q) * min(4 * k / L, 0.45))
        priv = -VEDERI[self.d.V].n
        v = np.array([priv @ VEDERI[self.d.T].x, priv @ VEDERI[self.d.T].y])
        for q, u in ((Q[0], Q[1] - Q[0]), (Q[-1], Q[-2] - Q[-1])):
            u = u / np.hypot(*u)
            gros(q, q + u * 6 * k)
            a = q + u * 1.5 * k
            self._sageata(f(a), f(a + v * 7 * k), "SECTIUNE")
            t = (f(a) + v * 3.5 * k - u * 3.4 * k) * self.s
            self._text("A", t, 4, "SECTIUNE", la="MIDDLE_CENTER")

    def _sageata(self, a, b, strat, L=2.5):
        """Linie de la a la b, cu varful in b."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        u = (b - a) / max(np.hypot(*(b - a)), 1e-9)
        n = np.array([-u[1], u[0]]) * L * self.k / 6
        g = b - u * L * self.k
        self.m.add_line(a, g, dxfattribs={"layer": strat})
        self.m.add_solid([b, g + n, g - n], dxfattribs={"layer": strat})

    def _coteaza(self, r, c, f):
        k = self.k
        for s, oriz in ((r.x, True), (r.y, False)):
            v = [(x, p) for x, p in s.v if s.coord or abs(x - s.zero) > FAC]
            if not v:
                continue
            i = 0 if oriz else 1
            marg = r.a[1 - i] - (r.jos0 if oriz else r.st0) * k      # de aici incep cotele, spre afara
            if s.coord:
                if not any(abs(x - s.zero) < FAC for x, _p in v):
                    v.append((s.zero, (s.zero, r.a[1], True) if oriz else (r.a[0], s.zero, True)))
                self._coordonate(s, sorted(v), oriz, marg, f, r.nume)
                continue
            for j, (x, p) in enumerate(sorted(v, key=lambda t: abs(t[0] - s.zero))):
                cheie = "x" if oriz else "y", r.nume, round(x, 3)
                if self._scos(*cheie):
                    continue
                q = marg - (j + 0.5) * PAS * k
                a, b = [s.zero, r.a[1]] if oriz else [r.a[0], s.zero], list(p[:2])
                b[i] = x
                self._cota(f(a), f(b), f((x, q) if oriz else (q, x)), oriz, cheie=cheie)
        ns = [0, 0]
        for x, y, raza, oriz in r.diam:          # oriz = axa este orizontala, cota este verticala
            j = 0 if oriz else 1
            q = r.b[j] + ((r.dr0 if oriz else r.sus0) + (ns[j] + 0.5) * PAS) * k
            ns[j] += 1
            cheie = "d", r.nume, round(2 * raza, 3)
            if self._scos(*cheie):
                continue
            a, b = ((x, y - raza), (x, y + raza)) if oriz else ((x - raza, y), (x + raza, y))
            self._cota(f(a), f(b), f((q, y) if oriz else (x, q)), not oriz, "Ø<>", cheie)
        self._note(r, c, f)

    def _cota(self, a, b, loc, oriz, text="<>", cheie=None):
        d = self.m.add_linear_dim(base=tuple(loc), p1=tuple(a), p2=tuple(b), angle=0 if oriz else 90, text=text, dimstyle="COTE",
                                  dxfattribs={"layer": "COTE"})
        i, k = (0 if oriz else 1), self.k
        w = latime(text.replace("<>", nr(abs(b[i] - a[i])))) * k
        q = np.array(loc, float)
        q[i] = (a[i] + b[i]) / 2
        if abs(b[i] - a[i]) < w + 1.5 * k:       # numarul nu incape intre sageti: langa ele, spre capatul de la zero
            q[i], q[1 - i] = min(a[i], b[i]) - 6 * k - w / 2, loc[1 - i] + (1 if oriz else -1) * (H / 2 + 0.7) * k
            d.set_location(tuple(q))
        d.render()
        A, B, u = np.array(loc, float), np.array(loc, float), np.eye(2)[i] * w / 2
        A[i], B[i] = a[i], b[i]
        self._ob(cheie, (A * self.s, B * self.s, 1.2), ((q - u) * self.s, (q + u) * self.s, H))

    def _coordonate(self, s, v, oriz, marg, f, nume):
        """Cotare in coordonate: fiecare valoare, de la zero; numerele apropiate se departeaza intre ele."""
        k, pas = self.k, H * 1.6 * self.k
        t = _departeaza([x for x, _p in v], pas)
        for (x, p), y in zip(v, t):
            cheie = "x" if oriz else "y", nume, round(x, 3)
            if self._scos(*cheie):
                continue
            m = marg + 3 * k
            a = (x, p[1]) if oriz else (p[0], x)
            P = [a, (x, m), (y, m - 3 * k), (y, m - 4 * k)] if oriz else [a, (m, x), (m - 3 * k, y), (m - 4 * k, y)]
            u = np.subtract(P[1], a)
            P[0] = np.array(a) + u / max(np.hypot(*u), 1e-9) * 0.8 * k
            self.m.add_lwpolyline([f(q) for q in P], dxfattribs={"layer": "COTE"})
            z = f((y, m - 4.6 * k) if oriz else (m - 4.6 * k, y)) * self.s
            self._text(nr(x - s.zero), z, unghi=90 if oriz else 0, la="MIDDLE_RIGHT")
            L = np.array([0, latime(nr(x - s.zero))] if oriz else [latime(nr(x - s.zero)), 0])
            P = [f(q) * self.s for q in P]
            self._ob(cheie, *((a, b, 0.8) for a, b in zip(P, P[1:])), (z, z - L, H * 0.7))

    def _note(self, r, c, f):
        """Notele gaurilor si razelor, in dreapta vederii, cu linie de indicatie."""
        if not c.note:
            return
        k, x = self.k, r.b[0] + r.nota0 * self.k
        note = sorted(((np.array([q[:2] for q in g]), g, t) for t, g in c.note), key=lambda n: n[0][int(n[0][:, 0].argmax()), 1])
        ys = _departeaza([n[0][int(n[0][:, 0].argmax()), 1] + 5 * k for n in note], H * 2.2 * k)
        sus = r.b[1] + (r.sus - 4) * k
        if ys[-1] > sus:                         # sa nu iasa din locul vederii
            ys = [y - (ys[-1] - sus) for y in ys]
        drum = {(i, j): self._pe_unde(n[0], (x, y), r, c) for i, n in enumerate(note) for j, y in enumerate(ys)}
        lung = np.array([[drum[i, j][0] for j in range(len(ys))] for i in range(len(note))])
        loc, schimbat = list(range(len(note))), True
        while schimbat:                          # locurile notelor: suma liniilor cat mai mica, deci fara incrucisari
            schimbat = False
            for i in range(len(note)):
                for j in range(i):
                    if lung[i, loc[j]] + lung[j, loc[i]] < lung[i, loc[i]] + lung[j, loc[j]] - 1e-6:
                        loc[i], loc[j], schimbat = loc[j], loc[i], True
        for i, (Q, g, t) in enumerate(note):
            q, y = g[drum[i, loc[i]][1]], ys[loc[i]]
            cheie = "n", r.nume, t
            if self._scos(*cheie):
                continue
            c0, u = np.array(q[:2]), np.array([x, y]) - np.array(q[:2])
            u = u / np.hypot(*u)
            if t.split(" x ")[-1][0] == "R" and len(q) > 4 and not q[3]:             # arcul: sageata in mijlocul lui
                a = np.array(q[4])
            elif q[2]:
                a = c0 + u * q[2]
            else:                                # contur: punctul lui dinspre nota
                P = np.column_stack([q[3] @ VEDERI[r.nume].x, q[3] @ VEDERI[r.nume].y])
                a = P[int(np.argmin(np.hypot(*(P - (x, y)).T)))]
            self._sageata(f((x, y)), f(a), "COTE")
            L = latime(t)
            self.m.add_line(f((x, y)), f((x + (6 + L) * k, y)), dxfattribs={"layer": "COTE"})
            self._text(t, f((x + 4 * k, y + 0.8 * k)) * self.s)
            z = f((x, y)) * self.s
            self._ob(cheie, (z, f(a) * self.s, 0.8), (z, z + (6 + L, 0), H))

    def _pe_unde(self, Q, p, r, c):
        """Care dintre gaurile Q se arata cu linia de indicatie din p: aproape, fara a trece prin alte gauri sau prin litera A.
        -> (lungimea, marita cu ce s-ar taia; a cata gaura)."""
        p, k = np.array(p), self.k
        L = np.hypot(*(Q - p).T)
        B = np.array([(*q[:2], q[2]) for q in c.cruci] or [(1e9, 1e9, 0.0)])
        d = Q - p
        t = np.clip(((B[None, :, :2] - p) * d[:, None]).sum(axis=2) / np.maximum((d ** 2).sum(axis=1), 1e-12)[:, None], 0, 1)
        dist = np.hypot(*np.moveaxis(p + t[..., None] * d[:, None] - B[None, :, :2], 2, 0))
        alta = np.hypot(*np.moveaxis(Q[:, None] - B[None, :, :2], 2, 0)) > 1e-3
        cost = L + 12 * k * ((dist < B[:, 2]) & alta).sum(axis=1)
        if r.taie is not None and r.oriz:        # litera din dreapta a urmei de sectiune
            P = np.array(r.taie)
            a = np.array([r.b[0] + 9 * k, P[int(P[:, 0].argmax()), 1]]) + [1.5 * k, 3.5 * k * (1 if -VEDERI[self.d.V].n @ VEDERI[r.nume].y > 0 else -1)]
            t = np.clip(((a - p) * d).sum(axis=1) / np.maximum((d ** 2).sum(axis=1), 1e-12), 0, 1)
            cost = cost + 30 * k * (np.hypot(*(p + t[:, None] * d - a).T) < 4.5 * k)
        i = int(cost.argmin())
        return float(cost[i]), i

    # ---- chenarul si indicatorul
    def _chenar(self):
        k = self.k
        L = lambda x0, y0, x1, y1, g=25: self.m.add_line((x0 * k, y0 * k), (x1 * k, y1 * k), dxfattribs={"layer": "TABEL", "lineweight": g})

        def cutie(x0, y0, x1, y1, g=25):
            for a in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
                L(*a, g)
        cutie(0, 0, self.W, self.HH, 13)
        cutie(*self.cadru, 50)
        x0, y0, x1, y1 = self.ind
        cutie(x0, y0, x1, y1, 50)
        a, b, h = x0 + 62, x1 - 42, INDICATOR[1] / 5
        L(a, y0, a, y1)
        L(b, y0, b, y1)
        L(x0 + 22, y0, x0 + 22, y1)
        for i in range(1, 5):
            L(x0, y0 + i * h, a, y0 + i * h)
            L(b, y0 + i * h, x1, y0 + i * h)
        L(a, y0 + 2 * h, b, y0 + 2 * h)
        t = self.date
        masa = t.get("masa")
        for i, (n, x) in enumerate((("Desenat", t.get("desenat", "")), ("Verificat", ""), ("Data", t.get("data", "")),
                                    ("Material", t.get("material", "")), ("Masa", f"{nr(masa, 3 if masa < 10 else 1)} kg" if masa else ""))):
            y = y1 - (i + 0.5) * h
            self._text(n, (x0 + 1.5, y), 2.2, "TABEL", la="MIDDLE_LEFT")
            self._text(x, (x0 + 23.5, y), 2.5, "TABEL", la="MIDDLE_LEFT", latimea=a - x0 - 25)
        self._text("Denumirea", (a + 1.5, y1 - 3), 1.8, "TABEL", la="MIDDLE_LEFT")
        self._text(t.get("denumire", ""), ((a + b) / 2, y0 + 3.4 * h), 5, "TABEL", la="MIDDLE_CENTER", latimea=b - a - 4)
        self._text("Desen nr.", (a + 1.5, y0 + 2 * h - 3), 1.8, "TABEL", la="MIDDLE_LEFT")
        self._text(t.get("numar", ""), ((a + b) / 2, y0 + 0.85 * h), 4, "TABEL", la="MIDDLE_CENTER", latimea=b - a - 4)
        for i, (n, x) in enumerate((("Scara", text_scara(self.s)), ("Format", self.f), ("Plansa", "1 / 1"), ("Cote", "mm"))):
            y = y1 - (i + 0.5) * h
            self._text(n, (b + 1.5, y), 2.2, "TABEL", la="MIDDLE_LEFT")
            self._text(x, (x1 - 13, y), 3, "TABEL", la="MIDDLE_CENTER")
        # semnul dispunerii europene: trunchiul de con si vederea lui din stanga
        x, y, m = b + 11, y0 + h / 2, dict(layer="TABEL")
        p = lambda *q: (q[0] * k, q[1] * k)
        self.m.add_lwpolyline([p(x - 4, y - 1.3), p(x + 4, y - 2.6), p(x + 4, y + 2.6), p(x - 4, y + 1.3)], close=True, dxfattribs=m)
        for q in (1.3, 2.6):
            self.m.add_circle(p(x + 14, y), q * k, dxfattribs=m)
        ax = dict(layer="AXE", linetype="CONTINUOUS")
        for q in ((x - 6, y, x + 6, y), (x + 10.5, y, x + 17.5, y), (x + 14, y - 3.4, x + 14, y + 3.4)):
            self.m.add_line(p(*q[:2]), p(*q[2:]), dxfattribs=ax)


def _are_curbe(p):
    return any(e["t"] == "S" for e in p.lant) or any(_din_curba(p, i) for i in p.idx)


def _din_curba(p, i):
    """Elementul i este o bucata dintr-o elipsa sau curba spline trecuta in arce? (`profile.numai_arce`)"""
    return round(math.floor(i) + 0.001, 3) in p.idx


def _departeaza(v, pas):
    """Locurile numerelor (ordonate) cat mai aproape de valorile lor, dar la cel putin `pas` unul de altul."""
    g = []                                       # grupe: [suma locurilor dorite ale primului, cate sunt, primele valori]
    for x in v:
        g.append([x, 1])
        while len(g) > 1 and g[-2][0] / g[-2][1] + g[-2][1] * pas > g[-1][0] / g[-1][1]:
            s, n = g.pop()
            g[-1][0] += s - n * g[-1][1] * pas
            g[-1][1] += n
    return [s / n + i * pas for s, n in g for i in range(n)]
