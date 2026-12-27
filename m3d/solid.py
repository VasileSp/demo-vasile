"""Corpuri solide exacte (OpenCASCADE prin OCP): extrudare, volum, triangulare pentru afisare, export STEP."""
import copy
import math

import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeVertex,
                                BRepBuilderAPI_MakeWire, BRepBuilderAPI_Transform)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle, BRepOffsetAPI_ThruSections
from OCP.BRep import BRep_Builder
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
from OCP.BRepTools import BRepTools
from OCP.collections import Array1_double, Array1_gp_Pnt, Array1_int, List_TopoDS_Shape
from OCP.GC import GC_MakeArcOfCircle
from OCP.GCPnts import GCPnts_TangentialDeflection
from OCP.Geom import Geom_BSplineCurve
from OCP.GeomAbs import GeomAbs_CurveType, GeomAbs_SurfaceType
from OCP.gp import gp_Ax1, gp_Ax2, gp_Ax3, gp_Circ, gp_Dir, gp_Pln, gp_Pnt, gp_Trsf, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_ReturnStatus
from OCP.IMeshTools import IMeshTools_MeshAlgoType, IMeshTools_Parameters
from OCP.Interface import Interface_Static
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.STEPControl import STEPControl_StepModelType, STEPControl_Writer
from OCP.TopAbs import TopAbs_Orientation, TopAbs_ShapeEnum
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound


class EroareSolid(Exception):
    """Mesaj pentru utilizator."""


# ------------------------------------------------------------ planul desenului
class Plan:
    """Plan de lucru: origine, axele X si Y ale desenului si normala, in coordonatele piesei.
    ref = "XY" | "XZ" | "YZ" sau id-ul operatiei `plan`; axe = numele axelor lui; axa = (numele, directia) pe care se
    masoara cota lui."""
    AXE = {"XY": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
           "XZ": ((1, 0, 0), (0, 0, 1), (0, -1, 0)),
           "YZ": ((0, 1, 0), (0, 0, 1), (1, 0, 0))}
    AXA_COTA = {"XY": ("Z", (0, 0, 1)), "XZ": ("Y", (0, 1, 0)), "YZ": ("X", (1, 0, 0))}

    def __init__(self, nume="XY", cota=0.0, dx=0.0, dy=0.0):
        self.nume, self.ref, self.axe = nume, nume, tuple(nume)
        self.x, self.y, self.n = (np.array(v, float) for v in self.AXE[nume])
        self.axa = (self.AXA_COTA[nume][0], np.array(self.AXA_COTA[nume][1], float))
        self.o = self.axa[1] * cota + self.x * dx + self.y * dy

    @classmethod
    def facut(cls, o):
        """Planul unei operatii `plan`: paralel cu unul standard, inclinat in jurul unei axe a lui sau pe o suprafata."""
        if o["fel"] == "suprafata":
            a = o["asezare"]
            p = cls(a["std"], a["cota"]) if "std" in a else cls()
            if "std" not in a:
                p.o, p.x, p.y = (np.array(a[k], float) for k in ("o", "x", "y"))
                p.n = np.cross(p.x, p.y)
                p.axe, p.axa = ("X'", "Y'"), ("N", p.n)
            p.ref, p.nume = o["id"], o["nume"]
            return p
        p = cls(o["baza"], o["cota"])
        p.ref, p.nume = o["id"], o["nume"]
        if o["fel"] == "inclinat":
            u, c, s = o["axa"] == "x", math.cos(math.radians(o["unghi"])), math.sin(math.radians(o["unghi"]))
            w = p.y if u else p.x                # axa care se ridica; unghi > 0 = spre + pe axa cotei
            p.o = p.o + w * o["loc"]
            w = w * c + p.axa[1] * s
            p.x, p.y = (p.x, w) if u else (w, p.y)
            p.n = np.cross(p.x, p.y)
            p.axe = (p.axe[0], p.axe[1] + "'") if u else (p.axe[0] + "'", p.axe[1])
            p.axa = ("N", p.n)
        return p

    @property
    def cheie(self):
        return tuple(np.round(np.concatenate([self.o, self.x, self.y]), 12).tolist())

    def cu(self, cota=0.0, dx=0.0, dy=0.0):
        """Acelasi plan, cu cota si cu originea desenului mutate."""
        p = copy.copy(self)
        p.o = self.o + self.axa[1] * cota + self.x * dx + self.y * dy
        return p

    def paralel(self, alt):
        """Aceeasi directie a axelor?"""
        return bool(self.x @ alt.x > 1 - 1e-9 and self.y @ alt.y > 1 - 1e-9)

    def coplanar(self, alt):
        return bool(abs(self.n @ alt.n) > 1 - 1e-9 and abs((alt.o - self.o) @ self.n) < 1e-6)

    def mutat(self, d):
        """Acelasi plan, deplasat cu d dupa normala."""
        p = copy.copy(self)
        p.o = self.o + self.n * d
        return p

    def p3(self, P):
        """Puncte 2D (N x 2) -> 3D (N x 3)."""
        P = np.asarray(P, float).reshape(-1, 2)
        return self.o + P[:, :1] * self.x + P[:, 1:2] * self.y

    def p2(self, q):
        d = np.asarray(q, float) - self.o
        return float(d @ self.x), float(d @ self.y)


