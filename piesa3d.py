"""Piesa 3D - modelare de piese solide pornind de la schitele din DXF Manager.

Nucleul geometric este OpenCASCADE (prin build123d), vizualizarea este VTK desenat in fereastra tkinter.
Schita fiecarei operatii este un desen DXF (facut / modificat in DXF Manager): contururile inchise devin fete
(conturul exterior + gaurile din el; o insula dintr-o gaura este din nou material).

Operatii (arborele piesei, se reface in ordine la fiecare modificare):
  - Extrudare            : adauga material, schita trasa pe distanta (normal / invers / simetric);
  - Decupare             : scade material (distanta sau prin tot);
  - Revolutie            : adauga material, schita rotita in jurul unei axe (axa X / Y a schitei sau o linie AXE);
  - Decupare revolutie   : scade material prin revolutie (canale, degajari pe arbori).
Planul de lucru al schitei: XY / XZ / YZ, decalat cu o distanta pe normala.
Iesiri: proiect .p3d (JSON, cu schitele incluse), STEP, STL; volum si masa.

Pornire: din DXF Manager (butonul Piesa 3D de deasupra desenului) sau separat:  python piesa3d.py [proiect.p3d]
Verificari fara ecran:  python piesa3d.py --verificari
"""
import io
import os
import sys
import json
import math
import datetime

import numpy as np

if "dxf_manager" not in sys.modules and getattr(sys.modules.get("__main__"), "STORE", None) is not None:
    sys.modules["dxf_manager"] = sys.modules["__main__"]       # pornit din dxf_manager.py rulat direct
import dxf_manager as dm

VERSIUNE = "1.0"
TIPURI = ("Extrudare", "Decupare", "Revolutie", "Decupare revolutie")
SCADE = ("Decupare", "Decupare revolutie")
SENSURI = ("normal", "invers", "simetric")
AXE_REV = ("axa X a schitei", "axa Y a schitei", "linie AXE din schita")
# planul de lucru: (axa x a schitei, axa y a schitei, normala) in coordonatele piesei
PLANURI = {"XY": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
           "XZ": ((1, 0, 0), (0, 0, 1), (0, -1, 0)),
           "YZ": ((0, 1, 0), (0, 0, 1), (1, 0, 0))}
MATERIALE = [("Otel", 7.85), ("Fonta", 7.2), ("Aluminiu", 2.7), ("Cupru", 8.96), ("Alama", 8.5),
             ("Bronz", 8.8), ("Plastic (PA)", 1.14)]
MANUAL = "Manual_Piesa3D.pdf"
CULOARE = (0.72, 0.76, 0.82)
CULOARE_SCHITA = (1.0, 0.45, 0.0)

_K = None


def kernel():
    """Modulul build123d (OpenCASCADE), incarcat la prima nevoie (dureaza cateva secunde)."""
    global _K
    if _K is None:
        import build123d
        _K = build123d
    return _K


def disponibil():
    """True daca nucleul 3D (build123d) si VTK sunt instalate."""
    import importlib.util
    return all(importlib.util.find_spec(m) is not None for m in ("build123d", "vtk"))


def fnum(v, nd=2):
    s = f"{v:.{nd}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def num(s):
    return float(str(s).strip().replace(",", "."))


# ============================================================ schita (DXF ca text)
def doc_to_text(doc):
    st = io.StringIO()
    doc.write(st)
    return st.getvalue()


def text_to_doc(text):
    import ezdxf
    return ezdxf.read(io.StringIO(text))


def sketch_text_from_doc(doc, sel=None):
    """Desenul (sau doar elementele selectate + axele) -> text DXF pentru schita."""
    if not sel:
        return doc_to_text(doc)
    keep = {e.dxf.handle for e in sel}
    cp = text_to_doc(doc_to_text(doc))
    msp = cp.modelspace()
    for e in list(msp):
        if e.dxf.handle not in keep and not dm.is_axis_line(e):
            msp.delete_entity(e)
    return doc_to_text(cp)


def demo_sketch(items):
    """Schita din elemente simple: ("LWPOLYLINE", [(x, y, bulge)...]) / ("CIRCLE", (x, y), R) / ("LINE", p, q[, strat])."""
    doc = dm.new_doc()
    msp = doc.modelspace()
    for it in items:
        if it[0] == "LWPOLYLINE":
            msp.add_lwpolyline(it[1], format="xyb", close=True)
        elif it[0] == "CIRCLE":
            msp.add_circle(it[1], it[2])
        elif it[0] == "LINE":
            msp.add_line(it[1], it[2], dxfattribs={"layer": it[3] if len(it) > 3 else "0"})
    return doc_to_text(doc)


def sketch_loops(text):
    """Contururile inchise ale schitei: [dict(segs, P (shapely), area, c (centrul), desc)], cele mai mari primele.
    Ordinea si centrul (c) + aria identifica un contur ales si dupa ce schita se reia din DXF Manager."""
    from shapely.geometry import Polygon
    doc = text_to_doc(text)
    ents = [e for e in doc.modelspace() if dm.is_profile_entity(e)]
    loops = []
    for _ch, segs, ring in dm.exact_contours(ents):
        P = Polygon(ring)
        if not P.is_valid:
            P = P.buffer(0)
        if P.is_empty or P.area < 1e-9:
            continue
        circ = (all(g["k"] == "A" for g in segs) and len({(round(g["c"][0], 6), round(g["c"][1], 6), round(g["R"], 6))
                                                         for g in segs}) == 1)
        if circ:
            c = segs[0]["c"]
            desc = f"cerc Ø{fnum(2 * segs[0]['R'], 3)} in ({fnum(c[0], 3)}; {fnum(c[1], 3)})"
        else:
            x0, y0, x1, y1 = P.bounds
            c = (P.centroid.x, P.centroid.y)
            desc = f"contur {fnum(x1 - x0)} x {fnum(y1 - y0)}"
        loops.append(dict(segs=segs, P=P, area=abs(dm.chain_area(segs)), c=(float(c[0]), float(c[1])), desc=desc))
    loops.sort(key=lambda L: (-round(L["area"], 6), round(L["c"][0], 6), round(L["c"][1], 6)))
    return loops


def nest(loops):
    """Includerea contururilor: adancime para = material, impara = gol -> [(segs_exterior, [segs_goluri])]."""
    order = sorted(range(len(loops)), key=lambda i: -loops[i]["area"])
    depth, parent = {}, {}
    for k, i in enumerate(order):
        pt = loops[i]["P"].representative_point()
        par = [j for j in order[:k] if loops[j]["P"].contains(pt)]
        depth[i] = len(par)
        parent[i] = max(par, key=lambda j: depth[j]) if par else None
    regs = {}
    for i in order:
        if depth[i] % 2 == 0:
            regs[i] = (loops[i]["segs"], [])
        elif parent[i] in regs:
            regs[parent[i]][1].append(loops[i]["segs"])
    return list(regs.values())


def sketch_regions(text):
    """Schita -> regiunile de material [(segs_exterior, [segs_goluri])] cu TOATE contururile."""
    return nest(sketch_loops(text))


def loop_match(loops, ent):
    """Indicele conturului care corespunde contururui ales salvat {c, a} sau None."""
    best = None
    for i, L in enumerate(loops):
        dc = math.dist(L["c"], ent["c"])
        if dc <= 1e-3 and abs(L["area"] - ent["a"]) <= 1e-6 * max(1.0, ent["a"]):
            if best is None or dc < best[0]:
                best = (dc, i)
    return None if best is None else best[1]


def chosen(f, loops):
    """Contururile alese ale operatiei: [(indice, distanta proprie sau None)]. contururi = None -> toate."""
    sel = f.get("contururi")
    if sel is None:
        return [(i, None) for i in range(len(loops))]
    out = []
    for k, ent in enumerate(sel):
        i = loop_match(loops, ent)
        if i is None:
            raise ValueError(f"Conturul ales nr. {k + 1} nu mai exista in schita (schita s-a schimbat) - "
                             "editati operatia si alegeti din nou contururile.")
        out.append((i, ent.get("d")))
    return out


def selection_entry(L, d=None):
    return {"c": [L["c"][0], L["c"][1]], "a": L["area"], "d": d}


def feature_regions(f, loops=None):
    """Regiunile operatiei: [(segs_exterior, [segs_goluri], distanta proprie sau None)].
    Contururile alese cu aceeasi distanta se imbina (contur in contur = gol); cele cu distanta diferita sunt corpuri
    separate (ex. placa 10 + cilindru 30 pe ea: cercul nu mai e gol in placa, ci un cilindru mai inalt)."""
    if loops is None:
        loops = sketch_loops(f["schita"])
    ch = chosen(f, loops)
    rev = f.get("tip") in ("Revolutie", "Decupare revolutie")
    groups = {}
    for i, d in ch:
        groups.setdefault(None if rev else d, []).append(loops[i])
    out = []
    for d, ls in groups.items():
        out += [(o, h, d) for o, h in nest(ls)]
    return out


def sketch_axis_lines(text):
    """Liniile din stratul AXE: [(p, q)] - axele X / Y prin origine sunt si ele aici."""
    doc = text_to_doc(text)
    out = []
    for e in doc.modelspace():
        if dm.is_axis_line(e):
            out.append(((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)))
    return out


