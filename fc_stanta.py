# -*- coding: utf-8 -*-
"""Stanta Studio - scriptul rulat IN FreeCAD (freecad.exe fc_stanta.py, cu STANTA_JSON = modelul scris de
freecad_proiect.py). Construieste modelul 3D al stantei (piese colorate, grupate: partea de sus / de jos / banda),
plansele TechDraw cu cartus (ansamblu cu sectiune, lista de componenta, banda, fiecare placa cu vedere de sus +
sectiune + tabelul gaurilor, poansoanele, pilotii), salveaza <nume>.FCStd + <nume>.step si exporta plansele in PDF
(cate unul pe plansa, unite apoi de aplicatie) si DXF. Starea se scrie in _freecad_stare.txt (ultima linie GATA ...).
"""
import json
import math
import os
import sys
import time
import traceback

import FreeCAD as App
import Part

JPATH = os.environ.get("STANTA_JSON", "")
M = META = OUT = STATUS = PDIR = None


def load_model(path_or_model):
    """Modelul scris de freecad_proiect.py (fisier JSON sau dict) -> variabilele globale ale scriptului."""
    global M, META, OUT, STATUS, PDIR
    M = path_or_model if isinstance(path_or_model, dict) else json.load(open(path_or_model, encoding="utf-8"))
    META = M["meta"]
    OUT = META.get("out")
    if OUT:
        STATUS = os.path.join(OUT, "_freecad_stare.txt")
        PDIR = os.path.join(OUT, "desene_freecad")
        os.makedirs(PDIR, exist_ok=True)
        open(STATUS, "w", encoding="utf-8").close()


if JPATH:
    load_model(JPATH)

try:
    import FreeCADGui as Gui
    from PySide import QtWidgets
    GUI = bool(App.GuiUp)
except Exception:
    GUI = False


def status(msg):
    if STATUS:
        with open(STATUS, "a", encoding="utf-8") as fh:
            fh.write(msg + "\n")
    else:
        App.Console.PrintMessage(msg + "\n")


def pump(t=0.0):
    if GUI:
        t0 = time.time()
        while True:
            QtWidgets.QApplication.processEvents()
            if time.time() - t0 >= t:
                break
            time.sleep(0.02)


def fnum(v, d=2):
    s = f"{v:.{d}f}".rstrip("0").rstrip(".")
    return (s if s != "-0" else "0").replace(".", ",")


V = App.Vector
E = 1.0


# ============================================================ geometrie
def _arc_mid(g):
    cx, cy = g["c"]
    a0 = math.atan2(g["s"][1] - cy, g["s"][0] - cx)
    a1 = math.atan2(g["e"][1] - cy, g["e"][0] - cx)
    if g["ccw"]:
        t = (a1 - a0) % (2 * math.pi) or 2 * math.pi
        am = a0 + t / 2
    else:
        t = (a0 - a1) % (2 * math.pi) or 2 * math.pi
        am = a0 - t / 2
    return V(cx + g["R"] * math.cos(am), cy + g["R"] * math.sin(am), 0)


def _wire_segs(segs):
    edges = []
    for g in segs:
        a, b = V(g["s"][0], g["s"][1], 0), V(g["e"][0], g["e"][1], 0)
        if g["k"] == "L":
            if (a - b).Length > 1e-7:
                edges.append(Part.LineSegment(a, b).toShape())
        else:
            if (a - b).Length < 1e-7:                       # cerc intreg intr-un singur arc
                edges.append(Part.Circle(V(g["c"][0], g["c"][1], 0), V(0, 0, 1), g["R"]).toShape())
            else:
                edges.append(Part.Arc(a, _arc_mid(g), b).toShape())
    w = Part.Wire(Part.__sortEdges__(edges))
    if not w.isClosed():
        raise ValueError("contur deschis")
    return w


def _wire_pts(pts):
    P = [V(x, y, 0) for x, y in pts]
    if (P[0] - P[-1]).Length > 1e-9:
        P.append(P[0])
    return Part.makePolygon(P)


def _fixed(f):
    """Fata valida (repara autointersectiile microscopice ale contururilor taiate din poligoane) sau None."""
    if f.isValid() and f.Area > 1e-9:
        return f
    try:
        g = f.copy()
        g.fix(1e-5, 1e-6, 1e-3)
        if g.isValid() and g.Area > 1e-9 and len(g.Wires) == 1:
            return g
    except Exception:
        pass
    return None


def loop_face(loop):
    if loop.get("segs"):
        try:
            f = _fixed(Part.Face(_wire_segs(loop["segs"])))
            if f is not None:
                return f
        except Exception:
            pass
    f = Part.Face(_wire_pts(loop["pts"]))
    return _fixed(f) or f


def prism(loop, z0, z1):
    f = loop_face(loop)
    f.translate(V(0, 0, z0))
    return f.extrude(V(0, 0, z1 - z0))


def cyl(x, y, d, z0, z1):
    return Part.makeCylinder(d / 2, z1 - z0, V(x, y, z0))


def _bool_part(ops):
    """Varianta de rezerva: prisme + operatii booleene."""
    add, cut = [], []
    for o in ops:
        if o["op"] == "add":
            add.append(prism(o["loop"], *o["z"]))
        elif o["op"] == "cut":
            cut.append(prism(o["loop"], *o["z"]))
        elif o["op"] == "cyl":
            (cut if o["cut"] else add).append(cyl(o["x"], o["y"], o["d"], *o["z"]))
        elif o["op"] == "cone":
            z0, z1 = o["z"]
            add.append(Part.makeCone(o["d0"] / 2, o["d1"] / 2, z1 - z0, V(o["x"], o["y"], z0)))
    sh = add[0]
    if len(add) > 1:
        sh = sh.fuse(add[1:]).removeSplitter()
    if cut:
        try:
            r = sh.cut(cut)
            if r.isNull() or not r.Solids:
                raise ValueError
            sh = r
        except Exception:
            for c in cut:
                try:
                    sh = sh.cut(c)
                except Exception:
                    pass
    return sh


class _Hole:
    def __init__(self, o):
        self.z0, self.z1 = o["z"]
        if o["op"] == "cyl":
            self.circ = (round(o["x"], 4), round(o["y"], 4), o["d"])
            self.face = None
            r = o["d"] / 2
            self.bb = (o["x"] - r, o["y"] - r, o["x"] + r, o["y"] + r)
        else:
            self.circ = None
            self.face = loop_face(o["loop"])
            b = self.face.BoundBox
            self.bb = (b.XMin, b.YMin, b.XMax, b.YMax)

    def face2d(self):
        if self.face is None:
            x, y, d = self.circ
            self.face = Part.Face(Part.Wire(Part.Circle(V(x, y, 0), V(0, 0, 1), d / 2).toShape()))
        return self.face

    def wire(self):
        if self.circ:
            x, y, d = self.circ
            return Part.Wire(Part.Circle(V(x, y, 0), V(0, 0, 1), d / 2).toShape())
        return self.face.OuterWire


def _overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _clash(hs):
    """Doua gauri din aceeasi felie se suprapun cu adevarat? (intai gabaritele, apoi intersectia 2D)."""
    for i in range(len(hs)):
        for k in range(i + 1, len(hs)):
            if _overlap(hs[i].bb, hs[k].bb):
                if hs[i].circ and hs[k].circ:
                    a, b = hs[i].circ, hs[k].circ
                    if math.hypot(a[0] - b[0], a[1] - b[1]) < (a[2] + b[2]) / 2 - 1e-6:
                        return True
                    continue
                try:
                    if hs[i].face2d().common(hs[k].face2d()).Area > 1e-6:
                        return True
                except Exception:
                    return True
    return False


def _sarea(w):
    p = w.discretize(Deflection=0.01)
    return sum(p[i].x * p[(i + 1) % len(p)].y - p[(i + 1) % len(p)].x * p[i].y for i in range(len(p))) / 2


def _holed_face(outer, hs):
    """Fata plana cu gauri, construita direct din fire orientate (exterior CCW, gauri CW): instantaneu, fata de
    secunde-minute cu FaceMaker la sute de deschideri. Verificata prin arie. -> Face sau None."""
    try:
        ow = outer.OuterWire.copy()
        if _sarea(ow) < 0:
            ow.reverse()
        ws = []
        for h in hs:
            w = h.wire().copy()
            if _sarea(w) > 0:
                w.reverse()
            ws.append(w)
        f = Part.Face(Part.Plane(), [ow] + ws)
        exp = outer.Area - sum((h.face.Area if h.face else math.pi * h.circ[2] ** 2 / 4) for h in hs)
        if abs(f.Area - exp) <= 1e-4 * outer.Area + 1e-3:
            return f
    except Exception:
        pass
    try:
        f = Part.Face([outer.OuterWire] + [h.wire() for h in hs], "Part::FaceMakerBullseye")
        exp = outer.Area - sum((h.face.Area if h.face else math.pi * h.circ[2] ** 2 / 4) for h in hs)
        if abs(f.Area - exp) <= 1e-4 * outer.Area + 1e-3:
            return f
    except Exception:
        pass
    return None


def _tool(h, za, zb):
    if h.circ:
        return cyl(h.circ[0], h.circ[1], h.circ[2], za, zb)
    g = h.face.copy()
    g.translate(V(0, 0, za))
    return g.extrude(V(0, 0, zb - za))