def _pnt(plan, p):
    return gp_Pnt(*(float(v) for v in plan.p3([p])[0]))


def _dir(v):
    return gp_Dir(float(v[0]), float(v[1]), float(v[2]))


# ------------------------------------------------------------ profil -> fata
def _muchie(plan, el, va, vb):
    t = el["t"]
    if t == "C":
        ax = gp_Ax2(_pnt(plan, el["c"]), _dir(plan.n), _dir(plan.x))
        return BRepBuilderAPI_MakeEdge(gp_Circ(ax, el["r"])).Edge()
    if t == "L":
        return BRepBuilderAPI_MakeEdge(va, vb).Edge()
    if t == "A":
        n = plan.n if el["ccw"] else -plan.n
        c = gp_Circ(gp_Ax2(_pnt(plan, el["c"]), _dir(n), _dir(plan.x)), el["r"])
        crv = GC_MakeArcOfCircle(c, _pnt(plan, el["a"]), _pnt(plan, el["b"]), True).Value()
    else:
        crv = _bspline(plan, el)
    if va is None:
        return BRepBuilderAPI_MakeEdge(crv).Edge()
    mk = BRepBuilderAPI_MakeEdge(crv, va, vb)
    if not mk.IsDone():
        raise EroareSolid("Un element al profilului nu poate fi transformat in muchie.")
    return mk.Edge()


def _bspline(plan, el):
    P = plan.p3(el["P"])
    pol = Array1_gp_Pnt(1, len(P))
    for i, p in enumerate(P, 1):
        pol.SetValue(i, gp_Pnt(*(float(v) for v in p)))
    un, mu = [], []
    for u in el["U"]:
        if un and abs(u - un[-1]) <= 1e-9 * max(1.0, abs(u)):
            mu[-1] += 1
        else:
            un.append(u)
            mu.append(1)
    kn, ml = Array1_double(1, len(un)), Array1_int(1, len(un))
    for i, (u, m) in enumerate(zip(un, mu), 1):
        kn.SetValue(i, float(u))
        ml.SetValue(i, int(m))
    if el["W"]:
        w = Array1_double(1, len(el["W"]))
        for i, v in enumerate(el["W"], 1):
            w.SetValue(i, float(v))
        return Geom_BSplineCurve(pol, w, kn, ml, el["deg"], False)
    return Geom_BSplineCurve(pol, kn, ml, el["deg"], False)


def _contur(profil, plan):
    if not profil.valid:
        raise EroareSolid("Conturul profilului se intersecteaza singur si nu poate fi extrudat.")
    lant = profil.lant
    wb = BRepBuilderAPI_MakeWire()
    if len(lant) == 1:
        wb.Add(_muchie(plan, lant[0], None, None))
    else:
        cap = [(e["P"][0] if e["t"] == "S" else e["a"]) for e in lant]
        vs = []
        for p in cap:
            v = BRepBuilderAPI_MakeVertex(_pnt(plan, p)).Vertex()
            vs.append(v)
        for i, e in enumerate(lant):
            wb.Add(_muchie(plan, e, vs[i], vs[(i + 1) % len(vs)]))
    if not wb.IsDone() or not wb.Wire().Closed():
        raise EroareSolid("Profilul nu formeaza un contur inchis.")
    return wb.Wire()