def revolve_axis_2d(f):
    """Axa revolutiei in coordonatele schitei: (punct, directie) sau ValueError."""
    ax = f.get("axa", AXE_REV[0])
    if ax == AXE_REV[0]:
        return (0.0, 0.0), (1.0, 0.0)
    if ax == AXE_REV[1]:
        return (0.0, 0.0), (0.0, 1.0)
    for p, q in sketch_axis_lines(f["schita"]):
        d = (q[0] - p[0], q[1] - p[1])
        L = math.hypot(*d)
        if L < 1e-9:
            continue
        d = (d[0] / L, d[1] / L)
        cross = p[0] * d[1] - p[1] * d[0]                 # distanta originii fata de linie
        through0 = abs(cross) < 1e-6
        if through0 and (abs(d[1]) < 1e-9 or abs(d[0]) < 1e-9):
            continue                                       # axele X / Y ale desenului (butonul Axe)
        return p, d
    raise ValueError("Schita nu are o linie in stratul AXE (alta decat axele X / Y prin origine).")


def seg_points(g, n_arc=24):
    """Punctele unui segment (pentru desenarea schitei)."""
    if g["k"] == "L":
        return [g["s"], g["e"]]
    th = dm._arc_theta(g)
    a = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0])
    sg = 1 if g["ccw"] else -1
    n = max(4, int(n_arc * th / (2 * math.pi)) + 2)
    return [(g["c"][0] + g["R"] * math.cos(a + sg * th * k / n), g["c"][1] + g["R"] * math.sin(a + sg * th * k / n))
            for k in range(n + 1)]


# ============================================================ plan de lucru
def plane_vectors(f):
    """(origine, axa x, axa y, normala) ca vectori numpy pentru planul operatiei."""
    x, y, n = (np.array(v, float) for v in PLANURI[f.get("plan", "XY")])
    return n * float(f.get("decalaj", 0.0)), x, y, n


def to_world(f, pts):
    o, x, y, _n = plane_vectors(f)
    return [tuple(o + p[0] * x + p[1] * y) for p in pts]


def k_plane(f):
    K = kernel()
    o, x, _y, n = plane_vectors(f)
    return K.Plane(origin=tuple(o), x_dir=tuple(x), z_dir=tuple(n))


def segs_wire(segs):
    K = kernel()
    edges = []
    for g in segs:
        s, e = (g["s"][0], g["s"][1], 0), (g["e"][0], g["e"][1], 0)
        if g["k"] == "L":
            if math.dist(g["s"], g["e"]) > 1e-9:
                edges.append(K.Edge.make_line(s, e))
        else:
            th = dm._arc_theta(g)
            a = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0]) + (th / 2 if g["ccw"] else -th / 2)
            m = (g["c"][0] + g["R"] * math.cos(a), g["c"][1] + g["R"] * math.sin(a), 0)
            edges.append(K.Edge.make_three_point_arc(s, m, e))
    return K.Wire(edges)


def sketch_faces(f):
    """Fetele schitei asezate pe planul de lucru: [(fata, distanta proprie sau None)]."""
    K = kernel()
    regs = feature_regions(f)
    if not regs:
        raise ValueError("Schita nu are niciun contur inchis ales.")
    pl = k_plane(f)
    return [(pl * K.Face(segs_wire(o), [segs_wire(h) for h in hs]), d) for o, hs, d in regs]


# ============================================================ operatiile
def new_feature(tip="Extrudare", **kw):
    f = dict(tip=tip, nume="", activ=True, plan="XY", decalaj=0.0, schita="", sursa="",
             dist=10.0, sens="normal", prin_tot=False, axa=AXE_REV[0], unghi=360.0, contururi=None)
    f.update(kw)
    return f


def feature_label(i, f):
    t = f["tip"]
    if t in ("Extrudare", "Decupare"):
        par = "prin tot" if (t == "Decupare" and f.get("prin_tot")) else fnum(f["dist"]) + " mm"
        if f.get("sens") != "normal" and not (t == "Decupare" and f.get("prin_tot")):
            par += " " + f["sens"]
    else:
        par = fnum(f["unghi"]) + " grd, " + f["axa"].replace(" a schitei", "").replace(" din schita", "")
    pl = f["plan"] + (("+" if f["decalaj"] >= 0 else "") + fnum(f["decalaj"]) if abs(f["decalaj"]) > 1e-12 else "")
    if f.get("contururi") is not None:
        n = len(f["contururi"])
        par += f", {n} contur" + ("" if n == 1 else "uri")
        if any(e.get("d") is not None for e in f["contururi"]) and t in ("Extrudare", "Decupare"):
            par += " (distante proprii)"
    nm = f.get("nume") or f.get("sursa") or ""
    s = f"{i + 1}. {t} {par}  [{pl}]" + (f"  {nm}" if nm else "")
    return s if f.get("activ", True) else s + "  (suprimata)"


def feature_solid(f, size=1000.0):
    """Solidul unei operatii (de adaugat sau de scazut)."""
    K = kernel()
    faces = sketch_faces(f)
    t = f["tip"]
    out = []
    if t in ("Extrudare", "Decupare"):
        for fc, dd in faces:
            if t == "Decupare" and f.get("prin_tot"):
                d, both = size, True
            else:
                d = float(f["dist"] if dd is None else dd)
                if d <= 0:
                    raise ValueError("Distanta trebuie sa fie mai mare ca 0.")
                both = f.get("sens") == "simetric"
                if both:
                    d /= 2
                elif f.get("sens") == "invers":
                    d = -d
            out.append(K.extrude(fc, amount=d, both=both))
    else:
        ang = float(f["unghi"])
        if not 0 < ang <= 360:
            raise ValueError("Unghiul trebuie sa fie intre 0 si 360 grade.")
        p, d = revolve_axis_2d(f)
        P0 = to_world(f, [p])[0]
        P1 = to_world(f, [(p[0] + d[0], p[1] + d[1])])[0]
        axis = K.Axis(P0, tuple(np.subtract(P1, P0)))
        if f.get("sens") == "invers":
            ang = -ang
        for fc, _dd in faces:
            if f.get("sens") == "simetric" and abs(ang) < 360:
                fc = fc.rotate(axis, -ang / 2)
            out.append(K.revolve(fc, axis, ang))
    res = out[0]
    for s in out[1:]:
        res = res + s
    return res


def build(features):
    """Reface piesa din arbore -> (solid sau None, {index: mesaj de eroare})."""
    K = kernel()
    solid, errs = None, {}
    size = 1000.0
    for i, f in enumerate(features):
        if not f.get("activ", True):
            continue
        try:
            if solid is not None:
                bb = solid.bounding_box()
                size = 4 * bb.diagonal + 1000.0
            s = feature_solid(f, size)
            if f["tip"] in SCADE:
                if solid is None:
                    raise ValueError("Nu exista inca material din care sa se scada (prima operatie trebuie sa adauge).")
                solid = solid - s
            else:
                solid = s if solid is None else solid + s
            if solid is not None and not solid.solids():
                solid = None
        except Exception as ex:
            errs[i] = str(ex) or ex.__class__.__name__
    if solid is not None and isinstance(solid, K.ShapeList):
        solid = K.Compound(solid)
    return solid, errs


def volume_mm3(solid):
    return float(solid.volume) if solid is not None else 0.0


# ============================================================ proiect
def save_project(path, features, meta=None):
    data = dict(program="Piesa 3D", versiune=VERSIUNE, data=datetime.date.today().strftime("%d.%m.%Y"),
                operatii=features, **(meta or {}))
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=True, indent=1)