def build_part(ops):
    """Piesa: gaurile STRAPUNSE intra direct in fata extrudata (o singura extrudare, rapid si la sute de
    deschideri); gaurile pe o parte din grosime (lamaje, filete infundate, buzunare) se taie apoi boolean."""
    adds = [o for o in ops if o["op"] == "add"]
    other = [o for o in ops if o["op"] == "cone" or (o["op"] == "cyl" and not o["cut"])]
    holes = [_Hole(o) for o in ops if o["op"] == "cut" or (o["op"] == "cyl" and o["cut"])]
    if not adds:
        return _bool_part(ops)
    solids = []
    for a in adds:
        z0, z1 = a["z"]
        outer = loop_face(a["loop"])
        ob = outer.BoundBox
        obb = (ob.XMin, ob.YMin, ob.XMax, ob.YMax)
        mine = [h for h in holes if h.z1 > z0 + 1e-6 and h.z0 < z1 - 1e-6 and _overlap(h.bb, obb)]
        thr, par = [], []
        for h in mine:
            inside = (h.bb[0] > obb[0] + 1e-6 and h.bb[2] < obb[2] - 1e-6 and
                      h.bb[1] > obb[1] + 1e-6 and h.bb[3] < obb[3] - 1e-6)
            (thr if (inside and h.z0 <= z0 + 1e-6 and h.z1 >= z1 - 1e-6) else par).append(h)
        best, rest = {}, []                                   # cercuri concentrice strapunse: cel mai mare
        for h in thr:
            if h.circ:
                k = h.circ[:2]
                if k not in best or h.circ[2] > best[k].circ[2]:
                    best[k] = h
            else:
                rest.append(h)
        thr = rest + list(best.values())
        # suprapuneri reale intre gaurile strapunse -> cele implicate se taie boolean
        bad = set()
        for i in range(len(thr)):
            for k in range(i + 1, len(thr)):
                if _overlap(thr[i].bb, thr[k].bb) and _clash([thr[i], thr[k]]):
                    bad |= {i, k}
        par += [thr[i] for i in sorted(bad)]
        thr = [h for i, h in enumerate(thr) if i not in bad]
        f = _holed_face(outer, thr)
        if f is None:
            f, par = outer.copy(), par + thr
        f.translate(V(0, 0, z0))
        sh = f.extrude(V(0, 0, z1 - z0))
        if par:
            tools = [_tool(h, max(h.z0, z0 - E), min(h.z1, z1 + E)) if not (h.z0 <= z0 + 1e-6 and h.z1 >= z1 - 1e-6)
                     else _tool(h, z0 - E, z1 + E) for h in par]
            try:
                r = sh.cut(tools)
                if r.isNull() or not r.Solids:
                    raise ValueError
                sh = r
            except Exception:
                for t_ in tools:
                    try:
                        sh = sh.cut(t_)
                    except Exception:
                        pass
        solids.append(sh)
    for o in other:
        if o["op"] == "cone":
            za, zb = o["z"]
            solids.append(Part.makeCone(o["d0"] / 2, o["d1"] / 2, zb - za, V(o["x"], o["y"], za)))
        else:
            solids.append(cyl(o["x"], o["y"], o["d"], *o["z"]))
    if len(solids) == 1:
        return solids[0]
    bbs = [q.BoundBox for q in solids]
    touch = any(bbs[i].intersect(bbs[k]) for i in range(len(bbs)) for k in range(i + 1, len(bbs)))
    if not touch:
        return Part.makeCompound(solids)
    try:
        return solids[0].fuse(solids[1:]).removeSplitter()
    except Exception:
        return Part.makeCompound(solids)


SOCKET = {3: 2.5, 4: 3, 5: 4, 6: 5, 8: 6, 10: 8, 12: 10, 16: 14}
HEAD = {4: 7.0, 5: 8.5, 6: 10.0, 8: 13.0, 10: 16.0, 12: 18.0, 16: 24.0}
_spring_cache = {}


def hex_prism(x, y, s, z0, z1):
    r = s / math.sqrt(3)
    P = [V(x + r * math.cos(math.radians(60 * i)), y + r * math.sin(math.radians(60 * i)), z0) for i in range(6)]
    return Part.Face(Part.makePolygon(P + [P[0]])).extrude(V(0, 0, z1 - z0))


def screw_shape(h):
    Mm, L, zh, x, y = h["M"], h["L"], h["zh"], h["x"], h["y"]
    dk = HEAD.get(Mm, 1.6 * Mm)
    if h["up"]:
        head = cyl(x, y, dk, zh, zh + Mm).cut(hex_prism(x, y, SOCKET.get(Mm, 0.8 * Mm), zh + 0.4 * Mm, zh + Mm + E))
        shank = cyl(x, y, Mm, zh - L, zh)
    else:
        head = cyl(x, y, dk, zh - Mm, zh).cut(hex_prism(x, y, SOCKET.get(Mm, 0.8 * Mm), zh - Mm - E, zh - 0.4 * Mm))
        shank = cyl(x, y, Mm, zh, zh + L)
    return head.fuse(shank)


def spring_shape(d, L):
    key = (round(d, 2), round(L, 2))
    if key not in _spring_cache:
        w = max(0.5, 0.16 * d)
        R = (d - w) / 2
        pitch = max(1.7 * w, 0.32 * d)
        try:
            hx = Part.makeHelix(pitch, max(L - w, pitch), R)
            hx.translate(V(0, 0, w / 2))
            e0 = hx.Edges[0]
            t = e0.tangentAt(e0.FirstParameter)
            c = Part.Wire(Part.Circle(e0.valueAt(e0.FirstParameter), t, w / 2).toShape())
            sh = Part.Wire(hx.Edges).makePipeShell([c], True, True)
            if not sh.isValid():
                raise ValueError
        except Exception:
            sh = cyl(0, 0, d, 0, L).cut(cyl(0, 0, d - 2 * w, -E, L + E))
        _spring_cache[key] = sh
    s = _spring_cache[key].copy()
    return s


def hw_shape(h):
    t, x, y = h["t"], h["x"], h["y"]
    if t == "screw":
        return screw_shape(h)
    if t == "dowel":
        return cyl(x, y, h["d"], h["z0"], h["z0"] + h["L"])
    if t == "spring":
        s = spring_shape(h["d"], h["z1"] - h["z0"])
        s.translate(V(x, y, h["z0"]))
        return s
    if t == "shoulder":
        Mm, zh = h["M"], h["zh"]
        head = cyl(x, y, HEAD.get(Mm, 1.6 * Mm), zh - Mm, zh).cut(
            hex_prism(x, y, SOCKET.get(Mm, 0.8 * Mm), zh - Mm - E, zh - 0.4 * Mm))
        return head.fuse([cyl(x, y, Mm + 2, zh, h["z1"]), cyl(x, y, Mm, h["z1"], h["z1"] + 1.5 * Mm)])
    if t == "rod":
        return cyl(x, y, h["d"], h["z0"], h["z1"])
    if t == "ejpin":
        return cyl(x, y, h["d"], h["z0"], h["z1"] - 3).fuse(cyl(x, y, h["d"] + 2, h["z1"] - 3, h["z1"]))
    if t == "column":
        return cyl(x, y, h["d"], h["z0"], h["z1"])
    if t == "bush":
        body = cyl(x, y, h["D"], h["z0"], h["z1"]).fuse(cyl(x, y, h["D"] + 8, h["z1"] - 6, h["z1"]))
        return body.cut(cyl(x, y, h["d"], h["z0"] - E, h["z1"] + E))
    return None


HW_COL = {"screw": (0.23, 0.25, 0.27), "shoulder": (0.23, 0.25, 0.27), "dowel": (0.78, 0.80, 0.82),
          "spring": (0.75, 0.22, 0.17), "rod": (0.63, 0.66, 0.69), "ejpin": (0.91, 0.83, 0.42),
          "column": (0.87, 0.90, 0.93), "bush": (0.79, 0.64, 0.15)}
HW_NAME = {"screw": "Surub", "shoulder": "Surub_cu_umar", "dowel": "Stift", "spring": "Arc", "rod": "Tija_aruncare",
           "ejpin": "Aruncator_cu_arc", "column": "Coloana", "bush": "Bucsa"}


# ============================================================ desen (TechDraw)
import TechDraw  # noqa: E402

FONT = "osifont"
SCALES = [10, 5, 2, 1, 0.5, 0.2, 0.1, 0.05, 0.02]
FMT = {"A3": (420.0, 297.0), "A4": (297.0, 210.0)}
TB_W, TB_H = 195.0, 60.0          # zona cartusului (dreapta jos), cu marginea
SLAB = 2.0                        # grosimea feliei din sectiunea de ansamblu [mm]
AUX = None


def scale_txt(sc):
    return f"{fnum(sc)} : 1" if sc >= 1 else f"1 : {fnum(1 / sc)}"


def pick_scale(*fits):
    """fits = [(dimensiune model, spatiu pe hartie)] -> cea mai mare scara standard care incape."""
    for sc in SCALES:
        if all(m * sc <= a for m, a in fits if m > 1e-9):
            return sc
    return SCALES[-1]


_tpl_cache = {}


def template(fmt):
    """Sablonul ISO 5457 al FreeCAD-ului, cu etichetele cartusului in romana."""
    if fmt in _tpl_cache:
        return _tpl_cache[fmt]
    import glob
    src = glob.glob(os.path.join(App.getResourceDir(), "Mod", "TechDraw", "Templates", "**",
                                 f"{fmt}_Landscape_ISO5457_minimal.svg"), recursive=True)[0]
    txt = open(src, encoding="utf-8").read()
    for a, b in (("Part Material:", "Material:"), ("Title:", "Denumire:"), ("Created by:", "Proiectat:"),
                 ("Approved by:", "Verificat:"), ("Document type:", "Tip document:"),
                 ("Drawing number:", "Nr. desen:"), ("General tolerances:", "Tolerante generale:"),
                 ("Issue date:", "Data:"), ("Language:", "Limba:"), ("Owner:", "Proiect:"),
                 ("Revision:", "Rev.:"), ("Scale:", "Scara:"), ("Sheet:", "Plansa:")):
        txt = txt.replace(">" + a + "<", ">" + b + "<")
    dst = os.path.join(PDIR, f"_sablon_{fmt}.svg")
    with open(dst, "w", encoding="utf-8") as fh:
        fh.write(txt)
    _tpl_cache[fmt] = dst
    return dst