def fata(profil, plan):
    pln = gp_Pln(gp_Ax3(gp_Pnt(*(float(v) for v in plan.o)), _dir(plan.n), _dir(plan.x)))
    mf = BRepBuilderAPI_MakeFace(pln, _contur(profil, plan), True)
    if not mf.IsDone():
        raise EroareSolid("Profilul nu poate fi transformat in suprafata.")
    return mf.Face()


def extrude(profil, plan, dist, sens="+"):
    """Prisma din profil. sens: "+" = dupa normala planului, "-" = invers, "=" = simetric fata de plan."""
    if not dist > 0:
        raise EroareSolid("Distanta trebuie sa fie mai mare decat 0.")
    f = fata(profil, plan)
    v = plan.n * (dist if sens != "-" else -dist)
    if sens == "=":
        t = gp_Trsf()
        t.SetTranslation(gp_Vec(*(float(x) for x in -v / 2)))
        f = f.Moved(TopLoc_Location(t))
    s = BRepPrimAPI_MakePrism(f, gp_Vec(*(float(x) for x in v))).Shape()
    if not valid(s):
        raise EroareSolid("Corpul rezultat nu este valid.")
    return s


def prisme(bucati, dist, sens):
    """Literele unui text, in planul XY: cate o prisma pentru fiecare bucata [conturul, golurile...] (vezi litere.py)."""
    plan, out = Plan(), []
    pln = gp_Pln(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0)))
    for b in bucati:
        mf = BRepBuilderAPI_MakeFace(pln, _contur(b[0], plan), True)
        for g in b[1:]:
            mf.Add(TopoDS.Wire(_contur(g, plan).Reversed()))
        out.append(BRepPrimAPI_MakePrism(mf.Face(), gp_Vec(0, 0, dist if sens == "+" else -dist)).Shape())
    return out


def scris(corp, litere, relief, v):
    """Corpul cu literele gravate (scazute) sau in relief (adaugate); v = volumul literelor."""
    v0 = volum(corp)
    c = (BRepAlgoAPI_Fuse if relief else BRepAlgoAPI_Cut)()
    for f, forme in ((c.SetArguments, [corp]), (c.SetTools, litere)):
        ls = List_TopoDS_Shape()
        for x in forme:
            ls.Append(x)
        f(ls)
    c.SetRunParallel(True)
    c.Build()
    b = list(_exploreaza(c.Shape(), TopAbs_ShapeEnum.TopAbs_SOLID)) if c.IsDone() else []
    if not b:
        raise EroareSolid("Textul nu a putut fi pus pe corp.")
    if len(b) > 1:
        raise EroareSolid("Textul iese din suprafata: literele din afara ei nu ating corpul." if relief else
                          f"Textul ar taia corpul in {len(b)} bucati: micsorati adancimea.")
    if abs(volum(b[0]) - v0) <= 1e-6 * v:
        raise EroareSolid("Textul nu atinge corpul: mutati-l pe suprafata.")
    if not valid(b[0]):
        raise EroareSolid("Corpul rezultat dupa text nu este valid: incercati alt font sau alta adancime.")
    return b[0]


def valid(s):
    return BRepCheck_Analyzer(s, True, True).IsValid()       # pe mai multe fire: de cateva ori mai iute la piesele mari


def rotatie(p, d, u):
    """Matricea rotirii cu u [grade] in jurul axei prin p, cu directia (unitara) d."""
    a = math.radians(u)
    K = np.array([[0, -d[2], d[1]], [d[2], 0, -d[0]], [-d[1], d[0], 0]], float)
    M = np.eye(4)
    M[:3, :3] = np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K
    M[:3, 3] = p - M[:3, :3] @ p
    return M


def revolve(profil, plan, p, d, u0, unghi):
    """Corpul facut de profil, rotit in jurul axei (p, d) din planul lui, de la u0 pe unghiul dat [grade]."""
    f = fata(profil, plan)
    if u0:
        f = mutat(f, rotatie(p, d, u0))
    ax = gp_Ax1(gp_Pnt(*(float(v) for v in p)), _dir(d))
    m = BRepPrimAPI_MakeRevol(f, ax) if unghi >= 360 else BRepPrimAPI_MakeRevol(f, ax, math.radians(unghi))
    if not m.IsDone():
        raise EroareSolid("Profilul nu poate fi rotit in jurul acestei axe.")
    s = m.Shape()
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(s, g)
    if g.Mass() < 0:
        s = s.Reversed()
    b = list(_exploreaza(s, TopAbs_ShapeEnum.TopAbs_SOLID))
    if len(b) != 1 or not valid(b[0]):
        raise EroareSolid("Corpul rezultat nu este valid.")
    return b[0]