def load_project(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    feats = [new_feature(**f) for f in data.get("operatii", [])]
    return feats, data


def export_step(solid, path):
    kernel().export_step(solid, path)


def export_stl(solid, path, tol=None):
    bb = solid.bounding_box()
    kernel().export_stl(solid, path, tolerance=tol or max(bb.diagonal * 2e-4, 0.001), angular_tolerance=0.1)


# ============================================================ vizualizare (VTK fara fereastra proprie)
def mesh_polydata(solid):
    """Solid -> (vtkPolyData fete, vtkPolyData muchii)."""
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    bb = solid.bounding_box()
    tol = max(bb.diagonal * 5e-4, 1e-3)
    pts_all, tri_all, off = [], [], 0
    for fc in solid.faces():
        v, t = fc.tessellate(tol, 0.2)
        if not t:
            continue
        pts_all.append(np.array([tuple(p) for p in v], float))
        tri_all.append(np.array(t, np.int64) + off)
        off += len(v)
    pd = vtk.vtkPolyData()
    if pts_all:
        P = np.vstack(pts_all)
        T = np.vstack(tri_all)
        vp = vtk.vtkPoints()
        vp.SetData(numpy_to_vtk(P, deep=True))
        ca = vtk.vtkCellArray()
        ca.SetData(numpy_to_vtkIdTypeArray(np.arange(0, 3 * len(T) + 1, 3, dtype=np.int64), deep=True),
                   numpy_to_vtkIdTypeArray(T.ravel().astype(np.int64), deep=True))
        pd.SetPoints(vp)
        pd.SetPolys(ca)
    # muchii
    lp, lines = [], []
    for e in solid.edges():
        try:
            gt = e.geom_type.name if hasattr(e.geom_type, "name") else str(e.geom_type)
        except Exception:
            gt = "LINE"
        n = 1 if gt.upper() == "LINE" else max(8, int(e.length / max(tol * 20, 1e-6)) if e.length else 8)
        n = min(n, 96)
        try:
            ps = [tuple(e.position_at(k / n)) for k in range(n + 1)]
        except Exception:
            continue
        i0 = len(lp)
        lp.extend(ps)
        lines.append(list(range(i0, i0 + len(ps))))
    return pd, lines_polydata(lp, lines)


def lines_polydata(pts, lines):
    import vtk
    pd = vtk.vtkPolyData()
    vp = vtk.vtkPoints()
    for p in pts:
        vp.InsertNextPoint(*p)
    ca = vtk.vtkCellArray()
    for L in lines:
        pl = vtk.vtkPolyLine()
        pl.GetPointIds().SetNumberOfIds(len(L))
        for k, idx in enumerate(L):
            pl.GetPointIds().SetId(k, idx)
        ca.InsertNextCell(pl)
    pd.SetPoints(vp)
    pd.SetLines(ca)
    return pd


class Scene:
    """Randare VTK in afara ecranului -> imagine (numpy) desenata in tkinter. Proiectie paralela, Z in sus."""

    def __init__(self, w=900, h=650):
        import vtk
        self.vtk = vtk
        self.rw = vtk.vtkRenderWindow()
        self.rw.SetOffScreenRendering(1)
        self.rw.SetMultiSamples(4)
        self.rw.SetSize(w, h)
        self.ren = vtk.vtkRenderer()
        self.ren.GradientBackgroundOn()
        self.ren.SetBackground(0.86, 0.89, 0.93)
        self.ren.SetBackground2(1.0, 1.0, 1.0)
        self.rw.AddRenderer(self.ren)
        # triedrul X / Y / Z in coltul din stanga jos
        self.ren2 = vtk.vtkRenderer()
        self.ren2.SetViewport(0.0, 0.0, 0.16, 0.2)
        self.ren2.InteractiveOff()
        self.ren2.SetLayer(1)
        self.rw.SetNumberOfLayers(2)
        self.rw.AddRenderer(self.ren2)
        ax = vtk.vtkAxesActor()
        ax.SetTotalLength(1, 1, 1)
        ax.SetShaftTypeToCylinder()
        ax.SetCylinderRadius(0.04)
        for cap in (ax.GetXAxisCaptionActor2D(), ax.GetYAxisCaptionActor2D(), ax.GetZAxisCaptionActor2D()):
            cap.GetCaptionTextProperty().SetFontSize(14)
            cap.GetCaptionTextProperty().SetColor(0.1, 0.1, 0.1)
            cap.GetCaptionTextProperty().ShadowOff()
            cap.GetCaptionTextProperty().BoldOn()
        self.ren2.AddActor(ax)
        cam = self.ren.GetActiveCamera()
        cam.ParallelProjectionOn()
        self.actors = []
        self.sketch_actors = []
        self.plane_actor = None
        self.bounds = None
        self.w2i = vtk.vtkWindowToImageFilter()
        self.w2i.SetInput(self.rw)
        self.w2i.ReadFrontBufferOff()
        self.view("iso")

    def size(self, w, h):
        self.rw.SetSize(max(int(w), 50), max(int(h), 50))

    def set_solid(self, solid):
        vtk = self.vtk
        for a in self.actors:
            self.ren.RemoveActor(a)
        self.actors = []
        self.bounds = None
        if solid is None:
            return
        faces, edges = mesh_polydata(solid)
        nr = vtk.vtkPolyDataNormals()
        nr.SetInputData(faces)
        nr.SetFeatureAngle(35)
        nr.SplittingOn()
        nr.ConsistencyOn()
        m = vtk.vtkPolyDataMapper()
        m.SetInputConnection(nr.GetOutputPort())
        m.SetResolveCoincidentTopologyToPolygonOffset()
        a = vtk.vtkActor()
        a.SetMapper(m)
        p = a.GetProperty()
        p.SetColor(*CULOARE)
        p.SetAmbient(0.25)
        p.SetDiffuse(0.75)
        p.SetSpecular(0.25)
        p.SetSpecularPower(30)
        m2 = vtk.vtkPolyDataMapper()
        m2.SetInputData(edges)
        a2 = vtk.vtkActor()
        a2.SetMapper(m2)
        a2.GetProperty().SetColor(0.08, 0.1, 0.14)
        a2.GetProperty().SetLineWidth(1.6)
        self.ren.AddActor(a)
        self.ren.AddActor(a2)
        self.actors = [a, a2]
        bb = solid.bounding_box()
        self.bounds = (bb.min.X, bb.max.X, bb.min.Y, bb.max.Y, bb.min.Z, bb.max.Z)

    def set_sketch(self, f):
        """Schita operatiei selectate (portocaliu) + conturul planului de lucru."""
        vtk = self.vtk
        for a in self.sketch_actors:
            self.ren.RemoveActor(a)
        self.sketch_actors = []
        if not f or not f.get("schita"):
            return
        try:
            loops = sketch_loops(f["schita"])
        except Exception:
            return
        try:
            sel = {i for i, _d in chosen(f, loops)}
        except ValueError:
            sel = set()
        pts, lines = [], []
        gpts, glines = [], []                           # contururile NEalese (gri)
        xs, ys = [], []
        for i, L in enumerate(loops):
            loc = [q for g in L["segs"] for q in seg_points(g)]
            xs += [q[0] for q in loc]
            ys += [q[1] for q in loc]
            w = to_world(f, loc)
            P_, L_ = (pts, lines) if i in sel else (gpts, glines)
            i0 = len(P_)
            P_.extend(w)
            L_.append(list(range(i0, i0 + len(w))))
        if glines:
            mg = vtk.vtkPolyDataMapper()
            mg.SetInputData(lines_polydata(gpts, glines))
            ag = vtk.vtkActor()
            ag.SetMapper(mg)
            ag.GetProperty().SetColor(0.45, 0.45, 0.45)
            ag.GetProperty().SetLineWidth(1.2)
            ag.GetProperty().LightingOff()
            self.ren.AddActor(ag)
            self.sketch_actors.append(ag)
        if f["tip"] in ("Revolutie", "Decupare revolutie"):
            try:
                p, d = revolve_axis_2d(f)
                L = max(max(xs) - min(xs), max(ys) - min(ys)) * 0.7 + 5
                w = to_world(f, [(p[0] - d[0] * L, p[1] - d[1] * L), (p[0] + d[0] * L, p[1] + d[1] * L)])
                i0 = len(pts)
                pts.extend(w)
                lines.append([i0, i0 + 1])
            except ValueError:
                pass
        if xs:                                          # dreptunghiul planului de lucru
            m = 0.15 * max(max(xs) - min(xs), max(ys) - min(ys)) + 3
            x0, x1, y0, y1 = min(xs + [0]) - m, max(xs + [0]) + m, min(ys + [0]) - m, max(ys + [0]) + m
            w = to_world(f, [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)])
            sq = vtk.vtkPolyData()
            vp = vtk.vtkPoints()
            for q in w[:4]:
                vp.InsertNextPoint(*q)
            ca = vtk.vtkCellArray()
            ca.InsertNextCell(4, [0, 1, 2, 3])
            sq.SetPoints(vp)
            sq.SetPolys(ca)
            mp = vtk.vtkPolyDataMapper()
            mp.SetInputData(sq)
            ap = vtk.vtkActor()
            ap.SetMapper(mp)
            ap.GetProperty().SetColor(1.0, 0.75, 0.35)
            ap.GetProperty().SetOpacity(0.18)
            ap.GetProperty().LightingOff()
            self.ren.AddActor(ap)
            self.sketch_actors.append(ap)
        m = vtk.vtkPolyDataMapper()
        m.SetInputData(lines_polydata(pts, lines))
        a = vtk.vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(*CULOARE_SCHITA)
        a.GetProperty().SetLineWidth(2.5)
        a.GetProperty().LightingOff()
        self.ren.AddActor(a)
        self.sketch_actors.append(a)

    VEDERI = {"iso": ((1, -1, 0.8), (0, 0, 1)), "fata": ((0, -1, 0), (0, 0, 1)), "spate": ((0, 1, 0), (0, 0, 1)),
              "sus": ((0, 0, 1), (0, 1, 0)), "jos": ((0, 0, -1), (0, -1, 0)),
              "dreapta": ((1, 0, 0), (0, 0, 1)), "stanga": ((-1, 0, 0), (0, 0, 1))}

    def view(self, name):
        d, up = self.VEDERI[name]
        cam = self.ren.GetActiveCamera()
        cam.SetFocalPoint(0, 0, 0)
        cam.SetPosition(*d)
        cam.SetViewUp(*up)
        self.fit()

    def fit(self):
        cam = self.ren.GetActiveCamera()
        b = self.bounds
        if b is None:
            b = self.ren.ComputeVisiblePropBounds()
            if b[0] > b[1]:
                b = (-50, 50, -50, 50, -50, 50)
        c = np.array([(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2])
        R = max(0.5 * math.dist((b[0], b[2], b[4]), (b[1], b[3], b[5])), 1.0)
        dop = np.array(cam.GetDirectionOfProjection())
        cam.SetFocalPoint(*c)
        cam.SetPosition(*(c - dop * R * 4))
        cam.SetParallelScale(R * 1.1)
        self.ren.ResetCameraClippingRange()

    def rotate(self, dx, dy):
        cam = self.ren.GetActiveCamera()
        cam.Azimuth(-dx * 0.4)
        cam.Elevation(dy * 0.4)
        cam.OrthogonalizeViewUp()
        self.ren.ResetCameraClippingRange()

    def pan(self, dx, dy):
        cam = self.ren.GetActiveCamera()
        w, h = self.rw.GetSize()
        k = 2 * cam.GetParallelScale() / max(h, 1)
        up = np.array(cam.GetViewUp())
        dop = np.array(cam.GetDirectionOfProjection())
        right = np.cross(dop, up)
        mv = (-dx * right + dy * up) * k
        cam.SetFocalPoint(*(np.array(cam.GetFocalPoint()) + mv))
        cam.SetPosition(*(np.array(cam.GetPosition()) + mv))
        self.ren.ResetCameraClippingRange()

    def zoom(self, factor, px=None, py=None):
        """factor > 1 = apropiere; (px, py) = punctul de sub mouse ramane pe loc."""
        cam = self.ren.GetActiveCamera()
        w, h = self.rw.GetSize()
        if px is not None:
            dx, dy = px - w / 2, py - h / 2
            k = 1 - 1 / factor
            self.pan(-dx * k, -dy * k)
        cam.SetParallelScale(cam.GetParallelScale() / factor)
        self.ren.ResetCameraClippingRange()

    def image(self):
        """Imaginea curenta -> numpy (h, w, 3) uint8, randul 0 sus."""
        from vtk.util.numpy_support import vtk_to_numpy
        self.ren2.GetActiveCamera().SetPosition(np.array(self.ren.GetActiveCamera().GetDirectionOfProjection()) * -5)
        self.ren2.GetActiveCamera().SetFocalPoint(0, 0, 0)
        self.ren2.GetActiveCamera().SetViewUp(*self.ren.GetActiveCamera().GetViewUp())
        self.ren2.ResetCamera()
        self.rw.Render()
        self.w2i.Modified()
        self.w2i.Update()
        im = self.w2i.GetOutput()
        w, h, _ = im.GetDimensions()
        a = vtk_to_numpy(im.GetPointData().GetScalars()).reshape(h, w, -1)[:, :, :3]
        return a[::-1].copy()


# ============================================================ fereastra
def _tk():
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog
    return tk, ttk, messagebox, filedialog


class FeatureDialog:
    """Dialogul unei operatii (noua sau editata). Rezultatul: self.result (dict) sau None."""

    def __init__(self, owner, f, title):
        tk, ttk, mb, fd = _tk()
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        self.owner, self.mb, self.fd = owner, mb, fd
        self.f = dict(f)
        self.result = None
        self.top = t = tk.Toplevel(owner.win)
        t.title(title)
        t.transient(owner.win)
        t.resizable(False, False)
        left = ttk.Frame(t, padding=8)
        left.pack(side="left", fill="y")
        right = ttk.Frame(t, padding=(0, 8, 8, 8))
        right.pack(side="left", fill="both")
        self.v = {k: tk.StringVar(value=str(self.f[k]) if not isinstance(self.f[k], float) else fnum(self.f[k], 4))
                  for k in ("tip", "nume", "plan", "decalaj", "dist", "sens", "axa", "unghi")}
        self.v_tot = tk.BooleanVar(value=bool(self.f.get("prin_tot")))
        r = 0

        def row(lbl, w):
            nonlocal r
            ttk.Label(left, text=lbl).grid(row=r, column=0, sticky="w", pady=2)
            w.grid(row=r, column=1, sticky="we", pady=2, padx=(6, 0))
            r += 1
            return w
        row("Operatia", ttk.Combobox(left, textvariable=self.v["tip"], values=TIPURI, state="readonly", width=22))
        row("Nume (optional)", ttk.Entry(left, textvariable=self.v["nume"], width=25))
        g = ttk.LabelFrame(left, text="Schita", padding=4)
        g.grid(row=r, column=0, columnspan=2, sticky="we", pady=(6, 2))
        r += 1
        self.lbl_sk = ttk.Label(g, text="-", wraplength=260, justify="left")
        self.lbl_sk.pack(anchor="w")
        bf = ttk.Frame(g)
        bf.pack(fill="x", pady=(3, 0))
        if owner.app is not None:
            ttk.Button(bf, text="Din DXF Manager", command=self.from_app).pack(side="left")
            ttk.Button(bf, text="Editeaza in DXF Manager", command=self.edit_in_app).pack(side="left", padx=3)
        ttk.Button(bf, text="Fisier DXF...", command=self.from_file).pack(side="left")
        row("Plan de lucru", ttk.Combobox(left, textvariable=self.v["plan"], values=tuple(PLANURI), state="readonly",
                                          width=22))
        row("Plan de pornire:\ndecalaj [mm]", ttk.Entry(left, textvariable=self.v["decalaj"], width=25))
        self.ext = ttk.LabelFrame(left, text="Extrudare / decupare", padding=4)
        self.ext.grid(row=r, column=0, columnspan=2, sticky="we", pady=(6, 2))
        r += 1
        ttk.Label(self.ext, text="Distanta [mm]\n(implicita)").grid(row=0, column=0, sticky="w")
        ttk.Entry(self.ext, textvariable=self.v["dist"], width=12).grid(row=0, column=1, sticky="w", padx=6)
        self.cb_tot = ttk.Checkbutton(self.ext, text="Prin tot", variable=self.v_tot, command=self.preview)
        self.cb_tot.grid(row=0, column=2, sticky="w")
        self.rev = ttk.LabelFrame(left, text="Revolutie", padding=4)
        self.rev.grid(row=r, column=0, columnspan=2, sticky="we", pady=(6, 2))
        r += 1
        ttk.Label(self.rev, text="Axa").grid(row=0, column=0, sticky="w")
        ttk.Combobox(self.rev, textvariable=self.v["axa"], values=AXE_REV, state="readonly", width=20).grid(
            row=0, column=1, sticky="w", padx=6)
        ttk.Label(self.rev, text="Unghi [grd]").grid(row=1, column=0, sticky="w", pady=(3, 0))
        ttk.Entry(self.rev, textvariable=self.v["unghi"], width=12).grid(row=1, column=1, sticky="w", padx=6,
                                                                         pady=(3, 0))
        row("Sens", ttk.Combobox(left, textvariable=self.v["sens"], values=SENSURI, state="readonly", width=22))
        self.lbl_err = ttk.Label(left, text="", foreground="#b00020", wraplength=300, justify="left")
        self.lbl_err.grid(row=r, column=0, columnspan=2, sticky="w", pady=(6, 0))
        r += 1
        bf = ttk.Frame(left)
        bf.grid(row=r, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(bf, text="Previzualizare", command=self.apply_preview).pack(side="left")
        ttk.Button(bf, text="OK", command=self.ok).pack(side="left", padx=4)
        ttk.Button(bf, text="Anulare", command=self.cancel).pack(side="left")
        self.fig = Figure(figsize=(4.6, 3.6), dpi=90, facecolor="white")
        self.ax = self.fig.add_axes([0.02, 0.02, 0.96, 0.9])
        self.cv = FigureCanvasTkAgg(self.fig, master=right)
        self.cv.get_tk_widget().pack(fill="both", expand=True)
        self.cv.mpl_connect("button_press_event", self.on_click)
        ttk.Label(right, text="Click pe un contur = il alegeti / il scoateti. Contururile alese cu aceeasi distanta se "
                              "imbina (contur in contur = gol); un contur cu distanta proprie devine corp separat.",
                  wraplength=410, justify="left", foreground="#444").pack(anchor="w", pady=(4, 2))
        cf = ttk.LabelFrame(right, text="Contururi", padding=4)
        cf.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(cf, columns=("nr", "ales", "contur", "dist"), show="headings", height=6,
                                 selectmode="browse")
        for c_, t_, w_ in (("nr", "Nr", 36), ("ales", "Ales", 42), ("contur", "Contur", 220), ("dist", "Distanta", 90)):
            self.tree.heading(c_, text=t_)
            self.tree.column(c_, width=w_, anchor="w" if c_ == "contur" else "center", stretch=c_ == "contur")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._tree_sel())
        self.tree.bind("<Double-Button-1>", lambda e: self._tree_toggle())
        bf2 = ttk.Frame(cf)
        bf2.pack(fill="x", pady=(4, 0))
        for txt_, cmd_ in (("Toate", self.sel_all), ("Niciunul", self.sel_none), ("Doar exteriorul", self.sel_outer)):
            ttk.Button(bf2, text=txt_, command=cmd_).pack(side="left", padx=(0, 3))
        bf3 = ttk.Frame(cf)
        bf3.pack(fill="x", pady=(4, 0))
        self.lbl_own = ttk.Label(bf3, text="Distanta proprie a conturului:")
        self.lbl_own.pack(side="left")
        self.v_own = tk.StringVar()
        self.e_own = ttk.Entry(bf3, textvariable=self.v_own, width=9)
        self.e_own.pack(side="left", padx=4)
        self.e_own.bind("<Return>", lambda e: self.set_own())
        self.b_own = ttk.Button(bf3, text="Aplica", command=self.set_own)
        self.b_own.pack(side="left")
        ttk.Label(bf3, text="(gol = implicita)", foreground="#666").pack(side="left", padx=4)
        self.loops, self.sel = [], {}
        self._load_loops(keep=True)
        for k in ("tip", "plan", "sens", "axa"):
            self.v[k].trace_add("write", lambda *_a: self.preview())
        t.protocol("WM_DELETE_WINDOW", self.cancel)
        self.preview()
        t.grab_set()

    def collect(self):
        f = dict(self.f)
        f["tip"], f["nume"], f["plan"] = self.v["tip"].get(), self.v["nume"].get().strip(), self.v["plan"].get()
        f["sens"], f["axa"] = self.v["sens"].get(), self.v["axa"].get()
        f["prin_tot"] = bool(self.v_tot.get())
        f["contururi"] = self.selection_value()
        for k in ("decalaj", "dist", "unghi"):
            try:
                f[k] = num(self.v[k].get())
            except ValueError:
                raise ValueError(f"Valoare gresita la {k}: {self.v[k].get()!r}")
        return f

    def preview(self):
        """Schita in planul ei (fete umplute, gauri goale, axa revolutiei) + campurile potrivite tipului."""
        tip = self.v["tip"].get()
        rev = tip in ("Revolutie", "Decupare revolutie")
        (self.rev if rev else self.ext).grid()
        (self.ext if rev else self.rev).grid_remove()
        if tip == "Decupare":
            self.cb_tot.grid()
        else:
            self.cb_tot.grid_remove()
        ax = self.ax
        ax.clear()
        ax.set_aspect("equal")
        ax.axis("off")
        sk = self.f.get("schita")
        if not sk:
            self.lbl_sk.config(text="Nicio schita. Luati-o din DXF Manager sau dintr-un fisier DXF.")
            ax.set_title("fara schita", fontsize=9)
            self.cv.draw_idle()
            return
        loops = self.loops
        if not loops:
            if not self.lbl_sk.cget("text").startswith("Schita nu"):
                self.lbl_sk.config(text="Schita nu are niciun contur inchis.")
        else:
            self.lbl_sk.config(text=f"{self.f.get('sursa') or 'schita'}: {len(loops)} contur(uri) inchise, "
                                    f"{len(self.sel)} alese")
        from matplotlib.path import Path
        from matplotlib.patches import PathPatch
        xs, ys = [0.0], [0.0]
        ftmp = dict(self.f, tip=tip, contururi=self.selection_value())
        try:
            regs = feature_regions(ftmp, loops) if loops else []
        except ValueError:
            regs = []
        for outer, holes, dd in regs:
            verts, codes = [], []
            for segs in [outer] + holes:
                pts = [q for g in segs for q in seg_points(g)]
                verts += pts + [pts[0]]
                codes += [Path.MOVETO] + [Path.LINETO] * (len(pts) - 1) + [Path.CLOSEPOLY]
            if tip in SCADE:
                col = "#f4b6b6" if dd is None else "#e98f8f"
            else:
                col = "#b9cde6" if dd is None else "#8fb3dd"
            ax.add_patch(PathPatch(Path(verts, codes), facecolor=col, edgecolor="none", zorder=1))
        span = 1.0
        for L in loops:
            x0, y0, x1, y1 = L["P"].bounds
            span = max(span, x1 - x0, y1 - y0)
        for i, L in enumerate(loops):
            pts = [q for g in L["segs"] for q in seg_points(g)]
            pts.append(pts[0])
            xs += [q[0] for q in pts]
            ys += [q[1] for q in pts]
            on = i in self.sel
            ax.plot([q[0] for q in pts], [q[1] for q in pts], "-" if on else "--", color="#203040" if on else "#9a9a9a",
                    lw=1.4 if on else 0.9, zorder=2)
            rp = L["P"].representative_point() if not L["desc"].startswith("cerc") else None
            cx, cy = (rp.x, rp.y) if rp is not None else L["c"]
            if on and not rev and self.sel[i] is not None:
                lab = f"{i + 1}: {fnum(self.sel[i])}"
            else:
                lab = str(i + 1)
            ax.text(cx, cy, lab, fontsize=8, ha="center", va="center", zorder=3,
                    color="#102030" if on else "#888888",
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75))
        ax.plot([0], [0], "+", color="k", ms=10)
        if rev:
            try:
                p, d = revolve_axis_2d(self.collect())
                L = max(max(xs) - min(xs), max(ys) - min(ys)) * 0.7 + 5
                ax.plot([p[0] - d[0] * L, p[0] + d[0] * L], [p[1] - d[1] * L, p[1] + d[1] * L], "-.", color="#c00000",
                        lw=1.2)
            except ValueError:
                pass
        plan = self.v["plan"].get()
        hx = {"XY": "X", "XZ": "X", "YZ": "Y"}[plan]
        hy = {"XY": "Y", "XZ": "Z", "YZ": "Z"}[plan]
        ax.set_title(f"Schita in planul {plan}  (orizontal {hx}, vertical {hy})", fontsize=9)
        ax.autoscale_view()
        ax.margins(0.08)
        self.cv.draw_idle()

    def _set_sketch(self, text, src):
        self.f["schita"], self.f["sursa"] = text, src
        if not self.v["nume"].get().strip():
            self.v["nume"].set(src)
        self._load_loops(keep=True)
        self.preview()

    # ------------------------------------------------ alegerea contururilor
    def _load_loops(self, keep):
        """Contururile schitei; alegerea operatiei se pastreaza daca toate contururile alese mai exista."""
        self.note = ""
        try:
            self.loops = sketch_loops(self.f["schita"]) if self.f.get("schita") else []
        except Exception:
            self.loops = []
        self.sel = {}
        if keep and self.f.get("contururi") is not None:
            try:
                self.sel = {i: d for i, d in chosen(self.f, self.loops)}
            except ValueError:
                self.sel = {}
                self.note = "Schita s-a schimbat: alegerea contururilor a fost refacuta (toate alese)."
        if not self.sel and (self.f.get("contururi") is None or self.note):
            self.sel = {i: None for i in range(len(self.loops))}
        self.fill_tree()
        if self.note:
            self.lbl_err.config(text=self.note)

    def selection_value(self):
        """None = toate contururile, cu distanta operatiei; altfel lista contururilor alese."""
        if len(self.sel) == len(self.loops) and all(d is None for d in self.sel.values()):
            return None
        return [selection_entry(self.loops[i], self.sel[i]) for i in sorted(self.sel)]

    def fill_tree(self):
        cur = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        for i, L in enumerate(self.loops):
            d = self.sel.get(i)
            self.tree.insert("", "end", iid=str(i), values=(i + 1, "☑" if i in self.sel else "☐", L["desc"],
                                                            "-" if i not in self.sel else
                                                            ("implicita" if d is None else fnum(d))))
        if cur and self.tree.exists(cur[0]):
            self.tree.selection_set(cur[0])

    def toggle(self, i):
        if i in self.sel:
            del self.sel[i]
        else:
            self.sel[i] = None
        self.fill_tree()
        self.tree.selection_set(str(i))
        self.tree.see(str(i))
        self.preview()

    def on_click(self, ev):
        """Click pe schita: cel mai mic contur care contine punctul sau, langa o margine, conturul ei."""
        if ev.xdata is None or not self.loops:
            return
        from shapely.geometry import Point
        q = Point(ev.xdata, ev.ydata)
        x0, x1 = self.ax.get_xlim()
        tol = abs(x1 - x0) * 0.015
        near = [i for i, L in enumerate(self.loops) if L["P"].exterior.distance(q) <= tol]
        inside = [i for i, L in enumerate(self.loops) if L["P"].contains(q)]
        cand = near or inside
        if not cand:
            return
        self.toggle(min(cand, key=lambda i: self.loops[i]["area"]))

    def _tree_sel(self):
        s_ = self.tree.selection()
        if not s_:
            return
        i = int(s_[0])
        d = self.sel.get(i)
        self.v_own.set("" if d is None else fnum(d))

    def _tree_toggle(self):
        s_ = self.tree.selection()
        if s_:
            self.toggle(int(s_[0]))

    def set_own(self):
        """Distanta proprie a conturului ales in lista (gol = distanta operatiei)."""
        s_ = self.tree.selection()
        if not s_:
            self.lbl_err.config(text="Alegeti intai conturul in lista.")
            return
        i = int(s_[0])
        t_ = self.v_own.get().strip()
        try:
            d = None if not t_ else num(t_)
        except ValueError:
            self.lbl_err.config(text=f"Distanta gresita: {t_!r}")
            return
        if d is not None and d <= 0:
            self.lbl_err.config(text="Distanta trebuie sa fie mai mare ca 0.")
            return
        self.lbl_err.config(text="")
        self.sel[i] = d
        self.fill_tree()
        self.preview()

    def sel_all(self):
        self.sel = {i: self.sel.get(i) for i in range(len(self.loops))}
        self.fill_tree()
        self.preview()

    def sel_none(self):
        self.sel = {}
        self.fill_tree()
        self.preview()

    def sel_outer(self):
        """Doar contururile care nu sunt in alt contur (placa fara gaurile ei)."""
        out = {}
        for i, L in enumerate(self.loops):
            pt = L["P"].representative_point()
            if not any(j != i and M["area"] > L["area"] and M["P"].contains(pt) for j, M in enumerate(self.loops)):
                out[i] = self.sel.get(i)
        self.sel = out
        self.fill_tree()
        self.preview()

    def from_app(self):
        a = self.owner.app
        if a is None or getattr(a, "doc", None) is None:
            self.mb.showinfo("Piesa 3D", "Nu este deschis niciun desen in DXF Manager.", parent=self.top)
            return
        sel = [e for e in getattr(a, "sel", []) if e.is_alive] if getattr(a, "sel", None) else None
        name = os.path.splitext(os.path.basename(getattr(a, "doc_path", None) or "schita"))[0] or "schita"
        self._set_sketch(sketch_text_from_doc(a.doc, sel or None), name + (" (selectie)" if sel else ""))

    def from_file(self):
        p = self.fd.askopenfilename(parent=self.top, title="Schita", filetypes=[("Desene", "*.dxf *.pld"),
                                                                                  ("Toate", "*.*")])
        if not p:
            return
        try:
            doc = dm.read_dxf(p)
        except Exception as ex:
            self.mb.showerror("Piesa 3D", f"Fisierul nu se poate citi:\n{ex}", parent=self.top)
            return
        self._set_sketch(doc_to_text(doc), os.path.splitext(os.path.basename(p))[0])

    def edit_in_app(self):
        """Schita se deschide in DXF Manager; dupa modificare: butonul Din DXF Manager."""
        a = self.owner.app
        sk = self.f.get("schita")
        if not sk:
            self.mb.showinfo("Piesa 3D", "Operatia nu are inca schita - desenati-o in DXF Manager si apasati "
                                         "Din DXF Manager.", parent=self.top)
            return
        if not a.confirm_discard():
            return
        d = os.path.join(dm.DATA_DIR, "export", "schite3d")
        os.makedirs(d, exist_ok=True)
        nm = "".join(c if c.isalnum() or c in "-_" else "_" for c in (self.f.get("sursa") or "schita"))
        p = os.path.join(d, f"{nm}.dxf")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(sk)
        a.load_file(p)
        a.lift()
        self.mb.showinfo("Piesa 3D", "Schita este deschisa in DXF Manager.\nDupa modificare reveniti aici si "
                                     "apasati Din DXF Manager.", parent=self.top)

    def apply_preview(self):
        try:
            f = self.collect()
        except ValueError as ex:
            self.lbl_err.config(text=str(ex))
            return
        self.lbl_err.config(text="")
        err = self.owner.preview_feature(f)
        if err:
            self.lbl_err.config(text=err)

    def ok(self):
        try:
            f = self.collect()
        except ValueError as ex:
            self.lbl_err.config(text=str(ex))
            return
        if not f.get("schita"):
            self.lbl_err.config(text="Operatia nu are schita.")
            return
        if not self.sel:
            self.lbl_err.config(text="Nu este ales niciun contur.")
            return
        self.result = f
        self.top.grab_release()
        self.top.destroy()

    def cancel(self):
        self.result = None
        self.top.grab_release()
        self.top.destroy()
        self.owner.preview_feature(None)