def short_title(t, n=26):
    """Denumirea in cartus (campul are ~30 caractere la marimea sablonului)."""
    for a, b in (("PLACA TAIETOARE - SEGMENT ", "PL. TAIETOARE S"), ("PLACA DE BAZA ", "BAZA "),
                 ("PLACA DE ", "PL. "), ("PLACA ", "PL. "), (" (fixa)", ""), (" - CONTUR", " CONTUR"),
                 ("RIGLE DE GHIDARE A BENZII", "RIGLE DE GHIDARE"), (" (elastic, jos)", " ELASTIC")):
        if len(t) > n:
            t = t.replace(a, b)
    return t[:n]


class Sheet:
    """O plansa TechDraw + un strat SVG (texte, tabele, litere) pe toata pagina."""

    def __init__(self, doc, nr, fmt, title, mat, doctype, scale=None):
        self.doc, self.fmt = doc, fmt
        self.W, self.H = FMT[fmt]
        self.nr = nr
        self.page = doc.addObject("TechDraw::DrawPage", f"Plansa{nr:02d}")
        self.page.Label = f"{nr:02d} {title}"
        tp = doc.addObject("TechDraw::DrawSVGTemplate", f"Sablon{nr:02d}")
        tp.Template = template(fmt)
        self.page.Template = tp
        self.tpl = tp
        self.fields = dict(title=short_title(title), part_material=mat[:40], document_type=doctype,
                           drawing_number=f"{META['safe'][:14].upper()}-{nr:02d}", creator="Stanta Studio",
                           approval_person="", date_of_issue=META["date"], general_tolerances="ISO 2768-m",
                           language_code="RO", revision_index="A", scale=scale_txt(scale) if scale else "-",
                           legal_owner_1=META["name"][:28], legal_owner_2="", legal_owner_3="", legal_owner_4="")
        self.svg = []
        self.views = []

    def set_scale(self, sc):
        self.fields["scale"] = scale_txt(sc)

    # ---- straturile SVG (coordonate de pagina: x spre dreapta, y in sus, mm)
    def text(self, x, y, s, size=2.5, bold=False, anchor="start", color="#000"):
        s = (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
        fw = ' font-weight="bold"' if bold else ""
        self.svg.append(f'<text x="{x:.2f}" y="{self.H - y:.2f}" font-family="{FONT}" font-size="{size:.2f}" '
                        f'fill="{color}" text-anchor="{anchor}"{fw}>{s}</text>')

    def line(self, x0, y0, x1, y1, w=0.25, color="#000", dash=None):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.svg.append(f'<line x1="{x0:.2f}" y1="{self.H - y0:.2f}" x2="{x1:.2f}" y2="{self.H - y1:.2f}" '
                        f'stroke="{color}" stroke-width="{w}"{da}/>')

    def rect(self, x0, y0, x1, y1, w=0.25, fill="none"):
        self.svg.append(f'<rect x="{x0:.2f}" y="{self.H - y1:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" '
                        f'fill="{fill}" stroke="#000" stroke-width="{w}"/>')

    def paragraph(self, x, y, width, lines, size=2.5, lh=None, ymin=None):
        """Linii de text cu rupere la latimea data (de sus in jos de la y). -> y-ul de sub ultimul rand."""
        lh = lh or size * 1.55
        cw = size * 0.52
        for item in lines:
            bold = False
            if isinstance(item, tuple):
                item, bold = item
            words, cur = item.split(" "), ""
            out = []
            for w_ in words:
                if cur and len(cur) + 1 + len(w_) > width / cw:
                    out.append(cur)
                    cur = "   " + w_
                else:
                    cur = (cur + " " + w_) if cur else w_
            out.append(cur)
            for o in out:
                if ymin is not None and y < ymin:
                    return y
                self.text(x, y, o, size, bold)
                y -= lh
        return y

    @staticmethod
    def measure(width, lines, size=2.5, lh=None):
        lh = lh or size * 1.55
        cw = size * 0.52
        n = 0
        for item in lines:
            if isinstance(item, tuple):
                item = item[0]
            n += max(1, math.ceil(len(item) * cw / width))
        return n * lh

    def view(self, objs, direction, sc, x, y, xdir=None, hidden=False, name="Vedere", coarse=False):
        v = self.doc.addObject("TechDraw::DrawViewPart", f"{name}{self.nr:02d}_{len(self.views)}")
        self.page.addView(v)
        v.Source = objs
        v.Direction = V(*direction)
        if xdir:
            v.XDirection = V(*xdir)
        v.ScaleType = "Custom"
        v.Scale = sc
        v.X, v.Y = x, y
        v.HardHidden = hidden
        v.SmoothVisible = True
        if coarse:
            v.CoarseView = True                 # proiectie poligonala: mult mai rapida la ansambluri mari
        self.views.append(v)
        return v

    def section(self, base, objs, sc, x, y, origin, sym="A", coarse=False):
        s = self.doc.addObject("TechDraw::DrawViewSection", f"Sectiune{self.nr:02d}_{len(self.views)}")
        self.page.addView(s)
        s.BaseView = base
        s.Source = objs
        s.ScaleType = "Custom"
        s.Scale = sc
        s.SectionNormal = V(0, -1, 0)
        s.Direction = V(0, -1, 0)
        s.SectionOrigin = V(*origin)
        s.SectionSymbol = sym
        if coarse:
            s.CoarseView = True
        s.X, s.Y = x, y
        self.views.append(s)
        return s

    def dim(self, view, kind, a, b, dx=0.0, dy=0.0):
        d = self.doc.addObject("TechDraw::DrawViewDimension", f"Cota{self.nr:02d}_{len(self.views)}")
        d.Type = kind
        d.References2D = [(view, f"Vertex{a}"), (view, f"Vertex{b}")]
        d.FormatSpec = "%.2w"
        self.page.addView(d)
        d.X, d.Y = dx, dy
        self.views.append(d)
        return d

    def finish(self):
        if self.svg:
            body = "".join(self.svg)
            sym = self.doc.addObject("TechDraw::DrawViewSymbol", f"Texte{self.nr:02d}")
            self.page.addView(sym)
            sym.Symbol = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.W}mm" height="{self.H}mm" '
                          f'viewBox="0 0 {self.W} {self.H}">{body}</svg>')
            sym.X, sym.Y = self.W / 2, self.H / 2
        self.tpl.EditableTexts = self.fields


def rc(doc, tag):
    """Recalculare cu timp (pe consola vederile se calculeaza aici, sincron)."""
    t = time.time()
    doc.recompute()
    dt = time.time() - t
    if dt > 3:
        status(f"    {tag}: {dt:.0f} s")


def wait_views(views, tmax=900, say=False):
    """In GUI, vederile se calculeaza in fire separate: asteapta sa aiba muchii."""
    t0 = time.time()
    parts = [v for v in views if v.TypeId in ("TechDraw::DrawViewPart", "TechDraw::DrawViewSection")]
    last = 0
    while True:
        pump(0.05)
        try:
            pend = [v for v in parts if not len(v.getVisibleEdges())]
        except Exception:
            pend = parts
        if not pend:
            pump(0.1)
            return True
        if say and time.time() - last > 20:
            last = time.time()
            status(f"  proiectii: {len(parts) - len(pend)} / {len(parts)} gata ({time.time() - t0:.0f} s) - "
                   + ", ".join(v.Name for v in pend[:4]))
        if time.time() - t0 > tmax:
            status("  ATENTIE: vederi necalculate dupa " + str(tmax) + " s: " + ", ".join(v.Name for v in pend[:6]))
            return False


def vertices(v):
    out, i = [], 0
    while True:
        try:
            p = v.getVertexByIndex(i).Point
        except Exception:
            break
        out.append((p.x, p.y, i))
        i += 1
        if i > 20000:
            break
    return out


def outer_dims(sh, view, bb, mode, kx=True, ky=True, off=8.0):
    """Cote de gabarit: varfuri cosmetice in extremele gabaritului (si la arce, unde nu exista varf real).
    mode 'top' = vedere de sus (x, y), 'front' = vedere din fata / sectiune (x, z)."""
    n = len(vertices(view))
    w = bb.XLength / 2
    h = (bb.YLength if mode == "top" else bb.ZLength) / 2
    pts = []
    if kx:
        pts += [(-w, -h), (w, -h)]
    if ky:
        pts += [(w, -h), (w, h)]
    for x, y in pts:
        view.makeCosmeticVertex(V(x, y, 0))
    sh.doc.recompute()
    sc = view.Scale
    k = n
    if kx:
        sh.dim(view, "DistanceX", k, k + 1, 0.0, -h * sc - off)
        k += 2
    if ky:
        sh.dim(view, "DistanceY", k, k + 1, w * sc + off, 0.0)