def con(p0, p1, plan, h, sens, unghi):
    """Corpul cu pereti inclinati dintre profilul p0 (in plan) si p1 (acelasi profil largit, la distanta h).
    unghi [grade] > 0 = se largeste. Fetele sunt plane si conuri exacte."""
    v = plan.n * (1 if sens == "+" else -1)
    if p0.lant[0]["t"] == "C":
        ax = gp_Ax2(_pnt(plan, p0.lant[0]["c"]), _dir(v), _dir(plan.x))
        return BRepPrimAPI_MakeCone(ax, p0.lant[0]["r"], p1.lant[0]["r"], h).Shape()
    from .profile import largit                 # verificare: volumul exact, din ariile sectiunilor
    m = largit(p0, h / 2 * math.tan(math.radians(unghi)))
    ref = h / 6 * (p0.arie + 4 * m.arie + p1.arie)
    for f in (_con_inclinat, _con_riglat):      # a doua cale: racordari aproape tangente, unde prima nu reuseste
        try:
            s = f(p0, p1, plan, h, sens, unghi)
        except Exception:                       # OCC arunca erori proprii
            continue
        if s is not None and valid(s) and abs(volum(s) - ref) <= 1e-4 * ref + 1e-6:
            return s
    raise EroareSolid("Peretii golului nu pot fi inclinati cu acest unghi la forma aceasta.")


def _con_inclinat(p0, _p1, plan, h, sens, unghi):
    s = extrude(p0, plan, h, sens)
    pl = gp_Pln(gp_Pnt(*(float(x) for x in plan.o)), _dir(plan.n))
    d = BRepOffsetAPI_DraftAngle(s)
    for f, k in zip(list(_exploreaza(s, TopAbs_ShapeEnum.TopAbs_FACE)), fete(s)):
        if k is None or abs(k[1] @ plan.n) < 0.5:
            d.Add(TopoDS.Face(f), _dir(plan.n * (1 if sens == "+" else -1)), math.radians(-unghi), pl, True)
            if not d.AddDone():
                return None
    d.Build()
    return d.Shape() if d.IsDone() else None


def _con_riglat(p0, p1, plan, h, sens, _unghi):
    t = BRepOffsetAPI_ThruSections(True, True, 1e-7)
    t.CheckCompatibility(False)
    for p, pl in ((p0, plan), (p1, plan.mutat(h if sens == "+" else -h))):
        t.AddWire(_contur(p, pl))
    t.Build()
    s = t.Shape() if t.IsDone() else None
    return s.Reversed() if s is not None and volum(s) < 0 else s


def _curata(s, mesaj):
    """Uneste fetele aflate pe aceeasi suprafata; pastreaza corpul nesimplificat daca nu se poate."""
    try:
        u = ShapeUpgrade_UnifySameDomain(s, True, True, False)
        u.Build()
        n = list(_exploreaza(u.Shape(), TopAbs_ShapeEnum.TopAbs_SOLID))
        if len(n) == 1 and valid(n[0]) and abs(volum(n[0]) - volum(s)) <= 1e-6 * volum(s):
            return n[0]
    except Exception:                           # OCC arunca erori proprii; corpul nesimplificat este bun
        pass
    if not valid(s):
        raise EroareSolid(mesaj)
    return s


def scade_multe(corp, grupe):
    """Corpul fara toate uneltele, taiate odata; None daca nu iese curat (se incearca atunci pe rand).
    grupe = uneltele fiecarui gol: fiecare gol trebuie sa taie ceva."""
    c = BRepAlgoAPI_Cut()
    for f, forme in ((c.SetArguments, [corp]), (c.SetTools, [u for g in grupe for u in g])):
        ls = List_TopoDS_Shape()
        for x in forme:
            ls.Append(x)
        f(ls)
    c.SetRunParallel(True)
    c.Build()
    if not c.IsDone():
        return None
    b = list(_exploreaza(c.Shape(), TopAbs_ShapeEnum.TopAbs_SOLID))
    if len(b) != 1 or not all(any(not c.IsDeleted(f) for u in g for f in _exploreaza(u, TopAbs_ShapeEnum.TopAbs_FACE))
                              for g in grupe):
        return None
    try:
        return _curata(b[0], "")
    except EroareSolid:
        return None