class Piesa3DWindow:
    """Fereastra Piesa 3D. app = DXF Manager (sau None cand programul ruleaza separat)."""

    def __init__(self, master, app=None, path=None):
        tk, ttk, mb, fd = _tk()
        self.tk_, self.mb, self.fd = tk, mb, fd
        self.app = app
        self.win = w = tk.Toplevel(master)
        w.title("Piesa 3D")
        w.geometry("1300x820")
        self.features, self.errs, self.solid = [], {}, None
        self.path, self.modified = None, False
        self.mat = tk.StringVar(value=MATERIALE[0][0])
        self.scene = None
        self._img = None
        self._drag = None
        self._pending = None
        # ---- bara de sus
        bar = ttk.Frame(w, padding=(6, 4))
        bar.pack(fill="x")
        for txt, cmd in (("Nou", self.new), ("Deschide...", self.open), ("Salveaza", self.save),
                         ("Salveaza ca...", self.save_as)):
            ttk.Button(bar, text=txt, command=cmd).pack(side="left", padx=(0, 3))
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=6)
        for t_ in TIPURI:
            ttk.Button(bar, text="+ " + t_, command=lambda t_=t_: self.add(t_)).pack(side="left", padx=(0, 3))
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=6)
        ttk.Button(bar, text="Export STEP", command=lambda: self.export("step")).pack(side="left", padx=(0, 3))
        ttk.Button(bar, text="Export STL", command=lambda: self.export("stl")).pack(side="left")
        ttk.Button(bar, text="Manual", command=self.manual).pack(side="right")
        vb = ttk.Frame(w, padding=(6, 0, 6, 4))
        vb.pack(fill="x")
        ttk.Label(vb, text="Vedere:").pack(side="left")
        for txt, key in (("Izometric", "iso"), ("Fata", "fata"), ("Sus", "sus"), ("Dreapta", "dreapta"),
                         ("Stanga", "stanga"), ("Spate", "spate"), ("Jos", "jos")):
            ttk.Button(vb, text=txt, width=9, command=lambda k=key: self.view(k)).pack(side="left", padx=(3, 0))
        ttk.Button(vb, text="Incadreaza", command=self.fit).pack(side="left", padx=(10, 0))
        ttk.Label(vb, text="   Material:").pack(side="left")
        cb = ttk.Combobox(vb, textvariable=self.mat, values=[m for m, _r in MATERIALE], state="readonly", width=14)
        cb.pack(side="left", padx=3)
        cb.bind("<<ComboboxSelected>>", lambda e: self.update_info())
        ttk.Label(vb, text="   Mouse: stanga = rotire, mijloc / dreapta = deplasare, rotita = zoom",
                  foreground="#555").pack(side="left")
        # ---- arbore + vedere
        body = ttk.Frame(w)
        body.pack(fill="both", expand=True)
        lf = ttk.LabelFrame(body, text="Arborele piesei", padding=4)
        lf.pack(side="left", fill="y", padx=(6, 0), pady=(0, 6))
        self.lst = tk.Listbox(lf, width=46, activestyle="none", font=("Segoe UI", 10), exportselection=False)
        self.lst.pack(fill="both", expand=True)
        self.lst.bind("<<ListboxSelect>>", lambda e: self.on_select())
        self.lst.bind("<Double-Button-1>", lambda e: self.edit())
        bf = ttk.Frame(lf)
        bf.pack(fill="x", pady=(4, 0))
        for txt, cmd in (("Editeaza", self.edit), ("Sterge", self.delete), ("Sus", lambda: self.move(-1)),
                         ("Jos", lambda: self.move(1)), ("Suprima", self.toggle)):
            ttk.Button(bf, text=txt, width=8, command=cmd).pack(side="left", padx=(0, 2))
        self.lbl_err = ttk.Label(lf, text="", foreground="#b00020", wraplength=330, justify="left")
        self.lbl_err.pack(fill="x", pady=(6, 0))
        self.cv = tk.Canvas(body, bg="white", highlightthickness=0, cursor="fleur")
        self.cv.pack(side="left", fill="both", expand=True, padx=6, pady=(0, 6))
        self.status = ttk.Label(w, text="Se incarca nucleul 3D (OpenCASCADE)...", relief="sunken", anchor="w",
                                padding=(6, 2))
        self.status.pack(fill="x", side="bottom")
        cv = self.cv
        cv.bind("<Configure>", lambda e: self.redraw(resize=True))
        cv.bind("<ButtonPress-1>", lambda e: self._press(e, "rot"))
        cv.bind("<ButtonPress-2>", lambda e: self._press(e, "pan"))
        cv.bind("<ButtonPress-3>", lambda e: self._press(e, "pan"))
        for b in ("<B1-Motion>", "<B2-Motion>", "<B3-Motion>"):
            cv.bind(b, self._motion)
        cv.bind("<MouseWheel>", self._wheel)
        w.protocol("WM_DELETE_WINDOW", self.close)
        w.update_idletasks()
        w.after(30, lambda: self._start(path))

    # ---------------------------------------------------- pornire
    def _start(self, path):
        self.win.config(cursor="watch")
        self.win.update()
        try:
            kernel()
            self.scene = Scene(max(self.cv.winfo_width(), 200), max(self.cv.winfo_height(), 200))
        except Exception as ex:
            self.win.config(cursor="")
            self.mb.showerror("Piesa 3D", f"Nucleul 3D nu se poate incarca:\n{ex}", parent=self.win)
            return
        self.win.config(cursor="")
        if path:
            self.load(path)
        else:
            self.rebuild()

    # ---------------------------------------------------- vedere
    def redraw(self, resize=False):
        if self.scene is None:
            return
        w, h = self.cv.winfo_width(), self.cv.winfo_height()
        if w < 20 or h < 20:
            return
        if resize:
            self.scene.size(w, h)
        from PIL import Image, ImageTk
        a = self.scene.image()
        self._img = ImageTk.PhotoImage(Image.fromarray(a))
        self.cv.delete("all")
        self.cv.create_image(0, 0, image=self._img, anchor="nw")

    def _schedule(self):
        if self._pending is None:
            self._pending = self.win.after(8, self._do_redraw)

    def _do_redraw(self):
        self._pending = None
        self.redraw()

    def _press(self, e, mode):
        self._drag = (mode, e.x, e.y)

    def _motion(self, e):
        if self._drag is None or self.scene is None:
            return
        mode, x0, y0 = self._drag
        dx, dy = e.x - x0, e.y - y0
        self._drag = (mode, e.x, e.y)
        if mode == "rot":
            self.scene.rotate(dx, dy)
        else:
            self.scene.pan(dx, dy)
        self._schedule()

    def _wheel(self, e):
        if self.scene is None:
            return
        self.scene.zoom(1.2 if e.delta > 0 else 1 / 1.2, e.x, e.y)
        self._schedule()

    def view(self, key):
        if self.scene:
            self.scene.view(key)
            self.redraw()

    def fit(self):
        if self.scene:
            self.scene.fit()
            self.redraw()

    # ---------------------------------------------------- arbore
    def refresh_list(self, keep=None):
        self.lst.delete(0, "end")
        for i, f in enumerate(self.features):
            lab = feature_label(i, f)
            if i in self.errs:
                lab = "! " + lab
            self.lst.insert("end", lab)
            if i in self.errs:
                self.lst.itemconfig(i, foreground="#b00020")
            elif not f.get("activ", True):
                self.lst.itemconfig(i, foreground="#888888")
        if keep is not None and 0 <= keep < len(self.features):
            self.lst.selection_set(keep)
            self.lst.see(keep)
        msg = "\n".join(f"Operatia {i + 1}: {m}" for i, m in sorted(self.errs.items()))
        self.lbl_err.config(text=msg)

    def selected(self):
        s = self.lst.curselection()
        return s[0] if s else None

    def on_select(self):
        i = self.selected()
        if self.scene is not None:
            self.scene.set_sketch(self.features[i] if i is not None else None)
            self.redraw()

    def rebuild(self, keep=None, fit=False):
        if self.scene is None:
            return
        self.win.config(cursor="watch")
        self.win.update_idletasks()
        try:
            self.solid, self.errs = build(self.features)
        finally:
            self.win.config(cursor="")
        first = self.scene.bounds is None
        self.scene.set_solid(self.solid)
        i = keep if keep is not None else self.selected()
        self.scene.set_sketch(self.features[i] if i is not None and i < len(self.features) else None)
        if fit or first:
            self.scene.fit()
        self.refresh_list(keep=i)
        self.redraw()
        self.update_info()

    def update_info(self):
        if self.solid is None:
            self.status.config(text="Piesa goala - adaugati o Extrudare sau o Revolutie (schita din DXF Manager).")
            return
        V = volume_mm3(self.solid)
        ro = dict(MATERIALE).get(self.mat.get(), 7.85)
        bb = self.solid.bounding_box()
        self.status.config(text=f"Volum {fnum(V / 1000, 3)} cm3   Masa {fnum(V * ro / 1e6, 3)} kg ({self.mat.get()} "
                                f"{fnum(ro)} kg/dm3)   Gabarit {fnum(bb.size.X)} x {fnum(bb.size.Y)} x "
                                f"{fnum(bb.size.Z)} mm   Operatii: {len(self.features)}")

    def preview_feature(self, f):
        """Previzualizare din dialog: arborele cu operatia f in locul celei editate (sau la sfarsit)."""
        feats = list(self.features)
        idx = getattr(self, "_editing", None)
        if f is not None:
            if idx is None:
                feats.append(f)
            else:
                feats[idx] = f
        solid, errs = build(feats)
        self.scene.set_solid(solid)
        self.scene.set_sketch(f)
        self.redraw()
        k = (len(feats) - 1) if idx is None else idx
        return errs.get(k) if f is not None else None

    def add(self, tip):
        if self.scene is None:
            return
        f = new_feature(tip)
        if tip in SCADE and self.features:
            last = self.features[-1]
            f["plan"] = last["plan"]
        self._editing = None
        d = FeatureDialog(self, f, "Operatie noua - " + tip)
        self.win.wait_window(d.top)
        if d.result:
            self.features.append(d.result)
            self.modified = True
            self.rebuild(keep=len(self.features) - 1, fit=len(self.features) == 1)
        else:
            self.rebuild()

    def edit(self):
        i = self.selected()
        if i is None or self.scene is None:
            return
        self._editing = i
        d = FeatureDialog(self, self.features[i], f"Operatia {i + 1} - {self.features[i]['tip']}")
        self.win.wait_window(d.top)
        self._editing = None
        if d.result:
            self.features[i] = d.result
            self.modified = True
        self.rebuild(keep=i)

    def delete(self):
        i = self.selected()
        if i is None:
            return
        if not self.mb.askyesno("Piesa 3D", f"Stergeti operatia {i + 1}?", parent=self.win):
            return
        del self.features[i]
        self.modified = True
        self.rebuild(keep=min(i, len(self.features) - 1) if self.features else None)

    def move(self, d):
        i = self.selected()
        if i is None or not 0 <= i + d < len(self.features):
            return
        F = self.features
        F[i], F[i + d] = F[i + d], F[i]
        self.modified = True
        self.rebuild(keep=i + d)

    def toggle(self):
        i = self.selected()
        if i is None:
            return
        self.features[i]["activ"] = not self.features[i].get("activ", True)
        self.modified = True
        self.rebuild(keep=i)

    # ---------------------------------------------------- fisiere
    def _ask_discard(self):
        if not self.modified:
            return True
        a = self.mb.askyesnocancel("Piesa 3D", "Piesa are modificari nesalvate. Le salvez?", parent=self.win)
        if a is None:
            return False
        return self.save() if a else True

    def new(self):
        if not self._ask_discard():
            return
        self.features, self.path, self.modified = [], None, False
        self.win.title("Piesa 3D")
        self.rebuild(fit=True)

    def _dir(self):
        d = os.path.join(dm.DATA_DIR, "piese3d")
        os.makedirs(d, exist_ok=True)
        return d

    def open(self):
        if not self._ask_discard():
            return
        p = self.fd.askopenfilename(parent=self.win, title="Deschide piesa", initialdir=self._dir(),
                                    filetypes=[("Piesa 3D", "*.p3d"), ("Toate", "*.*")])
        if p:
            self.load(p)

    def load(self, p):
        try:
            self.features, _d = load_project(p)
        except Exception as ex:
            self.mb.showerror("Piesa 3D", f"Piesa nu se poate citi:\n{ex}", parent=self.win)
            return
        self.path, self.modified = p, False
        self.win.title(f"Piesa 3D - {os.path.basename(p)}")
        self.rebuild(fit=True)

    def save(self):
        if not self.path:
            return self.save_as()
        try:
            save_project(self.path, self.features)
        except OSError as ex:
            self.mb.showerror("Piesa 3D", f"Nu pot salva:\n{ex}", parent=self.win)
            return False
        self.modified = False
        self.status.config(text=f"Salvat: {self.path}")
        return True

    def save_as(self):
        p = self.fd.asksaveasfilename(parent=self.win, title="Salveaza piesa", initialdir=self._dir(),
                                      defaultextension=".p3d", filetypes=[("Piesa 3D", "*.p3d")])
        if not p:
            return False
        self.path = p
        self.win.title(f"Piesa 3D - {os.path.basename(p)}")
        return self.save()

    def export(self, kind):
        if self.solid is None:
            self.mb.showinfo("Piesa 3D", "Piesa este goala.", parent=self.win)
            return
        base = os.path.splitext(os.path.basename(self.path))[0] if self.path else "piesa"
        p = self.fd.asksaveasfilename(parent=self.win, title=f"Export {kind.upper()}", initialdir=self._dir(),
                                      initialfile=base + "." + kind, defaultextension="." + kind,
                                      filetypes=[(kind.upper(), "*." + kind)])
        if not p:
            return
        try:
            (export_step if kind == "step" else export_stl)(self.solid, p)
        except Exception as ex:
            self.mb.showerror("Piesa 3D", f"Exportul a esuat:\n{ex}", parent=self.win)
            return
        self.status.config(text=f"Exportat: {p}")

    def manual(self):
        """Deschide Manual_Piesa3D.pdf (langa program sau in manual\\)."""
        here = os.path.dirname(os.path.abspath(__file__))
        for p in (os.path.join(dm.BASE, MANUAL), os.path.join(here, MANUAL), os.path.join(here, "manual", MANUAL),
                  os.path.join(dm.BASE, "manual", MANUAL)):
            if os.path.exists(p):
                os.startfile(p)
                return
        self.mb.showinfo("Piesa 3D", f"Manualul {MANUAL} nu a fost gasit.", parent=self.win)

    def close(self):
        if self._ask_discard():
            self.win.destroy()