# ============================================================ plansa ca SVG (pentru PDF)
# FreeCAD in GUI calculeaza vederile TechDraw de 7-30 de ori mai incet decat pe consola, iar exportul PDF exista
# numai in GUI: rulam pe consola si compunem noi pagina din geometria calculata de TechDraw (muchii vizibile /
# ascunse, sectiuni hasurate, cote, sablonul cu cartusul completat, stratul de texte). Aplicatia o face PDF.
def _xesc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fill_template(path, fields):
    import re
    txt = open(path, encoding="utf-8").read()
    for k, v in fields.items():
        val = _xesc(v)
        pat = r'(<text[^>]*freecad:editable="' + re.escape(k) + r'"[^>]*>)\s*(<tspan[^>]*/>|<tspan[^>]*>.*?</tspan>)'

        def sub(m, val=val):
            ts = m.group(2)
            if ts.endswith("/>"):
                return m.group(1) + "<tspan>" + val + "</tspan>"
            i = ts.index(">")
            return m.group(1) + ts[:i + 1] + val + "</tspan>"
        txt = re.sub(pat, sub, txt, count=1, flags=re.S)
    return txt


class _Pg:
    """Transformarea coordonatelor unei vederi (mm model, centrate, Y in sus) -> mm pe hartie (SVG, Y in jos)."""

    def __init__(self, H, X, Y, sc, cx=0.0, cy=0.0, ydown=False):
        self.H, self.X, self.Y, self.sc, self.cx, self.cy = H, X, Y, sc, cx, cy
        self.k = -1.0 if ydown else 1.0

    def __call__(self, x, y):
        return self.X + (x - self.cx) * self.sc, self.H - (self.Y + self.k * (y - self.cy) * self.sc)


def _edge_path(e, T, defl):
    c = e.Curve
    tn = type(c).__name__
    if tn == "Circle" and e.isClosed():
        p = c.Center
        x, y = T(p.x, p.y)
        return "C", (x, y, c.Radius * T.sc)
    if tn in ("Line", "LineSegment"):
        pts = [e.Vertexes[0].Point, e.Vertexes[-1].Point]
    else:
        try:
            pts = e.discretize(Deflection=defl)
        except Exception:
            pts = [v.Point for v in e.Vertexes]
    q = [T(p.x, p.y) for p in pts]
    return "P", "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in q)


def _edges_svg(edges, T, width, dash=None, color="#000"):
    defl = 0.03
    paths, circ = [], []
    for e in edges:
        try:
            k, d = _edge_path(e, T, defl)
        except Exception:
            continue
        if k == "C":
            circ.append(f'<circle cx="{d[0]:.3f}" cy="{d[1]:.3f}" r="{d[2]:.3f}"/>')
        else:
            paths.append(d)
    if not paths and not circ:
        return ""
    da = f' stroke-dasharray="{dash}"' if dash else ""
    g = f'<g fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"{da}>'
    if paths:
        g += '<path d="' + " ".join(paths) + '"/>'
    return g + "".join(circ) + "</g>"


def _view_center(v):
    """Centrul geometriei vederii in coordonatele modelului (TechDraw centreaza pe gabaritul sursei;
    la sectiune pe partea pastrata, care la noi are aceeasi intindere in x si z)."""
    shapes = [o.Shape for o in v.Source]
    bb = exact_bb(Part.makeCompound(shapes))
    d = v.Direction
    if abs(d.z) > 0.99:
        return bb.Center.x, bb.Center.y
    return bb.Center.x, bb.Center.z


def _plane_faces(shape, y, tol=0.01):
    """Fetele plane ale corpului aflate in planul y (fata taiata a unei felii de sectiune)."""
    out = []
    for f in shape.Faces:
        b = f.BoundBox
        if b.YLength < 1e-6 and abs(b.YMin - y) < tol:
            out.append(f)
    return out


def _section_faces(v):
    ys = v.SectionOrigin.y
    out = []
    for o in v.Source:
        if o.Name.startswith("Felie"):            # felia incepe chiar in planul sectiunii
            out.extend(_plane_faces(o.Shape, o.Shape.BoundBox.YMin))
            continue
        try:
            ws = o.Shape.slice(V(0, 1, 0), ys)
        except Exception:
            ws = []
        if not ws:
            out.extend(_plane_faces(o.Shape, ys))
            continue
        try:
            f = Part.makeFace(ws, "Part::FaceMakerBullseye")
            out.extend(f.Faces)
        except Exception:
            for w in ws:
                try:
                    out.append(Part.Face(w))
                except Exception:
                    pass
    return out


def _hatch_svg(faces, T, step=2.5):
    """Hasura la 45 de grade a fetelor taiate (sectiune), in coordonatele (x, z) ale modelului."""
    if not faces:
        return ""
    st = step / T.sc
    segs = []
    for f in faces:
        b = f.BoundBox
        lines = []
        k0 = math.floor((b.XMin - b.ZMax) / st)
        k1 = math.ceil((b.XMax - b.ZMin) / st)
        for k in range(k0, k1 + 1):
            c = k * st                     # x - z = c
            p0 = V(b.ZMin + c - 1, b.YMin, b.ZMin - 1)
            p1 = V(b.ZMax + c + 1, b.YMin, b.ZMax + 1)
            if p0.x > b.XMax + 2 or p1.x < b.XMin - 2:
                continue
            lines.append(Part.makeLine(p0, p1))
        if not lines:
            continue
        try:
            fl = V(0, f.BoundBox.Center.y - b.YMin, 0)
            cm = Part.makeCompound(lines)
            cm.translate(fl)
            for e in f.common(cm).Edges:
                a, z = e.Vertexes[0].Point, e.Vertexes[-1].Point
                x0, y0 = T(a.x, a.z)
                x1, y1 = T(z.x, z.z)
                segs.append(f"M{x0:.3f},{y0:.3f} L{x1:.3f},{y1:.3f}")
        except Exception:
            continue
    if not segs:
        return ""
    return '<path fill="none" stroke="#000" stroke-width="0.18" d="' + " ".join(segs) + '"/>'


def cut_line_svg(sh, xa, xb, yl, letter="A"):
    """Linia de sectiune (linie-punct, capete groase, sageti in sensul privirii, literele)."""
    sh.line(xa, yl, xb, yl, 0.25, "#000", "6,1.5,1,1.5")
    for xe, sg in ((xa, 1), (xb, -1)):
        sh.line(xe - 1.5 * sg, yl, xe + 2.5 * sg, yl, 0.7)
        sh.line(xe, yl, xe, yl + 6, 0.35)
        sh.line(xe - 1.2, yl + 3.6, xe, yl + 6, 0.35)
        sh.line(xe + 1.2, yl + 3.6, xe, yl + 6, 0.35)
        sh.text(xe, yl + 7.5, letter, 3.5, True, "middle")


def _arrow(x, y, ang):
    a1, a2 = ang + 2.9, ang - 2.9
    L = 2.8
    return (f'<path d="M{x:.3f},{y:.3f} L{x + L * math.cos(a1):.3f},{y + L * math.sin(a1):.3f} '
            f'L{x + L * math.cos(a2):.3f},{y + L * math.sin(a2):.3f} Z" fill="#000" stroke="none"/>')


def dims_svg(sh, v, bb, mode, kx, ky, off=8.0):
    """Cotele de gabarit desenate direct (aceleasi valori ca in cotele TechDraw din FCStd)."""
    H = sh.H
    sc = v.Scale
    X, Y = v.X.Value if hasattr(v.X, "Value") else v.X, v.Y.Value if hasattr(v.Y, "Value") else v.Y
    w = bb.XLength * sc / 2
    hl = (bb.YLength if mode == "top" else bb.ZLength)
    h = hl * sc / 2
    out = []
    ln = lambda x0, y0, x1, y1, wd=0.18: out.append(  # noqa: E731
        f'<line x1="{x0:.3f}" y1="{H - y0:.3f}" x2="{x1:.3f}" y2="{H - y1:.3f}" stroke="#000" stroke-width="{wd}"/>')
    if kx:
        yd = Y - h - off
        ln(X - w, Y - h - 1, X - w, yd - 1.5)
        ln(X + w, Y - h - 1, X + w, yd - 1.5)
        ln(X - w, yd, X + w, yd)
        out.append(_arrow(X - w, H - yd, 0.0))
        out.append(_arrow(X + w, H - yd, math.pi))
        tx, anc = (X, "middle") if w * 2 >= 12 else (X + w + 3.5, "start")
        out.append(f'<text x="{tx:.3f}" y="{H - yd - 1:.3f}" font-family="{FONT}" font-size="3.5" '
                   f'text-anchor="{anc}">{fnum(bb.XLength)}</text>')
    if ky:
        xd = X + w + off
        ln(X + w + 1, Y - h, xd + 1.5, Y - h)
        ln(X + w + 1, Y + h, xd + 1.5, Y + h)
        ln(xd, Y - h, xd, Y + h)
        out.append(_arrow(xd, H - (Y - h), -math.pi / 2))
        out.append(_arrow(xd, H - (Y + h), math.pi / 2))
        ty, anc = (Y, "middle") if h * 2 >= 12 else (Y + h + 3.5, "start")
        out.append(f'<text x="{xd - 1:.3f}" y="{H - ty:.3f}" font-family="{FONT}" font-size="3.5" '
                   f'text-anchor="{anc}" transform="rotate(-90 {xd - 1:.3f} {H - ty:.3f})">{fnum(hl)}</text>')
    return "".join(out)