def scade(corp, unelte):
    """Corpul fara uneltele date (golurile)."""
    v0, rau = volum(corp), None
    # treptele unui gol conic se intalnesc cu abateri foarte mici: daca taierea exacta nu da un corp valid, cu toleranta
    for tol in (0.0, 2e-4, 1e-4, 1e-5, 1e-3) if len(unelte) > 1 else (0.0,):
        c = BRepAlgoAPI_Cut()
        for f, forme in ((c.SetArguments, [corp]), (c.SetTools, unelte)):
            ls = List_TopoDS_Shape()
            for x in forme:
                ls.Append(x)
            f(ls)
        if tol:
            c.SetFuzzyValue(tol)
        c.Build()
        if not c.IsDone():
            rau = rau or EroareSolid("Golul nu a putut fi facut.")
            continue
        b = list(_exploreaza(c.Shape(), TopAbs_ShapeEnum.TopAbs_SOLID))
        if not b:
            raise EroareSolid("Golul ar sterge tot corpul.")
        if len(b) > 1:
            raise EroareSolid(f"Golul ar taia corpul in {len(b)} bucati.")
        if v0 - volum(b[0]) <= 1e-9 * v0:
            raise EroareSolid("Golul nu intalneste corpul in directia aleasa.")
        try:
            return _curata(b[0], "Corpul rezultat dupa gol nu este valid.")
        except EroareSolid as e:
            rau = rau or e
    raise rau


def adancime(P, b, T, plan, sens):
    """Cat se intinde corpul de la plan in directia golului; T = pozitia planului (montaj).
    P, b = `puncte`, `bombate`: cutia de incadrare OCC poate fi mai mare decat corpul."""
    v = T[:3, :3] @ plan.n * (1 if sens == "+" else -1)
    return departe(P, b, v) - float((T[:3, :3] @ plan.o + T[:3, 3]) @ v)


def puncte(s):
    """Punctele muchiilor corpului. Ajung pentru intinderea lui in orice directie cand toate fetele sunt plane sau riglate
    (cilindri, conuri, extrudari): cel mai departe ajung pe marginea lor. Fara triangulare: este mult mai iute. Pentru
    sfere, toruri si suprafete de rotatie vezi `bombate`."""
    return np.vstack(muchii(s))


_BOMBATE = {GeomAbs_SurfaceType.GeomAbs_Sphere, GeomAbs_SurfaceType.GeomAbs_Torus,
            GeomAbs_SurfaceType.GeomAbs_SurfaceOfRevolution}


def bombate(s):
    """Fetele care pot iesi in afara marginii lor (sfera, tor, suprafata de rotatie), ca o singura forma, sau None."""
    f = [f for f in _exploreaza(s, TopAbs_ShapeEnum.TopAbs_FACE) if BRepAdaptor_Surface(TopoDS.Face(f)).GetType() in _BOMBATE]
    if not f:
        return None
    c, b = TopoDS_Compound(), BRep_Builder()
    b.MakeCompound(c)
    for x in f:
        b.Add(c, x)
    return c


def departe(P, b, v):
    """Cat de departe ajunge corpul in directia (unitara) v; P = `puncte`, b = `bombate`."""
    h = float((P @ v).max())
    if b is not None:
        i = int(np.argmin(np.abs(v)))
        x = np.cross(np.eye(3)[i], v)
        x /= np.linalg.norm(x)
        M = np.eye(4)
        M[:3, :3] = np.vstack([x, np.cross(v, x), v])
        h = max(h, float(cutie_exacta(mutat(b, M))[1][2]))
    return h


def comun(a, b):
    """Partea comuna a doua corpuri sau None."""
    c = BRepAlgoAPI_Common(a, b)
    s = c.Shape() if c.IsDone() else None
    return s if s is not None and any(True for _ in _exploreaza(s, TopAbs_ShapeEnum.TopAbs_SOLID)) else None


def muchii(s, defl=0.01):
    """Muchiile corpului ca linii frante."""
    return [_linie(e, defl) for e in _muchii_unice(s)]


# ------------------------------------------------------------ unire
def _cutie(s):
    b = Bnd_Box()
    BRepBndLib.Add_s(s, b)
    return b


def diagonala(s):
    b = _cutie(s)
    return b.CornerMin().Distance(b.CornerMax())