# ============================================================ exemplu + verificari
def demo_features():
    """Flansa: disc cu butuc si alezaj (revolutie), 4 gauri de prindere (decupare prin tot), canal de pana (decupare)."""
    prof = demo_sketch([("LWPOLYLINE", [(10, 10, 0), (60, 10, 0), (60, 22, 0), (25, 22, 0), (25, 50, 0),
                                        (10, 50, 0)])])
    gauri = demo_sketch([("CIRCLE", (45 * math.cos(math.radians(a)), 45 * math.sin(math.radians(a))), 5.5)
                         for a in (45, 135, 225, 315)])
    pana = demo_sketch([("LWPOLYLINE", [(-4, 0, 0), (4, 0, 0), (4, 13.3, 0), (-4, 13.3, 0)])])
    return [new_feature("Revolutie", nume="corp flansa", plan="XZ", schita=prof, sursa="profil flansa",
                        axa=AXE_REV[1], unghi=360.0),
            new_feature("Decupare", nume="4 gauri prindere", plan="XY", schita=gauri, sursa="gauri",
                        prin_tot=True),
            new_feature("Decupare", nume="canal pana", plan="XY", schita=pana, sursa="pana", prin_tot=True)]


def verificari(log=print):
    """Verificari numerice fara ecran -> (numar corecte, numar total)."""
    K = kernel()
    res = []

    def chk(name, got, exp, tol=1e-3):
        ok = abs(got - exp) <= tol * max(1.0, abs(exp))
        res.append(ok)
        log(f"{'OK ' if ok else 'GRESIT'} {name}: {got:.4f} (asteptat {exp:.4f})")

    # 1. placa 50 x 30 x 10 cu doua gauri d10 (insula in gaura = material)
    sk = demo_sketch([("LWPOLYLINE", [(0, 0, 0), (50, 0, 0), (50, 30, 0), (0, 30, 0)]),
                      ("CIRCLE", (12, 15), 5.0), ("CIRCLE", (38, 15), 5.0), ("CIRCLE", (38, 15), 2.0)])
    s, e = build([new_feature("Extrudare", schita=sk, dist=10)])
    chk("placa cu gauri si insula", volume_mm3(s), (1500 - 2 * math.pi * 25 + math.pi * 4) * 10)
    s, e = build([new_feature("Extrudare", schita=sk, dist=10, sens="simetric")])
    chk("extrudare simetrica, z min", s.bounding_box().min.Z, -5.0)
    s, e = build([new_feature("Extrudare", schita=sk, dist=10, sens="invers")])
    chk("extrudare inversa, z max", s.bounding_box().max.Z, 0.0)
    # 2. arc (bulge) - placuta cu capat rotunjit
    sk2 = demo_sketch([("LWPOLYLINE", [(0, 0, 0), (50, 0, 1.0), (50, 30, 0), (0, 30, 0)])])
    s, e = build([new_feature("Extrudare", schita=sk2, dist=4)])
    chk("contur cu arc", volume_mm3(s), (1500 + math.pi * 15 ** 2 / 2) * 4)
    # 3. revolutie in jurul axei X: cilindru R10 L40, apoi 180 grade
    sk3 = demo_sketch([("LWPOLYLINE", [(0, 0, 0), (40, 0, 0), (40, 10, 0), (0, 10, 0)])])
    s, e = build([new_feature("Revolutie", schita=sk3, axa=AXE_REV[0], unghi=360)])
    chk("revolutie 360 axa X", volume_mm3(s), math.pi * 100 * 40)
    s, e = build([new_feature("Revolutie", schita=sk3, axa=AXE_REV[0], unghi=180)])
    chk("revolutie 180", volume_mm3(s), math.pi * 100 * 40 / 2)
    # 4. revolutie in jurul unei linii AXE (inel R int 20, R ext 30, h 10, axa x = -20 verticala)
    sk4 = demo_sketch([("LWPOLYLINE", [(0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0)]),
                       ("LINE", (-20, -5), (-20, 20), "AXE")])
    s, e = build([new_feature("Revolutie", schita=sk4, axa=AXE_REV[2], unghi=360)])
    chk("revolutie in jurul liniei AXE", volume_mm3(s), math.pi * (30 ** 2 - 20 ** 2) * 10)
    # 5. planuri + decalaj + decupare prin tot + decupare revolutie
    feats = [new_feature("Extrudare", schita=sk3, dist=20, plan="XY")]
    feats.append(new_feature("Decupare", plan="XZ", decalaj=-10, prin_tot=True,
                             schita=demo_sketch([("CIRCLE", (20, 10), 3.0)])))
    s, e = build(feats)
    chk("decupare prin tot pe XZ", volume_mm3(s), 400 * 20 - math.pi * 9 * 10)
    feats = [new_feature("Revolutie", schita=sk3, axa=AXE_REV[0]),
             new_feature("Decupare revolutie", schita=demo_sketch(
                 [("LWPOLYLINE", [(18, 8, 0), (22, 8, 0), (22, 12, 0), (18, 12, 0)])]), axa=AXE_REV[0])]
    s, e = build(feats)
    chk("canal prin decupare revolutie", volume_mm3(s), math.pi * 100 * 40 - math.pi * (100 - 64) * 4)
    s, e = build([new_feature("Extrudare", schita=sk3, dist=5, plan="YZ", decalaj=7)])
    bb = s.bounding_box()
    chk("plan YZ decalat 7: x min", bb.min.X, 7.0)
    chk("plan YZ decalat 7: z max", bb.max.Z, 10.0)
    # 5b. alegerea contururilor: placa 100 x 60 x 10 + 3 cercuri ca cilindri de inaltimi diferite
    skp = demo_sketch([("LWPOLYLINE", [(0, 0, 0), (100, 0, 0), (100, 60, 0), (0, 60, 0)]),
                       ("CIRCLE", (20, 30), 8.0), ("CIRCLE", (50, 30), 6.0), ("CIRCLE", (80, 30), 4.0)])
    lp = sketch_loops(skp)
    chk("contururi gasite (placa + 3 cercuri)", float(len(lp)), 4.0)
    out = [L for L in lp if L["desc"].startswith("contur")]
    cr = sorted([L for L in lp if L["desc"].startswith("cerc")], key=lambda L: L["c"][0])
    placa = new_feature("Extrudare", schita=skp, dist=10, contururi=[selection_entry(out[0])])
    s, e = build([placa])
    chk("doar conturul exterior ales -> placa plina", volume_mm3(s), 6000 * 10)
    cil = new_feature("Extrudare", schita=skp, dist=5, decalaj=10,
                      contururi=[selection_entry(cr[0], 5), selection_entry(cr[1], 12), selection_entry(cr[2], 20)])
    s, e = build([placa, cil])
    Vc = math.pi * (64 * 5 + 36 * 12 + 16 * 20)
    chk("3 cilindri 5 / 12 / 20 de la planul Z = 10", volume_mm3(s), 60000 + Vc)
    chk("cel mai inalt cilindru ajunge la Z = 30", s.bounding_box().max.Z, 30.0)
    s, e = build([new_feature("Extrudare", schita=skp, dist=10,
                              contururi=[selection_entry(out[0]), selection_entry(cr[0])])])
    chk("placa + cerc cu aceeasi distanta -> gaura", volume_mm3(s), 60000 - math.pi * 64 * 10)
    s, e = build([new_feature("Extrudare", schita=skp, dist=10,
                              contururi=[selection_entry(out[0]), selection_entry(cr[0], 25)])])
    chk("placa + cerc cu distanta proprie 25 -> placa plina + cilindru", volume_mm3(s), 60000 + math.pi * 64 * 15)
    skp2 = demo_sketch([("LWPOLYLINE", [(0, 0, 0), (100, 0, 0), (100, 60, 0), (0, 60, 0)]),
                        ("CIRCLE", (20, 30), 8.0), ("CIRCLE", (50, 30), 6.0), ("CIRCLE", (80, 31), 4.0)])
    s, e = build([placa, dict(cil, schita=skp2)])
    chk("contur ales mutat in schita -> eroare clara", float(1 in e and "nu mai exista" in e[1]), 1.0)
    # 6. erori raportate, operatie suprimata
    s, e = build([new_feature("Decupare", schita=sk3, dist=5)])
    chk("decupare fara material -> eroare", float(0 in e), 1.0)
    s, e = build([new_feature("Extrudare", schita=sk3, dist=5), new_feature("Extrudare", schita=sk3, dist=50,
                                                                            activ=False)])
    chk("operatie suprimata", volume_mm3(s), 400 * 5)
    # 7. flansa exemplu, proiect, STEP
    F = demo_features()
    s, e = build(F)
    xs_ = np.linspace(-4, 4, 200001)
    a_in = float(np.trapezoid(np.sqrt(100 - xs_ ** 2), xs_))      # partea canalului aflata in alezaj
    Vfl = (math.pi * ((60 ** 2 - 100) * 12 + (25 ** 2 - 100) * 28) - 4 * math.pi * 5.5 ** 2 * 12
           - (8 * 13.3 - a_in) * 40)
    chk("flansa - erori", float(len(e)), 0.0)
    chk("flansa - volum (alezaj, 4 gauri, canal pana)", volume_mm3(s), Vfl, 1e-5)
    import tempfile
    d = tempfile.mkdtemp()
    p = os.path.join(d, "flansa.p3d")
    save_project(p, F)
    F2, _ = load_project(p)
    s2, _e = build(F2)
    chk("proiect salvat / citit", volume_mm3(s2), volume_mm3(s))
    export_step(s, os.path.join(d, "flansa.step"))
    s3 = K.import_step(os.path.join(d, "flansa.step"))
    chk("STEP exportat / citit", float(s3.volume), volume_mm3(s), 1e-4)
    export_stl(s, os.path.join(d, "flansa.stl"))
    chk("STL scris", float(os.path.getsize(os.path.join(d, "flansa.stl")) > 1000), 1.0)
    # 8. imagine
    sc = Scene(400, 300)
    sc.set_solid(s)
    sc.set_sketch(F[0])
    sc.view("iso")
    im = sc.image()
    chk("imagine 3D desenata", float(im.shape == (300, 400, 3) and int(im.std()) > 5), 1.0)
    n = sum(res)
    log(f"{n} / {len(res)} verificari corecte")
    return n, len(res)


def main():
    args = sys.argv[1:]
    if "--verificari" in args:
        n, t = verificari()
        sys.exit(0 if n == t else 1)
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    path = next((a for a in args if a.lower().endswith(".p3d")), None)
    w = Piesa3DWindow(root, None, path)
    if not path and "--exemplu" in args:
        w.features = demo_features()
        w.win.after(200, lambda: w.rebuild(fit=True))
    w.win.protocol("WM_DELETE_WINDOW", lambda: (w.close(), root.destroy() if not w.win.winfo_exists() else None))
    root.mainloop()


if __name__ == "__main__":
    main()