def page_svg(sh, path):
    """Plansa completa ca SVG: sablonul completat + vederile + sectiunile + cotele + stratul de texte."""
    tpl = fill_template(sh.tpl.Template, sh.fields)
    body = []
    on_page = {v.Name for v in sh.views}
    for v in sh.views:
        tid = v.TypeId
        if tid not in ("TechDraw::DrawViewPart", "TechDraw::DrawViewSection"):
            continue
        X = v.X.Value if hasattr(v.X, "Value") else v.X
        Y = v.Y.Value if hasattr(v.Y, "Value") else v.Y
        T = _Pg(sh.H, X, Y, 1.0, ydown=True)   # muchiile TechDraw: la scara hartiei, cu Y in jos
        try:
            body.append(_edges_svg(v.getHiddenEdges(), T, 0.25, "2,1") if v.HardHidden else "")
        except Exception:
            pass
        if tid == "TechDraw::DrawViewSection":
            try:
                cx, cz = _view_center(v)
                body.append(_hatch_svg(_section_faces(v), _Pg(sh.H, X, Y, v.Scale, cx, cz)))
            except Exception as ex:
                status(f"  hasura {sh.nr}: {ex}")
            b = v.BaseView
            if b is not None and b.Name in on_page:
                try:
                    cxb, cyb = _view_center(b)
                    bb = Part.makeCompound(b.getVisibleEdges()).BoundBox
                    bx = b.X.Value if hasattr(b.X, "Value") else b.X
                    by = b.Y.Value if hasattr(b.Y, "Value") else b.Y
                    yl = by + (v.SectionOrigin.y - cyb) * b.Scale
                    hw = bb.XLength / 2 + 3.5
                    cut_line_svg(sh, bx - hw, bx + hw, yl, v.SectionSymbol or "A")
                except Exception as ex:
                    status(f"  linia de sectiune {sh.nr}: {ex}")
        try:
            body.append(_edges_svg(v.getVisibleEdges(), T, 0.5))
        except Exception as ex:
            status(f"  vederea {v.Name}: {ex}")
    for v, bb, mode, kx, ky in getattr(sh, "_dims", []):
        try:
            body.append(dims_svg(sh, v, bb, mode, kx, ky))
        except Exception as ex:
            status(f"  cote {sh.nr}: {ex}")
    body.append("".join(sh.svg))
    i = tpl.rindex("</svg>")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(tpl[:i] + '<g id="stanta">' + "".join(body) + "</g>\n" + tpl[i:])


# ============================================================ constructia documentului
def main():
    t_start = time.time()
    if GUI:
        try:
            Gui.getMainWindow().showMinimized()
        except Exception:
            pass
        try:   # hartie alba la export (numai pentru aceasta sesiune: FreeCAD se inchide fara sa salveze setarile)
            pc = App.ParamGet("User parameter:BaseApp/Preferences/Mod/TechDraw/Colors")
            pc.SetUnsigned("Background", 0xFFFFFF00)
            pc.SetUnsigned("PageColor", 0xFFFFFF00)
        except Exception:
            pass
    safe = META["safe"]
    doc = App.newDocument(safe)
    objs, hw_objs, groups = build_3d(doc)
    all_objs = list(objs.values()) + hw_objs
    status("Model 3D gata; plansele TechDraw ...")
    fc_path = os.path.join(OUT, safe + ".FCStd")
    make_sheets(doc, objs, all_objs)
    status("Salvez FCStd + STEP ...")
    doc.saveAs(fc_path)
    export_step(all_objs, os.path.join(OUT, safe + ".step"))
    export_pages(doc)
    doc.save()
    status(f"GATA {len(SHEETS)} planse in {time.time() - t_start:.0f} s")


SHEETS = []


def build_3d(doc, parent=None):
    """Piesele + elementele de asamblare in documentul dat. -> (obiectele pieselor dupa id, elementele, grupurile)."""
    status(f"Model 3D: {len(M['parts'])} piese, {len(M['hw'])} elemente de asamblare")
    g_ans = doc.addObject("App::DocumentObjectGroup", "Ansamblu")
    if parent is not None:
        parent.addObject(g_ans)
    groups = {}
    for gk, gl in (("sus", "Partea_superioara"), ("jos", "Partea_inferioara"), ("banda", "Banda"),
                   ("std_sus", "Elemente_standard_sus"), ("std_jos", "Elemente_standard_jos")):
        g = doc.addObject("App::DocumentObjectGroup", gl)
        g_ans.addObject(g)
        groups[gk] = g
    groups["aux"] = doc.addObject("App::DocumentObjectGroup", "Ajutatoare_sectiune")
    if parent is not None:
        parent.addObject(groups["aux"])
    global AUX
    AUX = groups["aux"]
    objs = {}
    for i, pt in enumerate(M["parts"]):
        try:
            sh = build_part(pt["ops"])
        except Exception as ex:
            status(f"  ATENTIE: piesa {pt['name']} nu s-a putut construi ({ex})")
            continue
        o = doc.addObject("Part::Feature", "".join(c if c.isalnum() else "_" for c in pt["name"])[:30] or "Piesa")
        o.Label = pt["name"]
        o.Shape = sh
        for k, v in (("Material", pt.get("mat", "")), ("Dimensiuni", pt.get("dims", "")),
                     ("Fisier_DXF", pt.get("dxf", ""))):
            o.addProperty("App::PropertyString", k, "Stanta")
            setattr(o, k, v or "")
        groups[pt["group"]].addObject(o)
        set_look(o, tuple(pt["color"]), 20 if pt["group"] == "banda" else 0)
        objs[pt["id"]] = o
        if i % 10 == 0:
            status(f"  piese: {i + 1} / {len(M['parts'])}")
            pump()
    hw_objs = []
    for i, h in enumerate(M["hw"]):
        try:
            sh = hw_shape(h)
        except Exception:
            sh = None
        if sh is None:
            continue
        o = doc.addObject("Part::Feature", HW_NAME.get(h["t"], "Element"))
        o.Shape = sh
        if h["t"] == "spring":                      # in sectiune: tub simplu (elicea e foarte lenta la taiere)
            w = max(0.5, 0.16 * h["d"])
            o.addProperty("App::PropertyLink", "Sectiune", "Stanta")
            px = doc.addObject("Part::Feature", "Arc_sectiune")
            px.Shape = cyl(h["x"], h["y"], h["d"], h["z0"], h["z1"]).cut(
                cyl(h["x"], h["y"], h["d"] - 2 * w, h["z0"] - E, h["z1"] + E))
            groups["aux"].addObject(px)
            o.Sectiune = px
            hide(px)
        groups["std_" + h["group"]].addObject(o)
        set_look(o, HW_COL.get(h["t"], (0.5, 0.5, 0.5)))
        hw_objs.append(o)
        if i % 20 == 0:
            pump()
    doc.recompute()
    return objs, hw_objs, groups


def make_sheets(doc, objs, all_objs):
    """Toate plansele TechDraw (ansamblu, lista, banda, placi, contururi, poansoane) + vederile calculate."""
    sheets = SHEETS
    del sheets[:]
    drawn = [pt for pt in M["parts"] if pt.get("draw") and pt["id"] in objs]
    pageno = {}
    n_bom = max(1, math.ceil(len(M["bom"]) / 34))
    nr = 1
    plan = [("ans", None), ] + [("bom", k) for k in range(n_bom)]
    if "banda" in objs:
        plan.append(("banda", None))
    pu_ct = [pt for pt in drawn if pt["draw"]["kind"] == "poanson" and pt["draw"].get("contours")]
    for pt in drawn:
        if pt["draw"]["kind"] != "banda":
            plan.append(("part", pt))
            if pu_ct and pt is pu_ct[-1]:           # toate poansoanele pe plansele comune de contur
                types = []
                for q in pu_ct:
                    for t in q["draw"]["contours"]:
                        types.append(dict(t, name=q["name"].replace(" (x", " (")))
                allp = {"name": "POANSOANE", "mat": pt["mat"],
                        "draw": {"contours": types, "ctitle": "conturile poansoanelor (sectiunea de lucru)",
                                 "cref": pt["draw"].get("cref")}}
                pgs = contour_pages(allp)
                for k_, pg_ in enumerate(pgs):
                    plan.append(("cont", (allp, pg_, k_, len(pgs))))
                continue
            if pt["draw"].get("contours") and pt["draw"]["kind"] != "poanson":
                pgs = contour_pages(pt)
                for k_, pg_ in enumerate(pgs):
                    plan.append(("cont", (pt, pg_, k_, len(pgs))))
    for kind, pt in plan:
        if kind == "part":
            pageno[pt["id"]] = nr
        nr += 1
    total = nr - 1
    nr = 1
    for kind, pt in plan:
        status(f"Plansa {nr} / {total}: " + ({"ans": "ansamblu", "bom": "lista de componenta", "banda": "banda"}
                                             .get(kind) or (pt[0]["name"] + " - contur" if kind == "cont"
                                                            else pt["name"])))
        try:
            if kind == "ans":
                sh = sheet_assembly(doc, nr, all_objs, objs)
            elif kind == "bom":
                sh = sheet_bom(doc, nr, pt, n_bom, pageno)
            elif kind == "banda":
                sh = sheet_strip(doc, nr, objs)
            elif kind == "cont":
                sh = sheet_contours(doc, nr, *pt)
            elif pt["draw"]["kind"] == "placa":
                sh = sheet_plate(doc, nr, pt, objs[pt["id"]])
            else:
                sh = sheet_punch(doc, nr, pt, objs[pt["id"]])
        except Exception:
            status("  EROARE la plansa: " + traceback.format_exc().splitlines()[-1])
            sh = None
        if sh is not None:
            sh.fields["sheet_number"] = f"{nr} / {total}"
            sh.finish()
            sheets.append(sh)
            t_r = time.time()
            doc.recompute()                       # sectiunile se taie aici; proiectiile pornesc in fundal
            dt = time.time() - t_r
            if dt > 3:
                status(f"  recompute plansa {nr}: {dt:.0f} s")
        nr += 1
    status("Calculez vederile (proiectii si sectiuni) ...")
    t_r = time.time()
    doc.recompute()
    status(f"  recompute {time.time() - t_r:.0f} s")
    wait_views([v for sh in sheets for v in sh.views], say=True)
    status("Cote ...")
    add_dims(sheets)
    doc.recompute()
    pump(0.2)