def uneste(a, b):
    """Corpul unic format din a si b, sau None daca nu se ating pe o suprafata (o muchie sau un punct comun nu ajung)."""
    if _cutie(a).IsOut(_cutie(b)):
        return None
    f = BRepAlgoAPI_Fuse(a, b)
    if not f.IsDone():
        raise EroareSolid("Corpurile nu au putut fi unite.")
    s = list(_exploreaza(f.Shape(), TopAbs_ShapeEnum.TopAbs_SOLID))
    if len(s) != 1:
        return None
    return _curata(s[0], "Corpul rezultat din unire nu este valid.")


def mutat(s, M):
    """Corpul mutat (sau oglindit) cu matricea M (4 x 4)."""
    t = gp_Trsf()
    t.SetValues(*(float(v) for v in M[:3, :].ravel()))
    if t.IsNegative():                          # oglindire: geometria se rescrie, nu se poate numai muta
        return BRepBuilderAPI_Transform(s, t, True).Shape()
    return s.Moved(TopLoc_Location(t))


def fata_de(a, b):
    """Matricea care il duce pe a in b, daca b este chiar corpul a, numai mutat; altfel None."""
    if not a.IsPartner(b) or a.Orientation() != b.Orientation():
        return None
    t = b.Location().Multiplied(a.Location().Inverted()).Transformation()
    return np.array([[t.Value(i, j) for j in (1, 2, 3, 4)] for i in (1, 2, 3)] + [[0.0, 0, 0, 1]])


def cutie(s):
    """-> (coltul mic, coltul mare)."""
    a, b = _cutie(s).CornerMin(), _cutie(s).CornerMax()
    return np.array([a.X(), a.Y(), a.Z()]), np.array([b.X(), b.Y(), b.Z()])


def cutie_exacta(s):
    """Ca `cutie`, dar masurata pe suprafetele adevarate."""
    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(s, b, False, False)
    a, b = b.CornerMin(), b.CornerMax()
    return np.array([a.X(), a.Y(), a.Z()]), np.array([b.X(), b.Y(), b.Z()])


def fete(s):
    """Pentru fiecare fata, in ordinea din `plasa`: (punct, normala spre exterior) la fetele plane, altfel None."""
    out = []
    for f in _exploreaza(s, TopAbs_ShapeEnum.TopAbs_FACE):
        f = TopoDS.Face(f)
        a = BRepAdaptor_Surface(f)
        if a.GetType() != GeomAbs_SurfaceType.GeomAbs_Plane:
            out.append(None)
            continue
        ax = a.Plane().Position()
        x, y, p = ax.XDirection(), ax.YDirection(), ax.Location()
        n = np.cross((x.X(), x.Y(), x.Z()), (y.X(), y.Y(), y.Z()))
        if f.Orientation() == TopAbs_Orientation.TopAbs_REVERSED:
            n = -n
        out.append((np.array([p.X(), p.Y(), p.Z()]), n))
    return out


# ------------------------------------------------------------ masuri
def volum_plasa(s, defl=0.0005, unghi=0.01):
    """Volumul din triunghiuri fine (pentru curbele rationale, unde integrarea OCC greseste ~0,3%)."""
    V, T, _m, _f = plasa(s, 0, defl, unghi)
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6)


def volum(s):
    k = s.TShape()                               # nu depinde de locul corpului
    v = _VOLUME.get(k)
    if v is None:
        g = GProp_GProps()
        BRepGProp.VolumeProperties_s(s, g)
        v = _pastreaza(_VOLUME, k, abs(g.Mass()), 2000)
    return v


# ------------------------------------------------------------ afisare
def _exploreaza(s, tip):
    ex = TopExp_Explorer(s, tip)
    while ex.More():
        yield ex.Current()
        ex.Next()


def plasa(s, diag, defl=None, unghi=0.25):
    """-> (puncte, triunghiuri, muchii, fata fiecarui triunghi). Fetele nu au puncte comune; muchii = linii frante."""
    defl = defl or min(max(diag * 5e-4, 0.005), 0.5)
    _plane_iute(s, defl, unghi)
    BRepMesh_IncrementalMesh(s, defl, False, unghi, True)
    V, T, F, n0 = [np.zeros((0, 3))], [np.zeros((0, 3), int)], [np.zeros(0, int)], 0
    for k, f in enumerate(_exploreaza(s, TopAbs_ShapeEnum.TopAbs_FACE)):
        loc = TopLoc_Location()
        tr = BRep_Tool.Triangulation_s(TopoDS.Face(f), loc)
        if tr is None:
            continue
        P, t = _triunghiuri(f.TShape(), tr)
        V.append(_la_loc(P, loc))
        T.append((t[:, [0, 2, 1]] if f.Orientation() == TopAbs_Orientation.TopAbs_REVERSED else t) + n0)
        F.append(np.full(len(t), k))
        n0 += len(P)
    return np.vstack(V), np.vstack(T), [_linie(e, defl) for e in _muchii_unice(s)], np.concatenate(F)


def _plane_iute(s, defl, unghi):
    """Fetele plane cu multe gauri, triangulate inainte cu Delabella: de cateva ori mai iute. Numai cele plane: pe fetele
    curbe ea lasa uneori fata goala. Ce nu iese cu aria exacta se sterge si ramane pentru algoritmul obisnuit."""
    for f in _exploreaza(s, TopAbs_ShapeEnum.TopAbs_FACE):
        f = TopoDS.Face(f)
        if BRepAdaptor_Surface(f).GetType() != GeomAbs_SurfaceType.GeomAbs_Plane or f.NbChildren() < 6:
            continue
        vechi = BRep_Tool.Triangulation_s(f, TopLoc_Location())
        q = IMeshTools_Parameters()
        q.Deflection, q.Angle, q.InParallel = defl, unghi, True
        q.MeshAlgo = IMeshTools_MeshAlgoType.IMeshTools_MeshAlgoType_Delabella
        BRepMesh_IncrementalMesh(f, q)
        tr = BRep_Tool.Triangulation_s(f, TopLoc_Location())
        if tr is None or tr is vechi:
            continue
        P, t = _triunghiuri(f.TShape(), tr)
        a = np.linalg.norm(np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]]), axis=1).sum() / 2
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, g)
        if abs(a - g.Mass()) > 2e-3 * g.Mass():
            BRepTools.Clean_s(f)


# O taietura schimba putine fete si muchii din corp: ce s-a citit din celelalte se foloseste din nou.
_FETE, _LINII, _VOLUME = {}, {}, {}


def _pastreaza(d, k, v, limita=40000):
    if len(d) >= limita:
        for x in list(d)[:limita // 4]:
            del d[x]
    d[k] = v
    return v


def _triunghiuri(fata, tr):
    """Punctele (in locul initial al fetei) si triunghiurile ei."""
    x = _FETE.get(fata)
    if x is None or x[0] is not tr:              # la o precizie mai mare fata primeste alta triangulare
        P = np.array([(p.X(), p.Y(), p.Z()) for p in (tr.Node(i) for i in range(1, tr.NbNodes() + 1))], float)
        t = np.array([tr.Triangle(i).Get() for i in range(1, tr.NbTriangles() + 1)], int).reshape(-1, 3) - 1
        x = _pastreaza(_FETE, fata, (tr, P.reshape(-1, 3), t))
    return x[1:]


def _la_loc(P, loc):
    if loc.IsIdentity():
        return P
    t = loc.Transformation()
    M = np.array([[t.Value(i, j) for j in range(1, 5)] for i in range(1, 4)])
    return P @ M[:, :3].T + M[:, 3]


def _muchii_unice(s):
    """Muchiile corpului; cea comuna a doua fete, o singura data."""
    d = {}
    for e in _exploreaza(s, TopAbs_ShapeEnum.TopAbs_EDGE):
        x = d.setdefault(e.TShape(), [])
        if not any(e.IsSame(q) for q in x):
            x.append(e)
    return [e for x in d.values() for e in x]


def _linie(e, defl):
    """Muchia ca linie franta."""
    e, loc = TopoDS.Edge(e), e.Location()
    k = (e.TShape(), defl)
    P = _LINII.get(k)
    if P is None:
        d = GCPnts_TangentialDeflection(BRepAdaptor_Curve(TopoDS.Edge(e.Located(TopLoc_Location()))), 0.1, defl)
        P = _pastreaza(_LINII, k, np.array([(p.X(), p.Y(), p.Z()) for p in (d.Value(i) for i in range(1, d.NbPoints() + 1))]))
    return _la_loc(P, loc)


# ------------------------------------------------------------ STEP
def scrie_step(corpuri, cale):
    Interface_Static.SetCVal_s("write.step.unit", "MM")
    w = STEPControl_Writer()
    for s in corpuri:
        w.Transfer(s, STEPControl_StepModelType.STEPControl_AsIs)
    if w.Write(cale) != IFSelect_ReturnStatus.IFSelect_RetDone:
        raise EroareSolid("Fisierul STEP nu a putut fi scris:\n" + cale)


def citeste_step_volum(cale):
    """Volumul total dintr-un fisier STEP (pentru verificare)."""
    from OCP.STEPControl import STEPControl_Reader
    r = STEPControl_Reader()
    if r.ReadFile(cale) != IFSelect_ReturnStatus.IFSelect_RetDone:
        raise EroareSolid("Fisierul STEP nu poate fi citit:\n" + cale)
    r.TransferRoots()
    return volum(r.OneShape())


# ------------------------------------------------------------ proiectia pe un plan
def proiectie(forma, plan):
    """Muchiile corpului si contururile suprafetelor curbe, proiectate perpendicular pe plan -> elemente 2D."""
    from OCP.BRepLib import BRepLib
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
    out = _elemente_2d(forma, lambda P: np.array([plan.p2(q) for q in P]), plan.n)
    a = HLRBRep_Algo()                           # numai pentru contururile aparente (cilindri vazuti din lateral)
    a.Add(forma)
    a.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(*map(float, plan.o)), _dir(plan.n), _dir(plan.x))))
    a.Update()
    a.Hide()
    s = HLRBRep_HLRToShape(a)
    for c in (s.OutLineVCompound(), s.OutLineHCompound()):
        if c is not None and not c.IsNull():
            BRepLib.BuildCurves3d_s(c)
            out += _elemente_2d(c, lambda P: P[:, :2], np.array([0.0, 0, 1]))
    return out