def export_step(all_objs, path):
    try:
        if GUI:
            import ImportGui
            ImportGui.export(all_objs, path)
        else:
            Part.export(all_objs, path)
    except Exception as ex:
        status(f"  STEP: {ex}")


def export_pages(doc, pdir=None):
    """Fiecare plansa -> DXF (TechDraw) + SVG (compus de noi, din care se face PDF-ul)."""
    pdir = pdir or PDIR
    os.makedirs(pdir, exist_ok=True)
    status("Export DXF / SVG ...")
    for sh in SHEETS:
        base = os.path.join(pdir, f"{sh.nr:02d}_" + "".join(c if c.isalnum() else "_" for c in sh.fields["title"]))
        try:
            TechDraw.writeDXFPage(sh.page, base + ".dxf")
        except Exception as ex:
            status(f"  DXF {sh.nr}: {ex}")
        try:
            page_svg(sh, base + ".svg")
        except Exception as ex:
            status(f"  SVG {sh.nr}: {ex}")


# ------------------------------------------------------------ plansele
def exact_bb(shape):
    """Gabaritul exact (BoundBox simplu foloseste triangularea din GUI: la cercuri iese putin mai mic)."""
    try:
        return shape.optimalBoundingBox(False, False)
    except Exception:
        return shape.BoundBox


def _bbox(objs):
    bb = None
    for o in objs:
        b = exact_bb(o.Shape)
        if bb is None:
            bb = App.BoundBox(b)
        else:
            bb.add(b)
    return bb


_HELPER = []


def set_look(o, color, transp=0):
    """Culoarea piesei: proprietati App (pastrate si de FreeCAD pe consola); fc_culori.py le aplica in GUI."""
    o.addProperty("App::PropertyColor", "Culoare", "Stanta")
    o.Culoare = tuple(color)
    o.addProperty("App::PropertyInteger", "Transparenta", "Stanta")
    o.Transparenta = int(transp)
    if GUI:
        try:
            o.ViewObject.ShapeColor = tuple(color)
            o.ViewObject.Transparency = int(transp)
        except Exception:
            pass


def hide(o):
    try:
        o.Visibility = False
    except Exception:
        pass
    if GUI:
        try:
            o.ViewObject.Visibility = False
        except Exception:
            pass


def helper_page(doc):
    """Plansa ajutatoare (nu se exporta): vederi de baza pentru sectiuni."""
    if not _HELPER:
        p = doc.addObject("TechDraw::DrawPage", "Ajutatoare_TechDraw")
        t = doc.addObject("TechDraw::DrawSVGTemplate", "Sablon_ajutator")
        t.Template = template("A3")
        p.Template = t
        _HELPER.append(p)
    return _HELPER[0]


def sheet_assembly(doc, nr, all_objs, objs):
    sh = Sheet(doc, nr, "A3", "Stanta - ansamblu", "-", "Desen de ansamblu")
    bb = _bbox(all_objs)
    # gabaritul vederii izometrice (directia 1, -1, 0.8): latime ~0,71 (X+Y), inaltime ~0,35 (X+Y) + 0,87 Z
    iso_w = 0.71 * (bb.XLength + bb.YLength)
    iso_h = 0.35 * (bb.XLength + bb.YLength) + 0.87 * bb.ZLength
    wide = bb.XLength > 3.0 * bb.ZLength and bb.XLength > 600
    if wide:
        # stanta lunga (tole): sectiunea pe toata latimea sus; dedesubt vederea de sus (stanga) si izometria
        sc = pick_scale((bb.XLength, 370), (bb.ZLength, 70))
        x_c = 25 + 190
        y_sec = 287 - 20 - bb.ZLength * sc / 2
        y_low = y_sec - bb.ZLength * sc / 2 - 14          # sus-ul zonei de jos
        cap_s = 287 - 13
        sct = pick_scale((bb.XLength, 190), (bb.YLength, y_low - 80))
        x_t, y_t = 25 + 98, (y_low + 72) / 2
        iso_sc = pick_scale((iso_w, 160), (iso_h, y_low - 84))
        x_i, y_i = 325, (y_low + 76) / 2
        cap_t = y_t + bb.YLength * sct / 2 + 6
        cap_i = y_i + iso_h * iso_sc / 2 + 6
        notes_xy = (28, 62)
    else:
        # stanga: sectiunea A-A mare; dreapta: izometria (sus) si vederea de sus (jos); notele sub sectiune
        sc = pick_scale((bb.XLength, 250), (bb.ZLength, 150))
        x_c = 25 + 128
        y_sec = 287 - 14 - bb.ZLength * sc / 2
        sct = pick_scale((bb.XLength, 120), (bb.YLength, 85))
        x_t, y_t = 345, 64 + 8 + 85 / 2 + 4
        iso_sc = pick_scale((iso_w, 125), (iso_h, 95))
        x_i, y_i = 345, 220
        cap_t = 64 + 8 + 85 + 10
        cap_i = 278
        cap_s = 287 - 6
        notes_xy = (28, min(y_sec - bb.ZLength * sc / 2 - 16, 120))
    top = sh.view(all_objs, (0, 0, 1), sct, x_t, y_t, name="Sus")
    rc(doc, "vederea de sus a ansamblului")
    ys = META["ysec"]
    # sectiunea ansamblului: felii subtiri (SLAB mm) din piesele atinse de plan (arcuri -> tuburi); proiectia
    # ansamblului intreg in spatele planului ar dura zeci de minute la stantele mari
    slab = Part.makeBox(bb.XLength + 40, SLAB, bb.ZLength + 40, V(bb.XMin - 20, ys - 0.001, bb.ZMin - 20))
    cut_src = []
    for o in all_objs:
        src_o = getattr(o, "Sectiune", None) or o
        b = src_o.Shape.BoundBox
        if not (b.YMin - 0.01 <= ys <= b.YMax + 0.01):
            continue
        try:
            sl = src_o.Shape.common(slab)
        except Exception:
            continue
        if sl.isNull() or not sl.Solids:
            continue
        px = doc.addObject("Part::Feature", "Felie_sectiune")
        px.Shape = sl
        AUX.addObject(px)
        hide(px)
        cut_src.append(px)
    status(f"    sectiunea: {len(cut_src)} felii")
    # baza sectiunii = vederea de sus a feliilor, pe o plansa ajutatoare (neexportata): cu vederea de sus a
    # ansamblului intreg ca baza, sectiunea nu se mai termina la stantele mari; linia A-A o desenam noi
    base = top
    if cut_src:
        hp = helper_page(doc)
        base = doc.addObject("TechDraw::DrawViewPart", "Baza_sectiune_ansamblu")
        hp.addView(base)
        base.Source = cut_src
        base.Direction = V(0, 0, 1)
        base.ScaleType = "Custom"
        base.Scale = sct
        yl = y_t + (ys - bb.Center.y) * sct
        xa, xb = x_t - bb.XLength * sct / 2 - 6, x_t + bb.XLength * sct / 2 + 6
        cut_line_svg(sh, xa, xb, yl, "A")
    sec = sh.section(base, cut_src or all_objs, sc, x_c, y_sec, (bb.Center.x, ys, bb.Center.z))
    rc(doc, "sectiunea ansamblului")
    sh.view(all_objs, (1, -1, 0.8), iso_sc, x_i, y_i, xdir=(1, 1, 0), name="Izometrie")
    rc(doc, "vederea izometrica")
    sh.set_scale(sc)
    sh.text(x_c, cap_s, f"SECTIUNEA A-A (stanta inchisa, {scale_txt(sc)})", 3.5, True, "middle")
    sh.text(x_t, cap_t, f"VEDERE DE SUS ({scale_txt(sct)})", 3.0, True, "middle")
    sh.text(x_i, cap_i, f"VEDERE IZOMETRICA ({scale_txt(iso_sc)})", 3.0, True, "middle")
    sh.paragraph(notes_xy[0], notes_xy[1], 190, [(META["notes"][0], True)] + META["notes"][1:] +
                 ["lista de componenta: plansa 2; fiecare piesa executata are plansa ei (Nr. desen in lista)"],
                 2.8, ymin=14)
    return sh


def sheet_bom(doc, nr, k, n_bom, pageno):
    rows = M["bom"][k * 34:(k + 1) * 34]
    sh = Sheet(doc, nr, "A3", "Lista de componenta" + (f" ({k + 1}/{n_bom})" if n_bom > 1 else ""), "-",
               "Lista de componenta")
    cols = [("Poz.", 12), ("Denumire", 112), ("Buc.", 13), ("Material / standard", 82), ("Dimensiuni", 62),
            ("Desen", 34)]
    x0, ytop, rh = 25.0, 284.0, 6.0
    xs = [x0]
    for _n, w in cols:
        xs.append(xs[-1] + w)
    sh.rect(x0, ytop - rh, xs[-1], ytop, 0.5, "#e8ecf0")
    for (n_, _w), xa in zip(cols, xs):
        sh.text(xa + 1.5, ytop - rh + 1.8, n_, 3.0, True)
    y = ytop - rh
    for r in rows:
        poz, name, qty, mat, dims, ref = r
        if ref in pageno:
            ref = f"{META['safe'][:14].upper()}-{pageno[ref]:02d}"
        elif ref not in ("standard",):
            ref = "-"
        vals = [str(poz), name, str(qty) if qty else "-", mat, dims, ref]
        for v_, (_n, w), xa in zip(vals, cols, xs):
            mx = int(w / (2.6 * 0.52))
            sh.text(xa + 1.5, y - rh + 1.8, v_ if len(v_) <= mx else v_[:mx - 2] + "..", 2.6)
        sh.line(x0, y - rh, xs[-1], y - rh, 0.18)
        y -= rh
    for xa in xs:
        sh.line(xa, y, xa, ytop, 0.35)
    sh.line(x0, y, xs[-1], y, 0.5)
    sh.line(x0, ytop, xs[-1], ytop, 0.5)
    return sh


def sheet_strip(doc, nr, objs):
    pt = next(p for p in M["parts"] if p["id"] == "banda")
    o = objs["banda"]
    src = [o] + ([objs["piesa"]] if "piesa" in objs else [])
    bb = _bbox(src)
    sh = Sheet(doc, nr, "A3", pt["name"], pt["mat"], "Planul benzii")
    sc = pick_scale((bb.XLength, 380), (bb.YLength, 150))
    v = sh.view(src, (0, 0, 1), sc, 25 + 190, 287 - 20 - bb.YLength * sc / 2, name="Banda")
    sh.set_scale(sc)
    sh.text(215, 287 - 8, f"PLANUL BENZII ({scale_txt(sc)}) - axa presei = 0,0", 3.5, True, "middle")
    sh.paragraph(28, 58, 195, [("Date", True)] + pt["draw"]["notes"], 2.6, ymin=12)
    sh._dims = [(v, bb, "top", False, True)]
    return sh


def _plate_text(pt):
    lines = [("Note", True)] + pt["draw"]["notes"]
    if pt["draw"]["holes"]:
        lines.append(("Gaurile (coordonate fata de axa presei 0,0)", True))
        for g in pt["draw"]["holes"]:
            lines.append((f"{g['L']}: {len(g['pts'])} x {g['label']}", True))
            pos = [f"{q[2]} ({fnum(q[0])}; {fnum(q[1])})" for q in g["pts"]]
            for k in range(0, len(pos), 3):
                lines.append("     " + "   ".join(pos[k:k + 3]))
    return lines


def sheet_plate(doc, nr, pt, o):
    sh = Sheet(doc, nr, "A3", pt["name"], pt["mat"], "Desen de executie")
    bb = exact_bb(o.Shape)
    lines = _plate_text(pt)
    # varianta R: vederile in stanga, textul in coloana din dreapta
    scR = pick_scale((bb.XLength, 240), (bb.YLength + bb.ZLength, 190))
    # varianta B: vederile pe toata latimea, textul dedesubt (stanga cartusului + deasupra lui)
    scB = pick_scale((bb.XLength, 370), (bb.YLength + bb.ZLength, 140))
    hB = 287 - 10 - (bb.YLength + bb.ZLength) * scB - 34
    fitB = Sheet.measure(190, lines, 2.4) <= (hB - 12) + max(0, hB - 64)
    if scB > scR and fitB:
        sc, xc = scB, 25 + 190
        y_sec = 287 - 12 - bb.ZLength * sc / 2
        y_top = y_sec - bb.ZLength * sc / 2 - 22 - bb.YLength * sc / 2
        ybot = y_top - bb.YLength * sc / 2 - 16
        y = sh.paragraph(28, ybot, 195, lines, 2.4, ymin=14)
        rest = lines
        if y < 14:     # continua deasupra cartusului
            used = 0
            yy = ybot
            for i_, l_ in enumerate(lines):
                yy -= Sheet.measure(195, [l_], 2.4)
                if yy < 14:
                    used = i_
                    break
            rest = lines[used:]
            sh.paragraph(228, ybot, 180, rest, 2.4, ymin=64)
    else:
        sc, xc = scR, 25 + 120
        y_sec = 287 - 12 - bb.ZLength * sc / 2
        y_top = y_sec - bb.ZLength * sc / 2 - 24 - bb.YLength * sc / 2
        size = 2.4
        while Sheet.measure(140, lines, size) > 220 and size > 1.7:
            size -= 0.15
        sh.paragraph(270, 281, 140, lines, size, ymin=63)
    sh.set_scale(sc)
    top = sh.view([o], (0, 0, 1), sc, xc, y_top, hidden=len(o.Shape.Faces) < 1500, name="Sus")
    sec_y = pt["draw"]["sec_y"]
    if sec_y is None or not (bb.YMin < sec_y < bb.YMax):
        sec_y = bb.Center.y
    sec = sh.section(top, [o], sc, xc, y_sec, (bb.Center.x, sec_y, bb.Center.z))
    sh.text(xc, y_sec + bb.ZLength * sc / 2 + 5, "SECTIUNEA A-A", 3.2, True, "middle")
    # literele gaurilor si axa presei pe vederea de sus (centrul vederii = centrul gabaritului)
    cx, cy = bb.Center.x, bb.Center.y
    for g in pt["draw"]["holes"]:
        for q in g["pts"]:
            px = xc + (q[0] - cx) * sc
            py = y_top + (q[1] - cy) * sc
            sh.text(px + q[3] / 2 * sc + 0.5, py + 0.5, q[2], 2.0, False, "start", "#1d4ed8")
    ax, ay = xc + (0 - cx) * sc, y_top + (0 - cy) * sc
    sh.line(ax - 4, ay, ax + 4, ay, 0.18, "#c00", "3,1,0.6,1")
    sh.line(ax, ay - 4, ax, ay + 4, 0.18, "#c00", "3,1,0.6,1")
    sh.text(ax + 1, ay - 2.8, "0,0", 1.8, False, "start", "#c00")
    sh._dims = [(top, bb, "top", True, True), (sec, bb, "front", False, True)]
    return sh


def sheet_punch(doc, nr, pt, o):
    bb = exact_bb(o.Shape)
    sc4 = pick_scale((bb.XLength, 140), (bb.YLength + bb.ZLength, 100))
    sc3 = pick_scale((bb.XLength, 230), (bb.YLength + bb.ZLength, 190))
    fmt = "A4" if (sc4 >= 1 or sc4 >= sc3) else "A3"
    sc = sc4 if fmt == "A4" else sc3
    sh = Sheet(doc, nr, fmt, pt["name"] if pt["qty"] <= 1 else f"{pt['name']} (x{pt['qty']})", pt["mat"],
               "Desen de executie")
    if fmt == "A4":
        xc, ytop_, xt, wt, ytxt = 22 + 78, 200.0, 180.0, 106.0, 194.0
    else:
        xc, ytop_, xt, wt, ytxt = 25 + 125, 287.0, 270.0, 138.0, 281.0
    y_front = ytop_ - 12 - bb.ZLength * sc / 2
    y_top = y_front - bb.ZLength * sc / 2 - 22 - bb.YLength * sc / 2
    front = sh.view([o], (0, -1, 0), sc, xc, y_front, hidden=True, name="Fata")
    top = sh.view([o], (0, 0, 1), sc, xc, y_top, hidden=True, name="Sus")
    sh.set_scale(sc)
    sh.text(xc, y_front + bb.ZLength * sc / 2 + 4, "VEDERE DIN FATA", 2.8, True, "middle")
    sh.text(xc, y_top + bb.YLength * sc / 2 + 4, "VEDERE DE SUS", 2.8, True, "middle")
    sh.paragraph(xt, ytxt, wt, [("Note", True), f"gabarit {pt['dims']} mm"] + pt["draw"]["notes"], 2.4, ymin=63)
    sh._dims = [(top, bb, "top", True, True), (front, bb, "front", False, True)]
    return sh


# ------------------------------------------------------------ plansele de contur cotat (numai SVG)
CT_COLS = ((25.0, 210.0, 14.0), (222.0, 405.0, 73.0))      # x0, x1, y de jos al coloanei (cartusul in dreapta jos)
CT_TOP = 268.0
CT_ROW = 3.3


def _ct_items(pt):
    """Continutul plansei de contur, ca elemente asezate pe coloane: (inaltime, tip, date)."""
    d = pt["draw"]
    it = []
    for k, t in enumerate(d["contours"]):
        n = len(t["pos"])
        nm = t.get("name") or f"Tipul {k + 1}"
        if t.get("d"):
            it.append((5.0, "hdr", f"{nm}: {n} buc. - " + ("rotund" if t.get("name") else "gaura rotunda") +
                       f" Ø{fnum(t['d'], 3)}"))
        else:
            it.append((5.0, "hdr", f"{nm}: {n} buc. - contur din {len(t['els'])} elemente "
                                   f"(gabarit {fnum(t['bb'][2] - t['bb'][0], 3)} x {fnum(t['bb'][3] - t['bb'][1], 3)})"))
            w, h = t["bb"][2] - t["bb"][0], t["bb"][3] - t["bb"][1]
            sc = min(165.0 / max(w, 1e-6), 90.0 / max(h, 1e-6))
            sc = next((q for q in SCALES if q <= sc), SCALES[-1])
            it.append((h * sc + 16.0, "draw", (t, sc)))
            it.append((CT_ROW, "row", ("Nr", "X", "Y", "element pana la urmatorul punct", "R", "Xc", "Yc")))
            for i, e in enumerate(t["els"]):
                if e["k"] == "L":
                    it.append((CT_ROW, "row", (f"P{i + 1}", fnum(e["s"][0], 3), fnum(e["s"][1], 3), "linie", "", "", "")))
                else:
                    it.append((CT_ROW, "row", (f"P{i + 1}", fnum(e["s"][0], 3), fnum(e["s"][1], 3),
                                               "arc " + ("trigonometric" if e["ccw"] else "orar"), fnum(e["R"], 3),
                                               fnum(e["c"][0], 3), fnum(e["c"][1], 3))))
            it.append((2.0, "gap", None))
        pos = [f"({fnum(q[0], 3)}; {fnum(q[1], 3)}" + (f"; {fnum(q[2], 2)}°)" if abs(q[2]) > 1e-6 else ")")
               for q in t["pos"]]
        it.append((CT_ROW, "txt", "pozitiile " + ("centrului (X; Y):" if t.get("d") else
                                                  "lui O (X; Y; unghi) fata de axa presei:")))
        per = 3 if any(abs(q[2]) > 1e-6 for q in t["pos"]) else 4
        for j in range(0, len(pos), per):
            it.append((CT_ROW, "txt", "     " + "   ".join(pos[j:j + per])))
        it.append((4.0, "gap", None))
    return it