def _elemente_2d(forma, f, n):
    """Muchiile unei forme ca elemente de desen; f = punctele 3D -> 2D, n = directia de privire."""
    out, ex = [], TopExp_Explorer(forma, TopAbs_ShapeEnum.TopAbs_EDGE)
    while ex.More():
        ed = TopoDS.Edge(ex.Current())
        ex.Next()
        if BRep_Tool.Degenerated_s(ed):
            continue
        c = BRepAdaptor_Curve(ed)
        u0, u1 = c.FirstParameter(), c.LastParameter()
        pt = lambda U: f(np.array([(q.X(), q.Y(), q.Z()) for q in (c.Value(float(u)) for u in U)]))
        t = c.GetType()
        if t == GeomAbs_CurveType.GeomAbs_Line:
            a, b = pt([u0, u1])
            if np.hypot(*(b - a)) > 1e-4:
                out.append({"t": "L", "a": a.tolist(), "b": b.tolist()})
            continue
        if t == GeomAbs_CurveType.GeomAbs_Circle:
            k = c.Circle()
            d = k.Axis().Direction()
            if abs(d.X() * n[0] + d.Y() * n[1] + d.Z() * n[2]) > 1 - 1e-9:
                p = k.Location()
                o = f(np.array([(p.X(), p.Y(), p.Z())]))[0].tolist()
                if u1 - u0 > 2 * math.pi - 1e-6:
                    out.append({"t": "C", "c": o, "r": k.Radius()})
                else:
                    a, m, b = pt([u0, (u0 + u1) / 2, u1])
                    ccw = (m[0] - a[0]) * (b[1] - a[1]) - (m[1] - a[1]) * (b[0] - a[0]) > 0
                    out.append({"t": "A", "a": a.tolist(), "b": b.tolist(), "m": m.tolist(), "c": o, "r": k.Radius(),
                                "ccw": bool(ccw)})
                continue
        P = pt(np.linspace(u0, u1, 49))
        P = P[np.concatenate([[True], np.hypot(*np.diff(P, axis=0).T) > 1e-4])]
        if len(P) > 2 and np.ptp(P @ np.linalg.svd(P - P.mean(axis=0))[2][1]) < 1e-4:       # curba vazuta din muchie
            s = P @ np.linalg.svd(P - P.mean(axis=0))[2][0]
            P = P[[int(s.argmin()), int(s.argmax())]]
        out += [{"t": "L", "a": a.tolist(), "b": b.tolist()} for a, b in zip(P[:-1], P[1:])]
    return out