def contour_pages(pt):
    """Imparte continutul pe coloane / planse -> lista de pagini, fiecare = lista (coloana, y, tip, date)."""
    pages, cur = [], []
    col, y = 0, CT_TOP
    items = _ct_items(pt)
    for i, (h, kind, data) in enumerate(items):
        x0, x1, yb = CT_COLS[col]
        if kind == "hdr":                              # titlul ramane langa desen / primele randuri
            h = h + sum(q[0] for q in items[i + 1:i + 3])
        if y - h < yb and not (kind == "gap"):
            col += 1
            if col >= len(CT_COLS):
                pages.append(cur)
                cur, col = [], 0
            y = CT_TOP
        if kind == "gap" and y == CT_TOP:
            continue
        cur.append((col, y, kind, data))
        y -= items[i][0]
    if cur:
        pages.append(cur)
    return pages


def _ct_draw(sh, x0, x1, ytop, t, sc):
    """Conturul marit: elementele, punctele P1..Pn, punctul de referinta O si gabaritul cotat."""
    H = sh.H
    bb = t["bb"]
    w, h = (bb[2] - bb[0]) * sc, (bb[3] - bb[1]) * sc
    ox = (x0 + x1) / 2 - (bb[0] + bb[2]) / 2 * sc          # pozitia lui O pe hartie
    oy = ytop - 8.0 - bb[3] * sc
    P = lambda q: (ox + q[0] * sc, H - (oy + q[1] * sc))  # noqa: E731
    d = []
    for i, e in enumerate(t["els"]):
        sx, sy = P(e["s"])
        ex, ey = P(e["e"])
        if i == 0 or math.dist(t["els"][i - 1]["e"], e["s"]) > 1e-6:
            d.append(f"M{sx:.3f},{sy:.3f}")
        if e["k"] == "L":
            d.append(f"L{ex:.3f},{ey:.3f}")
        else:
            a0 = math.atan2(e["s"][1] - e["c"][1], e["s"][0] - e["c"][0])
            a1 = math.atan2(e["e"][1] - e["c"][1], e["e"][0] - e["c"][0])
            th = (a1 - a0) % (2 * math.pi) if e["ccw"] else (a0 - a1) % (2 * math.pi)
            if th < 1e-9:
                th = 2 * math.pi
            R = e["R"] * sc
            if th > math.pi * 1.999:                  # cerc intreg: doua jumatati
                mx, my = P((2 * e["c"][0] - e["s"][0], 2 * e["c"][1] - e["s"][1]))
                sw = 0 if e["ccw"] else 1
                d.append(f"A{R:.3f},{R:.3f} 0 0 {sw} {mx:.3f},{my:.3f} A{R:.3f},{R:.3f} 0 0 {sw} {ex:.3f},{ey:.3f}")
            else:
                d.append(f"A{R:.3f},{R:.3f} 0 {1 if th > math.pi else 0} {0 if e['ccw'] else 1} {ex:.3f},{ey:.3f}")
    sh.svg.append(f'<path d="{" ".join(d)}" fill="none" stroke="#000" stroke-width="0.45"/>')
    n = len(t["els"])
    fs = 1.8 if n <= 40 else 1.4
    for i, e in enumerate(t["els"]):
        px, py = P(e["s"])
        sh.svg.append(f'<circle cx="{px:.3f}" cy="{py:.3f}" r="0.45" fill="#1d4ed8"/>')
        vx, vy = e["s"][0] - 0.0, e["s"][1] - 0.0         # eticheta spre exterior (dinspre O)
        L = math.hypot(vx, vy) or 1.0
        tx, ty = px + vx / L * 2.2, py - vy / L * 2.2
        sh.svg.append(f'<text x="{tx:.3f}" y="{ty + fs * 0.35:.3f}" font-family="{FONT}" font-size="{fs}" '
                      f'fill="#1d4ed8" text-anchor="middle">P{i + 1}</text>')
        if e["k"] == "A" and e["R"] * sc > 2.5:
            cx_, cy_ = P(e["c"])
            if x0 < cx_ < x1:
                sh.svg.append(f'<path d="M{cx_ - 0.9:.3f},{cy_:.3f} H{cx_ + 0.9:.3f} M{cx_:.3f},{cy_ - 0.9:.3f} '
                              f'V{cy_ + 0.9:.3f}" stroke="#888" stroke-width="0.15"/>')
    # punctul de referinta O
    oxp, oyp = P((0.0, 0.0))
    sh.svg.append(f'<path d="M{oxp - 3:.3f},{oyp:.3f} H{oxp + 3:.3f} M{oxp:.3f},{oyp - 3:.3f} V{oyp + 3:.3f}" '
                  f'stroke="#c00" stroke-width="0.2"/>')
    sh.svg.append(f'<text x="{oxp + 0.8:.3f}" y="{oyp - 0.8:.3f}" font-family="{FONT}" font-size="2" fill="#c00">O</text>')
    # gabaritul cotat
    xa, xb = ox + bb[0] * sc, ox + bb[2] * sc
    ya, yb = oy + bb[1] * sc, oy + bb[3] * sc
    yd = ya - 5.0
    sh.line(xa, ya - 1, xa, yd - 1.2, 0.15)
    sh.line(xb, ya - 1, xb, yd - 1.2, 0.15)
    sh.line(xa, yd, xb, yd, 0.15)
    sh.svg.append(_arrow(xa, H - yd, 0.0) + _arrow(xb, H - yd, math.pi))
    sh.text((xa + xb) / 2, yd + 0.8, fnum(bb[2] - bb[0], 3), 2.2, False, "middle")
    xd = xb + 5.0
    sh.line(xb + 1, ya, xd + 1.2, ya, 0.15)
    sh.line(xb + 1, yb, xd + 1.2, yb, 0.15)
    sh.line(xd, ya, xd, yb, 0.15)
    sh.svg.append(_arrow(xd, H - ya, -math.pi / 2) + _arrow(xd, H - yb, math.pi / 2))
    sh.text(xd + 1.2, (ya + yb) / 2 - 0.8, fnum(bb[3] - bb[1], 3), 2.2)
    sh.text(x0, ytop - 3.0, f"scara {scale_txt(sc)}", 1.9, False, "start", "#555")


def sheet_contours(doc, nr, pt, page, k, n):
    d = pt["draw"]
    sh = Sheet(doc, nr, "A3", (pt["name"] + " - CONTUR")[:48], pt["mat"], "Desen de executie - contur cotat")
    sh.fields["scale"] = "-"
    head = f"CONTURURI COTATE: {d.get('ctitle', '')}" + (f"  (plansa {k + 1} din {n})" if n > 1 else "")
    sh.text(25, 281, head, 3.4, True)
    sh.text(25, 276, "O = punctul de referinta (centrul de greutate al conturului); P1..Pn si centrele arcelor (Xc; Yc) "
                     "fata de O; pozitiile lui O fata de axa presei 0,0; unghiul = rotirea fata de tabel (trigonometric)",
            2.2)
    sh.text(25, 272, (d.get("cref") + "; " if d.get("cref") else "") +
            "cote in mm; contur taiat cu fir, abaterea profilului 0,005; fisierul DXF contine acelasi contur 1:1", 2.2)
    tab = (0.0, 12.0, 34.0, 56.0, 118.0, 136.0, 160.0)
    for col, y, kind, data in page:
        x0, x1, _yb = CT_COLS[col]
        if kind == "hdr":
            sh.text(x0, y - 3.5, data, 2.8, True)
        elif kind == "draw":
            _ct_draw(sh, x0, x1, y, *data)
        elif kind == "row":
            bold = data[0] == "Nr"
            for c_, v_ in zip(tab, data):
                sh.text(x0 + c_, y - 2.4, v_, 2.1, bold)
            sh.line(x0, y - 3.2, x1, y - 3.2, 0.1, "#999")
        elif kind == "txt":
            sh.text(x0, y - 2.4, data, 2.1)
    return sh


def add_dims(sheets):
    for sh in sheets:
        for v, bb, mode, kx, ky in getattr(sh, "_dims", []):
            try:
                outer_dims(sh, v, bb, mode, kx, ky)
            except Exception as ex:
                status(f"  cote plansa {sh.nr}: {ex}")


if JPATH:                                       # rulat ca script (freecadcmd / freecad cu STANTA_JSON)
    try:
        main()
    except Exception:
        status("EROARE\n" + traceback.format_exc())
    if GUI:
        os._exit(0)
