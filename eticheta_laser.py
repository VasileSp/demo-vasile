# -*- coding: utf-8 -*-
"""
Eticheta Laser - editor simplu de etichete pentru motoare si transformatoare.
Rezultat: DXF (R12) / PLT cu contururi INCHISE, gata de import in EzCad si hasurare (Hatch).

- text din fonturi Windows (TTF/OTF), mutare + scalare cu mouse-ul (manere)
- dreptunghiuri / rame, elipse / gauri, linii (cu grosime)
- import poza + vectorizare (potrace), import DXF
- sabloane: motor asincron, transformator
- previzualizare exact ca hasura finala (uniune + par-impar)
"""
import json, math, os, sys, copy, glob
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

import numpy as np
import logging
logging.getLogger("ezdxf").setLevel(logging.ERROR)
import shapely
from shapely.geometry import Polygon, MultiPolygon, box as sbox
from shapely import affinity
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
from PIL import Image, ImageDraw, ImageTk

APP = "Eticheta Laser"
VERSIUNE = "1.0"
FIRMA = "SC LINEX WOLF srl"
FROZEN = getattr(sys, "frozen", False)
BASE = os.path.dirname(sys.executable if FROZEN else os.path.abspath(__file__))

# ---------------------------------------------------------------- fonturi
FONT_DIRS = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
             os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Microsoft\Windows\Fonts")]
FONT_CACHE = os.path.join(BASE, "fonturi_cache.json")
_fonts = {}       # nume afisat -> cale
_ttf = {}         # cale -> TTFont
_txt_cache = {}


def scan_fonturi():
    cache = {}
    if os.path.exists(FONT_CACHE):
        try:
            cache = json.load(open(FONT_CACHE, encoding="utf-8"))
        except Exception:
            cache = {}
    files = []
    for d in FONT_DIRS:
        for ext in ("*.ttf", "*.otf", "*.TTF", "*.OTF"):
            files += glob.glob(os.path.join(d, ext))
    files = sorted(set(os.path.normcase(f) for f in files))
    changed = False
    for f in files:
        if f not in cache:
            try:
                t = TTFont(f, lazy=True)
                n = t["name"]
                fam = n.getDebugName(1) or os.path.basename(f)
                sty = n.getDebugName(2) or ""
                cache[f] = f"{fam} {sty}".strip() if sty.lower() not in ("regular", "normal", "") else fam
                t.close()
            except Exception:
                cache[f] = None
            changed = True
    if changed:
        try:
            json.dump(cache, open(FONT_CACHE, "w", encoding="utf-8"))
        except Exception:
            pass
    for f, name in cache.items():
        if name and os.path.exists(f):
            _fonts.setdefault(name, f)
    return _fonts


def font_implicit():
    for n in ("Arial", "Arial Bold", "DejaVu Sans"):
        if n in _fonts:
            return n
    return sorted(_fonts)[0] if _fonts else ""


def cale_font(nume):
    if nume in _fonts:
        return _fonts[nume]
    if os.path.exists(nume):
        return nume
    return _fonts.get(font_implicit())


class FlatPen(BasePen):
    """Aplatizeaza conturul glifei in poligoane."""

    def __init__(self, gs, step):
        super().__init__(gs)
        self.contours, self.cur, self.step = [], None, step

    def _n(self, *pts):
        L = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
        return max(2, min(24, int(L / self.step)))

    def _moveTo(self, p):
        self.cur = [p]

    def _lineTo(self, p):
        self.cur.append(p)

    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        for t in np.linspace(0, 1, self._n(p0, p1, p2, p3) + 1)[1:]:
            u = 1 - t
            self.cur.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                             u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))

    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        for t in np.linspace(0, 1, self._n(p0, p1, p2) + 1)[1:]:
            u = 1 - t
            self.cur.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                             u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))

    def _closePath(self):
        if self.cur and len(self.cur) > 2:
            self.contours.append(np.array(self.cur, float))
        self.cur = None

    _endPath = _closePath


def geom_text(font_name, text):
    """-> (grupe de contururi in unitati font, y in jos, origine stanga-sus), w0, h0, cap"""
    path = cale_font(font_name)
    key = (path, text)
    if key in _txt_cache:
        return _txt_cache[key]
    if path not in _ttf:
        _ttf[path] = TTFont(path, fontNumber=0)
    f = _ttf[path]
    upm = f["head"].unitsPerEm
    cap = getattr(f["OS/2"], "sCapHeight", 0) or int(upm * 0.7)
    desc = abs(f["hhea"].descent) or int(upm * 0.2)
    cmap = f.getBestCmap()
    gs = f.getGlyphSet()
    hmtx = f["hmtx"]
    x = 0.0
    groups = []
    for ch in text:
        gn = cmap.get(ord(ch))
        if gn is None:
            gn = cmap.get(ord("?"), ".notdef")
        pen = FlatPen(gs, upm / 40.0)
        try:
            gs[gn].draw(pen)
        except Exception:
            pass
        if pen.contours:
            groups.append([c + (x, 0) for c in pen.contours])
        x += hmtx[gn][0]
    if groups:
        allp = np.vstack([c for g in groups for c in g])
        x0, x1 = allp[:, 0].min(), allp[:, 0].max()
    else:
        x0, x1 = 0.0, max(x, upm * 0.3)
    out = [[np.column_stack([c[:, 0] - x0, cap - c[:, 1]]) for c in g] for g in groups]
    res = (out, max(x1 - x0, 1.0), float(cap + desc), float(cap))
    _txt_cache[key] = res
    return res


# ---------------------------------------------------------------- geometrie
def rrect(x0, y0, x1, y1, r, n=8):
    w, h = x1 - x0, y1 - y0
    r = max(0.0, min(r, w / 2, h / 2))
    if r < 1e-6:
        return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for a in np.linspace(a0, a0 + 90, n + 1):
            pts.append((cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))))
    return np.array(pts)


def ellipse(cx, cy, rx, ry, n=72):
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.column_stack([cx + rx * np.cos(t), cy + ry * np.sin(t)])


def evenodd(contours):
    """Contururi inchise -> geometrie shapely dupa regula par-impar (contururi imbricate)."""
    polys = []
    for c in contours:
        if len(c) < 3:
            continue
        p = Polygon(c)
        if not p.is_valid:
            p = p.buffer(0)
        if p.area > 1e-9:
            polys.append(p)
    if not polys:
        return Polygon()
    if len(polys) == 1:
        return polys[0]
    polys.sort(key=lambda p: -Polygon(p.exterior).area)
    pts = [p.representative_point() for p in polys]
    xs = np.array([q.x for q in pts]); ys = np.array([q.y for q in pts])
    depth = np.zeros(len(polys), int)
    for i, p in enumerate(polys):
        if i + 1 < len(polys):
            depth[i + 1:] += shapely.contains_xy(p, xs[i + 1:], ys[i + 1:]).astype(int)
    levels = {}
    for p, d in zip(polys, depth):
        levels.setdefault(d, []).append(p)
    res = []
    for d in sorted(levels):
        if d % 2 == 0:
            g = shapely.union_all(levels[d])
            if d + 1 in levels:
                g = g.difference(shapely.union_all(levels[d + 1]))
            res.append(g)
    return shapely.union_all(res).buffer(0)


def polys_of(g):
    if g is None or g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    if isinstance(g, MultiPolygon):
        return list(g.geoms)
    return [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)] + \
        [q for p in getattr(g, "geoms", []) if isinstance(p, MultiPolygon) for q in p.geoms]


# ---------------------------------------------------------------- obiecte
class Obj:
    tip = "obj"
    aspect = False          # pastreaza proportia la colturi (fara Shift)

    def __init__(self, **kw):
        self.x = 0.0; self.y = 0.0; self.w = 10.0; self.h = 10.0
        self.rot = 0.0
        self.op = "adauga"   # adauga / scade
        self.__dict__.update(kw)

    def to_dict(self):
        d = {k: v for k, v in self.__dict__.items() if not k.startswith("_")}
        d["tip"] = self.tip
        return d

    def groups(self):
        """grupe de contururi in coordonate cutie (0..w, 0..h)"""
        return []

    def _key(self):
        return json.dumps(self.to_dict(), sort_keys=True, default=str)

    def geom(self):
        k = self._key()
        if getattr(self, "_gk", None) != k:
            gs = [evenodd(g) for g in self.groups()]
            g = shapely.union_all(gs) if gs else Polygon()
            if self.rot:
                g = affinity.rotate(g, self.rot, origin=(self.w / 2, self.h / 2))
            self._g = affinity.translate(g, self.x, self.y)
            self._gk = k
        return self._g

    def center(self):
        return self.x + self.w / 2, self.y + self.h / 2

    def to_world(self, lx, ly):
        a = math.radians(self.rot)
        dx, dy = lx - self.w / 2, ly - self.h / 2
        cx, cy = self.center()
        return cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a)

    def to_local(self, X, Y):
        a = math.radians(-self.rot)
        cx, cy = self.center()
        dx, dy = X - cx, Y - cy
        return dx * math.cos(a) - dy * math.sin(a) + self.w / 2, dx * math.sin(a) + dy * math.cos(a) + self.h / 2

    def hit(self, X, Y, tol):
        lx, ly = self.to_local(X, Y)
        return -tol <= lx <= self.w + tol and -tol <= ly <= self.h + tol


class TextObj(Obj):
    tip = "text"
    aspect = True

    def __init__(self, **kw):
        self.text = "TEXT"; self.font = font_implicit(); self.ancora = "stanga"
        cap = kw.pop("cap", 5.0)
        nou = "w" not in kw
        super().__init__(**kw)
        if nou:
            _, w0, h0, capu = self.nat()
            self.h = cap * h0 / capu
            self.w = self.h * w0 / h0

    def nat(self):
        return geom_text(self.font, self.text or " ")

    def cap_mm(self):
        _, w0, h0, cap = self.nat()
        return self.h * cap / h0

    def latime_rel(self):
        _, w0, h0, _ = self.nat()
        return (self.w / self.h) / (w0 / h0)

    def set_text(self, t, font=None):
        wf = self.latime_rel()
        ax = {"stanga": self.x, "centru": self.x + self.w / 2, "dreapta": self.x + self.w}[self.ancora]
        self.text = t
        if font:
            self.font = font
        _, w0, h0, _ = self.nat()
        self.w = self.h * w0 / h0 * wf
        self.x = {"stanga": ax, "centru": ax - self.w / 2, "dreapta": ax - self.w}[self.ancora]

    def groups(self):
        g, w0, h0, _ = self.nat()
        s = np.array([self.w / w0, self.h / h0])
        return [[c * s for c in grp] for grp in g]


class VectObj(Obj):
    """contururi normalizate 0..1 (poza vectorizata / DXF importat)"""
    tip = "vector"
    aspect = True

    def __init__(self, **kw):
        self.contururi = []   # liste [[x,y],...] normalizate
        self.sursa = ""
        super().__init__(**kw)

    def groups(self):
        s = np.array([self.w, self.h])
        return [[np.array(c) * s for c in self.contururi]]


class RectObj(Obj):
    tip = "dreptunghi"

    def __init__(self, **kw):
        self.grosime = 0.0   # 0 = plin
        self.raza = 0.0
        super().__init__(**kw)

    def groups(self):
        c = [rrect(0, 0, self.w, self.h, self.raza)]
        t = self.grosime
        if t > 0 and self.w > 2 * t and self.h > 2 * t:
            c.append(rrect(t, t, self.w - t, self.h - t, max(0, self.raza - t)))
        return [c]


class EllipseObj(Obj):
    tip = "elipsa"

    def __init__(self, **kw):
        self.grosime = 0.0
        super().__init__(**kw)

    def groups(self):
        c = [ellipse(self.w / 2, self.h / 2, self.w / 2, self.h / 2)]
        t = self.grosime
        if t > 0 and self.w > 2 * t and self.h > 2 * t:
            c.append(ellipse(self.w / 2, self.h / 2, self.w / 2 - t, self.h / 2 - t))
        return [c]


TIPURI = {c.tip: c for c in (TextObj, VectObj, RectObj, EllipseObj)}


def obj_from_dict(d):
    d = dict(d)
    cls = TIPURI[d.pop("tip")]
    return cls(**d)


# ---------------------------------------------------------------- document
class Doc:
    def __init__(self):
        self.W = 100.0; self.H = 60.0; self.R = 3.0
        self.objs = []
        self.sablon = None      # 'motor' / 'trafo'
        self.date = {}

    def to_dict(self):
        return {"W": self.W, "H": self.H, "R": self.R, "sablon": self.sablon, "date": self.date,
                "obiecte": [o.to_dict() for o in self.objs]}

    def load(self, d):
        self.W, self.H, self.R = d["W"], d["H"], d.get("R", 0)
        self.sablon, self.date = d.get("sablon"), d.get("date") or {}
        self.objs = [obj_from_dict(o) for o in d["obiecte"]]

    def placa(self):
        return Polygon(rrect(0, 0, self.W, self.H, self.R))

    def rezultat(self, invers=False, margine=1.0):
        add = [o.geom() for o in self.objs if o.op != "scade"]
        sub = [o.geom() for o in self.objs if o.op == "scade"]
        g = shapely.union_all(add) if add else Polygon()
        if sub:
            g = g.difference(shapely.union_all(sub))
        if invers:
            pl = Polygon(rrect(margine, margine, self.W - margine, self.H - margine, max(0, self.R - margine)))
            g = pl.difference(g)
        return g.buffer(0)


def inele(g, tol=0.005):
    """geometrie -> lista de contururi inchise (numpy, mm, y in jos)"""
    out = []
    g = g.simplify(tol) if tol else g
    for p in polys_of(g):
        out.append(np.array(p.exterior.coords))
        for i in p.interiors:
            out.append(np.array(i.coords))
    return out


def export_fisier(doc, path, invers=False, margine=1.0, contur_eticheta=True, centrat=True, oglinda=False):
    g = doc.rezultat(invers, margine)
    rings = inele(g)
    outl = [np.array(doc.placa().exterior.coords)] if contur_eticheta else []

    def tr(a):
        a = np.array(a, float)
        x = a[:, 0] - (doc.W / 2 if centrat else 0)
        y = (doc.H - a[:, 1]) - (doc.H / 2 if centrat else 0)
        if oglinda:
            x = -x
        return np.column_stack([x, y])

    ext = os.path.splitext(path)[1].lower()
    if ext == ".plt":
        lines = ["IN;SP1;"]
        for a in [tr(r) for r in rings] + [tr(r) for r in outl]:
            q = np.round(a * 40).astype(int)
            lines.append(f"PU{q[0,0]},{q[0,1]};PD" + ",".join(f"{x},{y}" for x, y in q[1:]) + f",{q[0,0]},{q[0,1]};")
        lines.append("PU;SP0;")
        open(path, "w").write("\n".join(lines))
    elif ext == ".svg":
        allr = [tr(r) for r in rings]
        d = " ".join("M" + " L".join(f"{x:.4f},{-y:.4f}" for x, y in a) + " Z" for a in allr)
        xs = -doc.W / 2 if centrat else 0
        ys = -doc.H / 2 if centrat else -doc.H
        s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{doc.W}mm" height="{doc.H}mm" '
             f'viewBox="{xs} {ys} {doc.W} {doc.H}">',
             f'<path fill="black" fill-rule="evenodd" d="{d}"/>']
        for a in [tr(r) for r in outl]:
            s.append('<path fill="none" stroke="red" stroke-width="0.1" d="M' +
                     " L".join(f"{x:.4f},{-y:.4f}" for x, y in a) + ' Z"/>')
        s.append("</svg>")
        open(path, "w").write("\n".join(s))
    else:
        import ezdxf
        d = ezdxf.new("R12")
        d.layers.add("GRAVURA", color=7)
        if outl:
            d.layers.add("CONTUR_ETICHETA", color=1)
        m = d.modelspace()
        for r in rings:
            a = tr(r)[:-1] if np.allclose(r[0], r[-1]) else tr(r)
            m.add_polyline2d([tuple(p) for p in a], close=True, dxfattribs={"layer": "GRAVURA"})
        for r in outl:
            a = tr(r)[:-1]
            m.add_polyline2d([tuple(p) for p in a], close=True, dxfattribs={"layer": "CONTUR_ETICHETA"})
        d.saveas(path)
    return len(rings)


# ---------------------------------------------------------------- sabloane
# Continut dupa IEC 60034-1 (placuta motor) si IEC 60076-1 (placuta transformator).
def _fb():
    return "Arial Bold" if "Arial Bold" in _fonts else font_implicit()


class _Plan:
    """ajutor pentru construirea sabloanelor"""

    def __init__(self, doc, W, H, R=4.0):
        doc.W, doc.H, doc.R = W, H, R
        self.doc, self.o = doc, []

    def T(self, t, x, y, cap, bold=False, anc="stanga", op="adauga", wmax=None):
        ob = TextObj(text=t, cap=cap, font=_fb() if bold else font_implicit(), ancora=anc, op=op, x=x, y=y)
        if wmax and ob.w > wmax:
            s = wmax / ob.w; ob.w *= s; ob.h *= s
        if anc == "centru":
            ob.x -= ob.w / 2
        elif anc == "dreapta":
            ob.x -= ob.w
        self.o.append(ob)
        return ob

    def rect(self, x, y, w, h, gros=0.0, raza=0.0, op="adauga"):
        self.o.append(RectObj(x=x, y=y, w=w, h=h, grosime=gros, raza=raza, op=op))

    def hl(self, y, x0, x1, t=0.3):
        self.rect(x0, y - t / 2, x1 - x0, t)

    def vl(self, x, y0, y1, t=0.3):
        self.rect(x - t / 2, y0, t, y1 - y0)

    def cerc(self, cx, cy, d, gros=0.0, op="adauga"):
        self.o.append(EllipseObj(x=cx - d / 2, y=cy - d / 2, w=d, h=d, grosime=gros, op=op))

    def geom(self, g, op="adauga"):
        x0, y0, x1, y1 = g.bounds
        W, H = x1 - x0, y1 - y0
        cont = [((np.array(r) - [x0, y0]) / [W, H]).tolist() for r in inele(g, 0)]
        self.o.append(VectObj(contururi=cont, x=x0, y=y0, w=W, h=H, sursa="sablon", op=op))

    def linii(self, segs, t, rotunjit=True):
        from shapely.geometry import LineString
        self.geom(shapely.union_all([LineString(s).buffer(t / 2, cap_style=1 if rotunjit else 2, join_style=1)
                                     for s in segs]))

    def celula(self, x, y, w, h, leg, val, cv=3.0):
        self.T(leg, x + 1.2, y + 1.3, 1.6)
        if val:
            self.T(val, x + 1.2, y + h - 1.5 - cv, cv, True, wmax=w - 2.4)

    def grila(self, x0, y0, rows):
        """rows = [(h, [(w, legenda, valoare), ...]), ...]"""
        y = y0
        W = sum(c[0] for c in rows[0][1])
        for i, (h, cells) in enumerate(rows):
            x = x0
            for j, (w, leg, val) in enumerate(cells):
                self.celula(x, y, w, h, leg, val)
                x += w
                if j < len(cells) - 1:
                    self.vl(x, y, y + h)
            y += h
            if i < len(rows) - 1:
                self.hl(y, x0, x0 + W)
        self.rect(x0, y0, W, y - y0, gros=0.4)
        return y

    def tabel(self, x0, y0, cols, hh, rows, rh, cv=3.0):
        """cols = [(w, antet)], rows = [[valori]]"""
        W = sum(c[0] for c in cols)
        x = x0
        for j, (w, ant) in enumerate(cols):
            self.T(ant, x + w / 2, y0 + (hh - 1.7) / 2, 1.7, anc="centru", wmax=w - 1.5)
            if j < len(cols) - 1:
                self.vl(x + w, y0, y0 + hh + rh * len(rows))
            x += w
        y = y0 + hh
        self.hl(y, x0, x0 + W, 0.4)
        for i, r in enumerate(rows):
            x = x0
            for (w, _), v in zip(cols, r):
                if v:
                    self.T(v, x + w / 2, y + (rh - cv) / 2, cv, True, anc="centru", wmax=w - 1.5)
                x += w
            y += rh
            if i < len(rows) - 1:
                self.hl(y, x0, x0 + W)
        self.rect(x0, y0, W, y - y0, gros=0.4)
        return y

    def cadru(self, titlu, standard):
        W, H = self.doc.W, self.doc.H
        self.rect(2.5, 2.5, W - 5, H - 5, gros=0.6, raza=3)
        for cx in (7.5, W - 7.5):
            for cy in (7.5, H - 7.5):
                self.cerc(cx, cy, 4.5, gros=0.35)       # marcaj gauri de fixare
        # numele firmei: text obisnuit (gravat), deasupra benzii, intre gaurile de sus
        self.T(FIRMA, W / 2, 4.8, 4.2, True, anc="centru", wmax=W - 30)
        # banda titlu (plina) cu denumirea produsului decupata
        self.rect(5, 11.5, W - 10, 8, raza=1.2)
        t = self.T(standard, W - 8, 11.5 + (8 - 2.2) / 2, 2.2, True, anc="dreapta", op="scade")
        self.T(titlu, 8, 11.5 + (8 - 4.0) / 2, 4.0, True, op="scade", wmax=W - 22 - t.w)
        return 21.5

    def fin(self, tip, D):
        """obiectele sablonului sunt marcate 'auto' (se regenereaza din date); cele adaugate manual raman"""
        for o in self.o:
            o.auto = 1
        keep = [o for o in self.doc.objs if not getattr(o, "auto", 0)] if self.doc.sablon == tip else []
        self.doc.objs = self.o + keep
        self.doc.sablon, self.doc.date = tip, dict(D)

    def subsol(self):
        self.T("Fabricat in Romania", self.doc.W / 2, self.doc.H - 9.4, 1.9, anc="centru")

    def ce(self, x, y, h):
        R = h / 2; s = 0.24 * R
        cx, cy = x + R, y + R

        def litera(cx, bara):
            a = Polygon(ellipse(cx, cy, R, R, 120)).difference(Polygon(ellipse(cx, cy, R - s, R - s, 120)))
            a = a.difference(Polygon([(cx, cy), (cx + 2 * R, cy - 2 * R), (cx + 2 * R, cy + 2 * R)]))
            if bara:
                a = a.union(sbox(cx - R + s / 2, cy - s / 2, cx + 0.62 * R, cy + s / 2))
            return a
        self.geom(litera(cx, False).union(litera(cx + 1.95 * R, True)))

    def terminale(self, x0, y0, tip):
        """cutie de borne 2x3 (sus W2 U2 V2, jos U1 V1 W1) cu puntile pentru D sau Y"""
        p = 6.5
        xs = [x0 + i * p for i in range(3)]
        y1, y2 = y0, y0 + 9
        for i, x in enumerate(xs):
            self.cerc(x, y1, 3.0, gros=0.3); self.cerc(x, y2, 3.0, gros=0.3)
            self.T(("W2", "U2", "V2")[i], x, y1 - 4.4, 1.6, anc="centru")
            self.T(("U1", "V1", "W1")[i], x, y2 + 2.4, 1.6, anc="centru")
        if tip == "D":
            for x in xs:
                self.vl(x, y1, y2, 1.1)
        else:
            self.hl(y1, xs[0], xs[2], 1.1)
        for i, x in enumerate(xs):           # alimentare L1 L2 L3
            self.vl(x, y2 + 4.6, y2 + 6.4, 0.3)


# ---------------------------------------------------------------- grupe de conexiuni (IEC 60076-1)
GRUPE_IMPLICITE = [
    ("Dyn11", "Distributie MT/JT - cea mai uzuala; neutru JT incarcabil 100 %"),
    ("Dyn5", "Distributie MT/JT, defazaj 150 grade"),
    ("Dyn1", "Distributie MT/JT, defazaj 30 grade (avans)"),
    ("Dyn7", "Distributie MT/JT, defazaj 210 grade"),
    ("Yzn11", "Distributie puteri mici (<= 250 kVA), sarcini dezechilibrate"),
    ("Yzn5", "Distributie puteri mici, defazaj 150 grade"),
    ("Yzn1", "Distributie puteri mici, defazaj 30 grade"),
    ("Yyn0", "Distributie; neutru JT incarcabil limitat (~10 % In)"),
    ("Yyn6", "Distributie; neutru JT incarcabil limitat, defazaj 180 grade"),
    ("YNyn0", "Autotransformatoare / interconexiune, ambele neutre scoase"),
    ("YNd11", "Ridicator de bloc (generator pe JT), neutru IT legat la pamant"),
    ("YNd5", "Ridicator de bloc, defazaj 150 grade"),
    ("YNd1", "Ridicator de bloc, defazaj 30 grade"),
    ("Yd11", "Coborator / ridicator fara neutru IT"),
    ("Yd5", "Coborator / ridicator, defazaj 150 grade"),
    ("Yd1", "Coborator / ridicator, defazaj 30 grade"),
    ("Yd7", "Coborator / ridicator, defazaj 210 grade"),
    ("Dd0", "Transformatoare de separare / cuptoare"),
    ("Dd6", "Separare, defazaj 180 grade"),
    ("Yy0", "Masura / separare, fara neutre"),
    ("Yy6", "Masura / separare, defazaj 180 grade"),
    ("Dzn0", "Transformatoare de redresare / impamantare"),
    ("Dzn6", "Redresare, defazaj 180 grade"),
]
GRUPE_FISIER = os.path.join(BASE, "grupe_conexiuni.json")


def grupe_db():
    """baza de date cu grupele de conexiuni (fisier JSON editabil, creat la prima pornire)"""
    if not os.path.exists(GRUPE_FISIER):
        try:
            json.dump([{"grupa": g, "descriere": d} for g, d in GRUPE_IMPLICITE],
                      open(GRUPE_FISIER, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            return list(GRUPE_IMPLICITE)
    try:
        return [(e["grupa"], e.get("descriere", "")) for e in json.load(open(GRUPE_FISIER, encoding="utf-8"))]
    except Exception:
        return list(GRUPE_IMPLICITE)


import re
_GR_RE = re.compile(r"^(YN|ZN|D|Y|Z)(yn|zn|d|y|z)(\d{1,2})$")


def _c2v(c):
    """vector de lungime 1 orientat ca acul ceasului la ora c (x dreapta, y sus)"""
    a = math.radians(30 * c)
    return complex(math.sin(a), math.cos(a))


def _ora(v):
    return (math.degrees(math.atan2(v.real, v.imag)) / 30) % 12


def _infasurare(tip, var):
    """bobine [(coloana, nod_inceput, nod_sfarsit, raport)]; tensiunea inceput-sfarsit = fazorul coloanei"""
    o = 1 if var[0] == 0 else -1
    pol = var[1]
    c = []
    if tip == "Y":
        for k in range(3):
            c.append((k, f"T{k}", "N", 1.0) if pol == 0 else (k, "N", f"T{k}", 1.0))
    elif tip == "D":
        for k in range(3):
            a, b = f"T{k}", f"T{(k + o) % 3}"
            c.append((k, a, b, 1.0) if pol == 0 else (k, b, a, 1.0))
    else:   # Z: doua semibobine pe coloane diferite
        h = 1 / math.sqrt(3)
        for k in range(3):
            j = (k + o) % 3
            if pol == 0:
                c += [(k, f"T{k}", f"M{k}", h), (j, "N", f"M{k}", h)]
            else:
                c += [(k, f"M{k}", f"T{k}", h), (j, f"M{k}", "N", h)]
    return c


def _potentiale(coils):
    V = {coils[0][1]: 0j}
    ch = True
    while ch:
        ch = False
        for leg, a, b, m in coils:
            p = _c2v(4 * leg) * m
            if a in V and b not in V:
                V[b] = V[a] - p; ch = True
            elif b in V and a not in V:
                V[a] = V[b] + p; ch = True
    c0 = sum(V[f"T{k}"] for k in range(3)) / 3
    return {k: v - c0 for k, v in V.items()}


_VAR = [(0, 0), (0, 1), (1, 0), (1, 1)]


def rezolva_grupa(s):
    """'Dyn11' -> dict cu schema infasurarilor care realizeaza exact acest defazaj, sau (None, motiv)"""
    s = (s or "").strip()
    m = _GR_RE.match(s)
    if not m:
        return None, "format invalid (ex.: Dyn11, Yzn5, YNd1, Yyn0)"
    H, L, c = m.group(1), m.group(2), int(m.group(3))
    if c > 11:
        return None, "cifra de ceas trebuie sa fie 0...11"
    HT, HN, LT, LN = H[0], len(H) > 1, L[0].upper(), len(L) > 1
    for vh in (_VAR if HT != "Y" else [(0, 0)]):
        Vh = _potentiale(_infasurare(HT, vh))
        ah = _ora(Vh["T0"])
        for vl in _VAR:
            Vl = _potentiale(_infasurare(LT, vl))
            d = (_ora(Vl["T0"]) - ah) % 12
            if abs(d - round(d)) < 1e-6 and round(d) % 12 == c:
                return dict(nume=s, H=HT, HN=HN, L=LT, LN=LN, c=c, vh=vh, vl=vl, ah=ah), ""
    para = (HT == "D") == (LT in "DZ")
    if (c % 2 == 0) == para:
        return None, "cifra posibila doar prin permutarea bornelor (nestandard)"
    par = "para (0, 2, 4, 6, 8, 10)" if para else "impara (1, 5, 7, 11)"
    return None, f"combinatie imposibila: pentru {H}{L} cifra de ceas trebuie sa fie {par}"


def desen_grupa(P, g, x0, y0):
    """schema infasurarilor + diagrama fazoriala pentru grupa rezolvata g; zona ~54 x 42 mm"""
    lin = []           # polilinii (grosime 0.3)
    groase = []        # polilinii fazori (grosime 0.45)
    puncte = []        # (x, y, d) cercuri pline
    inele = []         # (x, y, d) borne
    S = 6.0            # pas coloane

    def bobina(x, ya, yb):
        n = 4; r = abs(yb - ya) / (2 * n); sg = 1 if yb > ya else -1
        pts = []
        for i in range(n):
            cy = ya + sg * r * (2 * i + 1)
            for a in np.linspace(-90, 90, 9):
                pts.append((x + r * 1.4 * math.cos(math.radians(a)), cy + sg * r * math.sin(math.radians(a))))
        lin.append([(x, ya)] + pts + [(x, yb)])

    def infas(tip, var, neutru, yt, dirn, pref):
        """yt = randul bornelor; dirn = +1 (IT, in jos) / -1 (JT, in sus)"""
        Y = lambda d: yt + dirn * d
        xs = [x0 + 3 + k * S for k in range(3)]
        coils = _infasurare(tip, var)
        for k, x in enumerate(xs):
            inele.append((x, yt, 1.4))
            P.T(f"{pref}{'UVW'[k]}", x, yt - 3.3 if dirn > 0 else yt + 1.4, 1.5, anc="centru")
        xn = x0 + 3 + 3 * S
        if tip == "Y":
            for (k, a, b, _) in coils:
                x = xs[k]
                lin.append([(x, Y(0.7)), (x, Y(3))]); bobina(x, Y(3), Y(9))
                lin.append([(x, Y(9)), (x, Y(10.2))])
                puncte.append((x - 1.3, Y(3.6) if a.startswith("T") else Y(8.4), 0.8))
            lin.append([(xs[0], Y(10.2)), (xn if neutru else xs[2], Y(10.2))])
        elif tip == "D":
            o = 1 if var[0] == 0 else -1
            for (k, a, b, _) in coils:
                x = xs[k]
                lin.append([(x, Y(0.7)), (x, Y(3))]); bobina(x, Y(3), Y(9))
                puncte.append((x - 1.3, Y(3.6) if a == f"T{k}" else Y(8.4), 0.8))
                j = (k + o) % 3
                xr = xs[j] - 0.45 * S * o
                lvl = 10.2 + 0.9 * k
                lin.append([(x, Y(9)), (x, Y(lvl)), (xr, Y(lvl)), (xr, Y(2)), (xs[j], Y(2))])
                puncte.append((xs[j], Y(2), 0.7))
        else:   # Z
            o = 1 if var[0] == 0 else -1
            for k in range(3):
                x = xs[k]; j = (k + o) % 3
                lin.append([(x, Y(0.7)), (x, Y(3))]); bobina(x, Y(3), Y(6))
                bobina(xs[j], Y(8.5), Y(11.5))
                lin.append([(x, Y(6)), (xs[j], Y(8.5))])
                lin.append([(xs[j], Y(11.5)), (xs[j], Y(12.4))])
                puncte.append((x - 1.3, Y(3.5) if var[1] == 0 else Y(5.5), 0.7))
                puncte.append((xs[j] - 1.3, Y(11) if var[1] == 0 else Y(9), 0.7))
            lin.append([(xs[0], Y(12.4)), (xn if neutru else xs[2], Y(12.4))])
        if neutru:
            lv = 12.4 if tip == "Z" else 10.2
            lin.append([(xn, Y(lv)), (xn, Y(0.7))])
            inele.append((xn, yt, 1.4))
            P.T(f"{pref}N", xn, yt - 3.3 if dirn > 0 else yt + 1.4, 1.5, anc="centru")

    yIT, yJT = y0 + 9.5, y0 + 41
    infas(g["H"], g["vh"], g["HN"], yIT, 1, "1")
    infas(g["L"], g["vl"], g["LN"], yJT, -1, "2")
    P.T("IT", x0 - 0.8, yIT + 5, 1.8, True, anc="dreapta")
    P.T("JT", x0 - 0.8, yJT - 7, 1.8, True, anc="dreapta")
    # diagrame fazoriale (IT sus, JT jos), 1U la ora 12
    rot = complex(math.cos(math.radians(30 * g["ah"])), math.sin(math.radians(30 * g["ah"])))
    for tip, var, neutru, cy, pref in ((g["H"], g["vh"], g["HN"], y0 + 16, "1"),
                                       (g["L"], g["vl"], g["LN"], y0 + 33, "2")):
        coils = _infasurare(tip, var)
        V = {k: v * rot for k, v in _potentiale(coils).items()}
        R = 6.3 / max(abs(V[f"T{k}"]) for k in range(3))
        cx = x0 + 43
        pt = lambda v: (cx + R * v.real, cy - R * v.imag)
        for (k, a, b, _) in coils:
            groase.append([pt(V[a]), pt(V[b])])
        for k in range(3):
            v = V[f"T{k}"]
            puncte.append((*pt(v), 1.3))
            u = v / abs(v)
            lx, ly = cx + (R * abs(v) + 2.4) * u.real, cy - (R * abs(v) + 2.4) * u.imag
            P.T(f"{pref}{'UVW'[k]}", lx, ly - 0.75, 1.5, anc="centru")
        if neutru:
            nx, ny = pt(V["N"])
            puncte.append((nx, ny, 1.0))
            dirs = [math.degrees(math.atan2((V[f"T{k}"] - V["N"]).real, (V[f"T{k}"] - V["N"]).imag)) for k in range(3)]
            for (k, a, b, _) in coils:
                if "N" in (a, b):
                    w = (V[b] - V[a]) if a == "N" else (V[a] - V[b])
                    dirs.append(math.degrees(math.atan2(w.real, w.imag)))
            best = max(range(0, 360, 10), key=lambda t: min(abs((t - d + 180) % 360 - 180) for d in dirs))
            P.T(f"{pref}N", nx + 2.3 * math.sin(math.radians(best)),
                ny - 2.3 * math.cos(math.radians(best)) - 0.65, 1.3, anc="centru")
    from shapely.geometry import LineString, Point
    G = [LineString(l).buffer(0.15, cap_style=2, join_style=2) for l in lin]
    G += [LineString(l).buffer(0.25, cap_style=1, join_style=1) for l in groase]
    G += [Point(x, y).buffer(d / 2, 24) for x, y, d in puncte]
    G += [Point(x, y).buffer(d / 2, 24).difference(Point(x, y).buffer(d / 2 - 0.3, 24)) for x, y, d in inele]
    P.geom(shapely.union_all(G))


# ---------------------------------------------------------------- date si calcule
def num(s, implicit=None):
    try:
        return float(str(s).replace(",", ".").strip())
    except Exception:
        return implicit


def fmt(x, nd=None):
    if x is None:
        return "-"
    if nd is None:
        nd = 0 if abs(x) >= 100 else (1 if abs(x) >= 10 else 2)
    return f"{x:.{nd}f}".replace(".", ",")


DATE_TRAFO = dict(tip="TTU-NL 630/20", serie="45128", an="2026", Sn="630", f="50", U1="20000", U2="400",
                  prize_n="2", prize_pas="2,5", grupa="Dyn11", ucc="6,0", racire="ONAN", masa="1850",
                  masa_ulei="380", lichid="Ulei mineral", incalzire="60/65 K", izol_IT="auto", izol_JT="auto",
                  P0="0,90", Pk="6,50")

DATE_MOTOR = dict(tip="AT 160M-4", serie="26-001234", an="2026", masa="98", montaj="IM B3", ip="IP55",
                  izolatie="F (dT B)", serviciu="S1", racire="IC 411", P="11", UD="400", UY="690", f="50",
                  n="1460", cosfi="0,84", eta="91,4", ie="IE3", rul_de="6309-2Z C3", rul_nde="6209-2Z C3",
                  tamb="-20 ... +40 °C", alt="max. 1000 m", sens="reversibil")

SN_STANDARD = [25, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600,
               2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000, 20000, 25000, 31500, 40000]
# IEC 60076-3: Um [kV] -> (LI, AC) [kV]
NIVEL_IZOL = [(1.1, None, 3), (3.6, 40, 10), (7.2, 60, 20), (12, 75, 28), (17.5, 95, 38), (24, 125, 50),
              (36, 170, 70), (52, 250, 95), (72.5, 325, 140), (123, 550, 230)]
# IEC 60076-5: ucc minim [%] in functie de Sn [kVA]
UCC_MIN = [(630, 4.0), (1250, 5.0), (2500, 6.0), (6300, 7.0), (25000, 8.0), (1e9, 10.0)]
# IEC 60034-30-1, 4 poli 50 Hz: P [kW] -> (IE2, IE3) randament minim [%]
IE_4P = [(0.75, 79.6, 82.5), (1.1, 81.4, 84.1), (1.5, 82.8, 85.3), (2.2, 84.3, 86.7), (3, 85.5, 87.7),
         (4, 86.6, 88.6), (5.5, 87.7, 89.6), (7.5, 88.7, 90.4), (11, 89.8, 91.4), (15, 90.6, 92.1),
         (18.5, 91.2, 92.6), (22, 91.6, 93.0), (30, 92.3, 93.6), (37, 92.7, 93.9), (45, 93.1, 94.2),
         (55, 93.5, 94.6), (75, 94.0, 95.0), (90, 94.2, 95.2), (110, 94.5, 95.4), (132, 94.7, 95.6),
         (160, 94.9, 95.8), (200, 95.1, 96.0), (1000, 95.1, 96.0)]


def nivel_izolatie(U):
    """U [V] -> text nivel de izolatie (IEC 60076-3) pentru Um imediat superior"""
    for um, li, ac in NIVEL_IZOL:
        if U / 1000 <= um + 1e-9:
            return (f"LI{li} AC{ac} kV" if li else f"AC {ac} kV"), um
    return "-", None


def calc_trafo(D):
    """-> (rezultate dict, lista (nivel, mesaj)) ; nivel = 'ok' / 'atentie' / 'eroare'"""
    msg = []
    R = {}
    Sn, U1, U2 = num(D["Sn"]), num(D["U1"]), num(D["U2"])
    n, pas = int(num(D["prize_n"], 0) or 0), num(D["prize_pas"], 0) or 0
    for k, v, lab in (("Sn", Sn, "Puterea Sn"), ("U1", U1, "Tensiunea IT"), ("U2", U2, "Tensiunea JT")):
        if not v or v <= 0:
            msg.append(("eroare", f"{lab} lipseste sau nu e numar"))
    g, motiv = rezolva_grupa(D["grupa"])
    R["grupa"] = g
    if not g:
        msg.append(("eroare", f"Grupa {D['grupa']}: {motiv}"))
    else:
        msg.append(("ok", f"Grupa {g['nume']}: defazaj JT fata de IT = {g['c'] * 30} grade"))
    if msg and any(m[0] == "eroare" for m in msg):
        return R, msg
    I1, I2 = Sn * 1000 / (math.sqrt(3) * U1), Sn * 1000 / (math.sqrt(3) * U2)
    R.update(I1=I1, I2=I2)
    msg.append(("ok", f"I1n = Sn/(√3·U1n) = {fmt(I1)} A ;  I2n = {fmt(I2)} A"))
    prize = []
    for i in range(n, -n - 1, -1):
        u = U1 * (1 + i * pas / 100)
        prize.append((n - i + 1, u, Sn * 1000 / (math.sqrt(3) * u)))
    R["prize"] = prize
    if Sn not in SN_STANDARD:
        msg.append(("atentie", f"Sn = {fmt(Sn)} kVA nu este din seria standard R10 (... 400, 500, 630, 800, 1000 ...)"))
    if U1 <= U2:
        msg.append(("eroare", "Tensiunea IT trebuie sa fie mai mare decat tensiunea JT"))
    ucc = num(D["ucc"])
    if ucc is None:
        msg.append(("eroare", "ucc lipseste"))
    else:
        umin = next(u for s, u in UCC_MIN if Sn <= s)
        if ucc < umin:
            msg.append(("atentie", f"ucc = {fmt(ucc, 1)} % < minimul IEC 60076-5 pentru {fmt(Sn)} kVA ({fmt(umin, 1)} %)"))
        elif ucc > 20:
            msg.append(("atentie", f"ucc = {fmt(ucc, 1)} % neobisnuit de mare"))
        else:
            msg.append(("ok", f"ucc = {fmt(ucc, 1)} %  (minim IEC 60076-5: {fmt(umin, 1)} %)"))
        if ucc:
            R["Ik"] = I2 * 100 / ucc
            msg.append(("ok", f"Curent de scurtcircuit JT (retea infinita) = {fmt(I2 * 100 / ucc / 1000, 1)} kA"))
    m, mu = num(D["masa"]), num(D["masa_ulei"])
    if m and mu and mu >= m:
        msg.append(("eroare", "Masa uleiului nu poate fi mai mare decat masa totala"))
    if not re.match(r"^(ON|OF|OD|KN|KF|KD|LN|LF|LD|AN|AF|GN|GF)?(AN|AF|WF)$", D["racire"].strip().upper()):
        msg.append(("atentie", f"Cod racire '{D['racire']}' necunoscut (ex.: ONAN, ONAF, OFAF, KNAN, AN)"))
    umax = max(p[1] for p in prize)
    for k, U, lab in (("izol_IT", umax, "IT"), ("izol_JT", U2, "JT")):
        t, um = nivel_izolatie(U)
        R[k] = t if D[k].strip().lower() in ("", "auto") else D[k].strip()
        if D[k].strip().lower() not in ("", "auto") and D[k].replace(" ", "") != t.replace(" ", ""):
            msg.append(("atentie", f"Izolatie {lab}: '{D[k]}' difera de IEC 60076-3 pentru Um = {str(um).replace(".", ",")} kV ({t})"))
        else:
            msg.append(("ok", f"Izolatie {lab}: Um = {str(um).replace(".", ",")} kV -> {t}"))
    P0, Pk = num(D["P0"]), num(D["Pk"])
    if P0 and Pk:
        if P0 >= Pk:
            msg.append(("atentie", "De obicei P0 (gol) < Pk (scurtcircuit)"))
        r = Pk / Sn * 100
        if not 0.4 <= r <= 3.5:
            msg.append(("atentie", f"Pk = {fmt(r, 2)} % din Sn - valoare neobisnuita (tipic 0,6...2 %)"))
        eta = Sn / (Sn + P0 + Pk) * 100
        R["eta"] = eta
        msg.append(("ok", f"Randament la sarcina nominala, cosφ=1: {fmt(eta, 2)} %"))
    if g and g["LN"] and g["L"] == "Y" and g["H"] == "Y":
        msg.append(("atentie", "Yyn: neutrul JT se poate incarca doar ~10 % (pentru sarcini dezechilibrate: Dyn sau Yzn)"))
    return R, msg


def calc_motor(D):
    msg = []
    R = {}
    P, UD, UY, f, n = num(D["P"]), num(D["UD"]), num(D["UY"]), num(D["f"]), num(D["n"])
    cf, eta = num(D["cosfi"]), num(D["eta"])
    for v, lab in ((P, "P"), (UD, "U Δ"), (f, "f"), (n, "n"), (cf, "cos φ"), (eta, "η")):
        if not v or v <= 0:
            msg.append(("eroare", f"{lab} lipseste sau nu e numar"))
    if msg:
        return R, msg
    den = math.sqrt(3) * cf * eta / 100
    R["ID"] = P * 1000 / (UD * den)
    msg.append(("ok", f"I Δ = P/(√3·U·cosφ·η) = {fmt(R['ID'])} A"))
    if UY:
        R["IY"] = P * 1000 / (UY * den)
        msg.append(("ok", f"I Y = {fmt(R['IY'])} A"))
        if abs(UY / UD - math.sqrt(3)) > 0.03:
            msg.append(("atentie", f"U Y / U Δ = {fmt(UY / UD, 3)} (trebuie √3 = 1,732: ex. 230/400, 400/690)"))
    pp = int(60 * f / n)
    if pp < 1:
        msg.append(("eroare", "Turatia este mai mare decat turatia de sincronism pentru 2 poli"))
    else:
        ns = 60 * f / pp
        s = (ns - n) / ns * 100
        R.update(poli=2 * pp, ns=ns, s=s)
        lvl = "ok" if 0.3 <= s <= 8 else "atentie"
        msg.append((lvl, f"{2 * pp} poli, n sincron = {fmt(ns, 0)} rot/min, alunecare = {fmt(s, 1)} %"))
        Mn = P * 1000 / (2 * math.pi * n / 60)
        R["Mn"] = Mn
        msg.append(("ok", f"Cuplu nominal Mn = {fmt(Mn, 1)} Nm"))
    if not 0.5 <= cf <= 0.95:
        msg.append(("atentie", f"cos φ = {fmt(cf, 2)} in afara domeniului uzual 0,5...0,95"))
    if not 50 <= eta <= 98:
        msg.append(("atentie", f"η = {fmt(eta, 1)} % in afara domeniului uzual"))
    ie = D["ie"].strip().upper()
    if R.get("poli") == 4 and abs(f - 50) < 1 and ie in ("IE2", "IE3") and 0.75 <= P <= 1000:
        row = next(r for r in IE_4P if P <= r[0] + 1e-9)
        emin = row[1] if ie == "IE2" else row[2]
        if eta + 1e-9 < emin:
            msg.append(("atentie", f"η = {fmt(eta, 1)} % sub minimul {ie} (IEC 60034-30-1, 4 poli, {fmt(row[0])} kW): {fmt(emin, 1)} %"))
        else:
            msg.append(("ok", f"Clasa {ie}: η = {fmt(eta, 1)} % >= {fmt(emin, 1)} % (IEC 60034-30-1)"))
    Pa = P / (eta / 100)
    msg.append(("ok", f"Putere absorbita = {fmt(Pa, 2)} kW"))
    return R, msg


# ---------------------------------------------------------------- sabloane
def sablon_motor(doc, D=None):
    D = dict(DATE_MOTOR, **(D or {}))
    R, _ = calc_motor(D)
    P = _Plan(doc, 145.0, 110.0)
    y0 = P.cadru("3~ MOTOR ASINCRON TRIFAZAT", "IEC 60034-1")
    y = P.grila(5, y0, [
        (10, [(45, "Tip", D["tip"]), (35, "Nr. serie", D["serie"]), (20, "An fabr.", D["an"]),
              (35, "Masa", f"{D['masa']} kg")]),
        (10, [(27, "Montaj", D["montaj"]), (27, "Protectie", D["ip"]), (27, "Clasa izolatie", D["izolatie"]),
              (27, "Serviciu", D["serviciu"]), (27, "Racire", D["racire"])]),
    ])
    rows = [["Δ", D["UD"], D["f"], D["P"], D["n"], fmt(R.get("ID")), D["cosfi"], D["eta"]]]
    if num(D["UY"]):
        rows.append(["Y", D["UY"], D["f"], D["P"], D["n"], fmt(R.get("IY")), D["cosfi"], D["eta"]])
    yb = P.tabel(5, y + 2, [(15, "Conexiune"), (18, "U [V]"), (13, "f [Hz]"), (17, "P [kW]"), (19, "n [1/min]"),
                            (17, "I [A]"), (16, "cos φ"), (20, "η [%]")], 6, rows, 9.5, 3.2)
    if len(rows) == 1:
        yb += 9.5
    d = yb + 2 - 69          # deplasare zona de jos
    P.rect(5, 69 + d, 22, 15, gros=0.6, raza=1)
    P.T(D["ie"] or "-", 16, 70.8 + d, 6.0, True, anc="centru", wmax=19)
    P.T("IEC 60034-30-1", 16, 79.8 + d, 1.4, anc="centru")
    P.ce(7, 87 + d, 8)
    for i, t in enumerate((f"Rulment DE:  {D['rul_de']}", f"Rulment NDE:  {D['rul_nde']}",
                           f"T amb.:  {D['tamb']}", f"Altitudine:  {D['alt']}", f"Sens:  {D['sens']}")):
        P.T(t, 31, 70 + d + i * 5.4, 2.0, wmax=58)
    P.terminale(94, 75 + d, "D"); P.T(f"Δ  {D['UD']} V", 100.5, 92 + d, 2.4, True, anc="centru")
    if num(D["UY"]):
        P.terminale(120, 75 + d, "Y"); P.T(f"Y  {D['UY']} V", 126.5, 92 + d, 2.4, True, anc="centru")
    P.subsol()
    P.fin("motor", D)


def sablon_trafo(doc, D=None):
    D = dict(DATE_TRAFO, **(D or {}))
    R, _ = calc_trafo(D)
    P = _Plan(doc, 145.0, 110.0)
    y0 = P.cadru("TRANSFORMATOR TRIFAZAT", "IEC 60076-1")
    y = P.grila(5, y0, [
        (10, [(45, "Tip", D["tip"]), (30, "Nr. serie", D["serie"]), (20, "An fabr.", D["an"]),
              (40, "Putere nominala Sn", f"{D['Sn']} kVA")]),
        (10, [(20, "Frecventa", f"{D['f']} Hz"), (17, "Faze", "3"), (25, "Grupa conexiuni", D["grupa"]),
              (23, "Tensiune scc", f"{D['ucc']} %"), (25, "Racire", D["racire"]), (25, "Masa totala", f"{D['masa']} kg")]),
        (10, [(25, "Masa ulei", f"{D['masa_ulei']} kg"), (30, "Lichid izolant", D["lichid"]),
              (25, "Incalzire ulei/inf.", D["incalzire"]),
              (30, "Nivel izolatie IT", R.get("izol_IT", D["izol_IT"])),
              (25, "Nivel izolatie JT", R.get("izol_JT", D["izol_JT"]))]),
    ])
    y0 = y + 2.5
    U2 = D["U2"]; I2 = fmt(R.get("I2"))
    pr = R.get("prize") or [(1, num(D["U1"], 0), R.get("I1"))]
    rh = min(5.3, 27.0 / len(pr))
    yt = P.tabel(5, y0, [(13, "Priza"), (17, "U IT [V]"), (15, "I IT [A]"), (15, "U JT [V]"), (15, "I JT [A]")], 5.5,
                 [[str(i), fmt(u, 0), fmt(I), U2, I2] for i, u, I in pr], rh, min(2.4, rh * 0.48))
    if len(pr) > 1:
        P.T("Comutatorul de prize se actioneaza numai cu transformatorul deconectat.", 5, yt + 1.8, 1.55)
    if num(D["P0"]) and num(D["Pk"]):
        P.T(f"Pierderi:  P0 = {D['P0']} kW    Pk (75 °C) = {D['Pk']} kW", 5, yt + 5.6, 2.0)
    P.T(f"Grupa de conexiuni  {D['grupa']}", 113, y0 + 0.3, 2.0, True, anc="centru")
    if R.get("grupa"):
        desen_grupa(P, R["grupa"], 86, y0 + 2.5)
    else:
        P.T("grupa invalida", 113, y0 + 18, 2.4, True, anc="centru")
    P.subsol()
    P.fin("trafo", D)


SABLOANE = {"motor": sablon_motor, "trafo": sablon_trafo}


# ---------------------------------------------------------------- vectorizare
def vectorizeaza(img, prag=128, invers=False, pete=5, netezire=1.0, maxpx=700):
    """PIL image -> (contururi normalizate 0..1, aspect w/h)"""
    import potrace
    g = img.convert("L")
    w, h = g.size
    s = min(1.0, maxpx / max(w, h))
    if s < 1:
        g = g.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
    a = np.asarray(g)
    dark = a < prag
    if invers:
        dark = ~dark
    H, W = dark.shape
    plist = potrace.Bitmap(~dark).trace(turdsize=int(pete), alphamax=float(netezire),
                                         opticurve=True, opttolerance=0.2)
    cont = []
    for c in plist:
        cur = np.array([c.start_point.x, c.start_point.y])
        pts = [cur]
        for sg in c.segments:
            e = np.array([sg.end_point.x, sg.end_point.y])
            if sg.is_corner:
                pts += [np.array([sg.c.x, sg.c.y]), e]
            else:
                c1 = np.array([sg.c1.x, sg.c1.y]); c2 = np.array([sg.c2.x, sg.c2.y])
                for t in np.linspace(0, 1, 9)[1:]:
                    u = 1 - t
                    pts.append(u**3 * cur + 3 * u * u * t * c1 + 3 * u * t * t * c2 + t**3 * e)
            cur = e
        p = np.array(pts)
        # potrace (aceasta versiune) traseaza si un cadru pe marginea imaginii -> eliminat
        if (p[:, 0].min() <= 0.01 and p[:, 1].min() <= 0.01 and p[:, 0].max() >= W - 0.01
                and p[:, 1].max() >= H - 0.01 and not dark[0, 0]):
            continue
        cont.append((p / [W, H]).tolist())
    return cont, W / H


def import_dxf(path):
    import ezdxf
    from ezdxf import path as epath
    d = ezdxf.readfile(path)
    cont = []
    for e in d.modelspace():
        try:
            p = epath.make_path(e)
        except Exception:
            continue
        for sp in p.sub_paths():
            v = np.array([(q.x, q.y) for q in sp.flattening(0.02)])
            if len(v) >= 3:
                cont.append(v)
    if not cont:
        return [], 1.0
    allp = np.vstack(cont)
    x0, y0 = allp.min(0); x1, y1 = allp.max(0)
    W, H = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
    out = [np.column_stack([(c[:, 0] - x0) / W, (y1 - c[:, 1]) / H]).tolist() for c in cont]
    return out, W / H, W, H


# ---------------------------------------------------------------- dialog vectorizare
class DialogPoza(tk.Toplevel):
    def __init__(self, app, path):
        super().__init__(app.root)
        self.app, self.res = app, None
        self.title("Vectorizare poza - " + os.path.basename(path))
        self.img = Image.open(path)
        if self.img.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", self.img.size, "white")
            im = self.img.convert("RGBA")
            bg.paste(im, mask=im.split()[3])
            self.img = bg
        import cv2
        a = np.asarray(self.img.convert("L"))
        otsu, _ = cv2.threshold(a, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        self.v_prag = tk.IntVar(value=int(otsu)); self.v_inv = tk.BooleanVar(value=False)
        self.v_pete = tk.IntVar(value=5); self.v_net = tk.DoubleVar(value=1.0)
        self.v_px = tk.IntVar(value=700); self.v_lat = tk.DoubleVar(value=30.0)
        f = ttk.Frame(self); f.pack(side="left", fill="y", padx=6, pady=6)
        r = 0
        for lab, var, a_, b_, res_ in (("Prag alb/negru", self.v_prag, 0, 255, 1),
                                        ("Pete minime (px)", self.v_pete, 0, 200, 1),
                                        ("Netezire colturi", self.v_net, 0, 1.33, 0.01),
                                        ("Rezolutie max (px)", self.v_px, 150, 2000, 50)):
            ttk.Label(f, text=lab).grid(row=r, column=0, sticky="w"); r += 1
            tk.Scale(f, variable=var, from_=a_, to=b_, resolution=res_, orient="horizontal", length=220,
                     command=lambda *_: self.prev_bin()).grid(row=r, column=0); r += 1
        ttk.Checkbutton(f, text="Inverseaza (gravez zonele deschise)", variable=self.v_inv,
                        command=self.prev_bin).grid(row=r, column=0, sticky="w"); r += 1
        ttk.Label(f, text="Latime in eticheta (mm)").grid(row=r, column=0, sticky="w"); r += 1
        ttk.Entry(f, textvariable=self.v_lat, width=10).grid(row=r, column=0, sticky="w"); r += 1
        ttk.Button(f, text="Vectorizeaza (previzualizare)", command=self.trace).grid(row=r, column=0, sticky="ew", pady=4); r += 1
        ttk.Button(f, text="Insereaza in eticheta", command=self.ok).grid(row=r, column=0, sticky="ew"); r += 1
        self.info = ttk.Label(f, text="", wraplength=220); self.info.grid(row=r, column=0, sticky="w")
        self.cv = tk.Canvas(self, width=760, height=560, bg="white"); self.cv.pack(side="left", fill="both", expand=True)
        self.cont = None
        self.prev_bin()
        self.transient(app.root); self.grab_set()

    def _fit(self):
        w, h = self.img.size
        s = min(740 / w, 540 / h)
        return s, int(w * s), int(h * s)

    def prev_bin(self):
        s, W, H = self._fit()
        a = np.asarray(self.img.convert("L").resize((W, H)))
        b = a < self.v_prag.get()
        if self.v_inv.get():
            b = ~b
        im = Image.fromarray(np.where(b, 40, 235).astype(np.uint8))
        self._ph = ImageTk.PhotoImage(im)
        self.cv.delete("all"); self.cv.create_image(10, 10, anchor="nw", image=self._ph)
        self.cont = None

    def trace(self):
        self.config(cursor="watch"); self.update()
        try:
            self.cont, self.asp = vectorizeaza(self.img, self.v_prag.get(), self.v_inv.get(), self.v_pete.get(),
                                               self.v_net.get(), self.v_px.get())
        finally:
            self.config(cursor="")
        s, W, H = self._fit()
        g = evenodd([np.array(c) * [W, H] for c in self.cont])
        im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
        for p in sorted(polys_of(g), key=lambda p: -Polygon(p.exterior).area):
            dr.polygon([tuple(q) for q in p.exterior.coords], fill=(30, 30, 30))
            for i in p.interiors:
                dr.polygon([tuple(q) for q in i.coords], fill="white")
        self._ph = ImageTk.PhotoImage(im)
        self.cv.delete("all"); self.cv.create_image(10, 10, anchor="nw", image=self._ph)
        self.info.config(text=f"{len(self.cont)} contururi inchise")

    def ok(self):
        if self.cont is None:
            self.trace()
        if not self.cont:
            messagebox.showwarning(APP, "Nu a rezultat niciun contur.", parent=self); return
        w = float(self.v_lat.get())
        self.res = VectObj(contururi=self.cont, w=w, h=w / self.asp, sursa="poza")
        self.destroy()


# ---------------------------------------------------------------- dialog date + calcul
CAMPURI = {
    "trafo": [("tip", "Tip"), ("serie", "Nr. serie"), ("an", "An fabricatie"), ("Sn", "Putere Sn [kVA]"),
              ("f", "Frecventa [Hz]"), ("U1", "Tensiune IT  U1n [V]"), ("U2", "Tensiune JT  U2n [V]"),
              ("prize_n", "Prize: trepte +/- n (0 = fara)"), ("prize_pas", "Prize: pas [%]"),
              ("grupa", "Grupa de conexiuni"), ("ucc", "Tensiune scc  ucc [%]"), ("racire", "Racire"),
              ("masa", "Masa totala [kg]"), ("masa_ulei", "Masa ulei [kg]"), ("lichid", "Lichid izolant"),
              ("incalzire", "Incalzire ulei/infasurare"), ("izol_IT", "Nivel izolatie IT (auto)"),
              ("izol_JT", "Nivel izolatie JT (auto)"), ("P0", "Pierderi in gol P0 [kW]"),
              ("Pk", "Pierderi in scc Pk [kW]")],
    "motor": [("tip", "Tip"), ("serie", "Nr. serie"), ("an", "An fabricatie"), ("masa", "Masa [kg]"),
              ("P", "Putere P [kW]"), ("UD", "Tensiune \u0394 [V]"), ("UY", "Tensiune Y [V] (gol = fara)"),
              ("f", "Frecventa [Hz]"), ("n", "Turatie n [rot/min]"), ("cosfi", "cos \u03c6"), ("eta", "Randament \u03b7 [%]"),
              ("ie", "Clasa randament (IE2/IE3/IE4)"), ("montaj", "Montaj (IM)"), ("ip", "Grad protectie (IP)"),
              ("izolatie", "Clasa izolatie"), ("serviciu", "Serviciu"), ("racire", "Racire (IC)"),
              ("rul_de", "Rulment DE"), ("rul_nde", "Rulment NDE"), ("tamb", "Temperatura ambianta"),
              ("alt", "Altitudine"), ("sens", "Sens de rotatie")],
}


def randare_obiecte(objs, x0, y0, W, H, px):
    """obiecte -> imagine PIL (gravura inchisa pe fond deschis)"""
    z = px / W
    im = Image.new("RGB", (int(W * z), int(H * z)), (225, 228, 232))
    dr = ImageDraw.Draw(im)
    g = shapely.union_all([o.geom() for o in objs]) if objs else Polygon()
    T = lambda a: [((x - x0) * z, (y - y0) * z) for x, y in a]
    for p in sorted(polys_of(g), key=lambda p: -Polygon(p.exterior).area):
        dr.polygon(T(p.exterior.coords), fill=(25, 25, 35))
        for i in p.interiors:
            dr.polygon(T(i.coords), fill=(225, 228, 232))
    return im


class DialogDate(tk.Toplevel):
    def __init__(self, app, tip):
        super().__init__(app.root)
        self.app, self.tip = app, tip
        self.title("Date si calcul - " + ("transformator" if tip == "trafo" else "motor"))
        D = dict(DATE_TRAFO if tip == "trafo" else DATE_MOTOR)
        if app.doc.sablon == tip:
            D.update(app.doc.date)
        st = ttk.Frame(self); st.pack(side="left", fill="y", padx=6, pady=6)
        self.v = {}
        self.db = grupe_db() if tip == "trafo" else []
        for i, (k, lab) in enumerate(CAMPURI[tip]):
            ttk.Label(st, text=lab).grid(row=i, column=0, sticky="w", pady=1)
            v = tk.StringVar(value=str(D.get(k, "")))
            if k == "grupa":
                w = ttk.Combobox(st, textvariable=v, width=24,
                                 values=[f"{g}   -   {d}" for g, d in self.db])
                w.bind("<<ComboboxSelected>>", lambda e, v=v: (v.set(v.get().split()[0]), self.recalc()))
            else:
                w = ttk.Entry(st, textvariable=v, width=26)
            w.grid(row=i, column=1, sticky="w", pady=1)
            w.bind("<KeyRelease>", lambda e: self._later())
            self.v[k] = v
        b = ttk.Frame(st); b.grid(row=len(CAMPURI[tip]), column=0, columnspan=2, pady=8, sticky="w")
        ttk.Button(b, text="Aplica pe eticheta", command=self.aplica).pack(side="left", padx=2)
        ttk.Button(b, text="Inchide", command=self.destroy).pack(side="left", padx=2)
        dr = ttk.Frame(self); dr.pack(side="left", fill="both", expand=True, padx=6, pady=6)
        self.txt = tk.Text(dr, width=74, height=22, font=("Consolas", 9), wrap="word")
        self.txt.pack(fill="both", expand=True)
        for t, c in (("ok", "#106010"), ("atentie", "#b06000"), ("eroare", "#c00000"), ("cap", "#000080")):
            self.txt.tag_config(t, foreground=c)
        self.txt.tag_config("cap", font=("Consolas", 9, "bold"))
        self.cv = None
        if tip == "trafo":
            self.cv = tk.Canvas(dr, width=520, height=360, bg="#e1e4e8", highlightthickness=0)
            self.cv.pack(pady=(6, 0))
        self._job = None
        self.recalc()
        self.transient(app.root)

    def date(self):
        return {k: v.get().strip() for k, v in self.v.items()}

    def _later(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(300, self.recalc)

    def recalc(self):
        self._job = None
        D = self.date()
        R, msg = (calc_trafo if self.tip == "trafo" else calc_motor)(D)
        t = self.txt
        t.delete("1.0", "end")
        t.insert("end", "VERIFICARI SI CALCULE\n", "cap")
        for lvl, m in msg:
            t.insert("end", {"ok": "  OK   ", "atentie": "  ATENTIE ", "eroare": "  EROARE "}[lvl] + m + "\n", lvl)
        if self.tip == "trafo" and R.get("prize"):
            t.insert("end", "\nTABEL PRIZE (calculat)\n", "cap")
            t.insert("end", "  Priza    U IT [V]    I IT [A]    U JT [V]    I JT [A]\n")
            for i, u, I in R["prize"]:
                t.insert("end", f"  {i:>4}   {fmt(u, 0):>9}   {fmt(I):>9}   {D['U2']:>9}   {fmt(R['I2']):>9}\n")
            if R.get("grupa"):
                g = R["grupa"]
                desc = next((d for n, d in self.db if n == g["nume"]), "")
                t.insert("end", f"\nGRUPA {g['nume']}: IT {'stea' if g['H'] == 'Y' else 'triunghi' if g['H'] == 'D' else 'zigzag'}"
                                f"{' cu neutru' if g['HN'] else ''}, JT {'stea' if g['L'] == 'Y' else 'triunghi' if g['L'] == 'D' else 'zigzag'}"
                                f"{' cu neutru' if g['LN'] else ''}, ora {g['c']}\n  {desc}\n", "cap")
        if self.cv is not None:
            self.cv.delete("all")
            if R.get("grupa"):
                d = Doc(); P = _Plan(d, 145, 110)
                desen_grupa(P, R["grupa"], 6, 2)
                im = randare_obiecte(P.o, 0, 0, 58, 46, 520)
                self._ph = ImageTk.PhotoImage(im)
                self.cv.create_image(0, 0, anchor="nw", image=self._ph)
            else:
                self.cv.create_text(260, 180, text="Grupa invalida", fill="#c00000", font=("Segoe UI", 14, "bold"))

    def aplica(self):
        D = self.date()
        _, msg = (calc_trafo if self.tip == "trafo" else calc_motor)(D)
        err = [m for l, m in msg if l == "eroare"]
        if err and not messagebox.askyesno(APP, "Exista erori:\n- " + "\n- ".join(err) + "\n\nAplic totusi?", parent=self):
            return
        self.app.aplica_date(self.tip, D)


# ---------------------------------------------------------------- aplicatie
HANDLES = [(0, 0), (0.5, 0), (1, 0), (1, 0.5), (1, 1), (0.5, 1), (0, 1), (0, 0.5)]


class App:
    def __init__(self, root):
        self.root = root
        self.doc = Doc()
        self.sel = []
        self.tool = tk.StringVar(value="selectie")
        self.z = 8.0; self.ox = 40.0; self.oy = 40.0
        self.undo_st, self.redo_st = [], []
        self.fisier = None
        self.v_grila = tk.BooleanVar(value=True); self.v_pas = tk.DoubleVar(value=0.5)
        self.v_contur = tk.BooleanVar(value=False); self.v_invers = tk.BooleanVar(value=False)
        self.v_grosime = tk.DoubleVar(value=0.4)
        self.drag = None
        self._res_cache = (None, None)
        root.title(f"{APP} {VERSIUNE}")
        root.geometry("1400x860")
        self.build_ui()
        sablon_motor(self.doc)
        self.push_undo(first=True)
        root.after(50, self.zoom_fit)

    # ---------- UI
    def build_ui(self):
        m = tk.Menu(self.root); self.root.config(menu=m)
        f = tk.Menu(m, tearoff=0); m.add_cascade(label="Fisier", menu=f)
        f.add_command(label="Nou (gol)", command=self.nou)
        f.add_command(label="Sablon motor asincron", command=lambda: self.sablon(sablon_motor))
        f.add_command(label="Sablon transformator", command=lambda: self.sablon(sablon_trafo))
        f.add_command(label="Date + calcul eticheta...", command=self.date_calcul, accelerator="Ctrl+T")
        f.add_separator()
        f.add_command(label="Deschide proiect...", command=self.deschide, accelerator="Ctrl+O")
        f.add_command(label="Salveaza proiect", command=self.salveaza, accelerator="Ctrl+S")
        f.add_command(label="Salveaza ca...", command=lambda: self.salveaza(True))
        f.add_separator()
        f.add_command(label="Export pentru EzCad (DXF / PLT / SVG)...", command=self.export, accelerator="Ctrl+E")
        f.add_separator()
        f.add_command(label="Iesire", command=self.root.destroy)
        e = tk.Menu(m, tearoff=0); m.add_cascade(label="Editare", menu=e)
        e.add_command(label="Anuleaza", command=self.undo, accelerator="Ctrl+Z")
        e.add_command(label="Reface", command=self.redo, accelerator="Ctrl+Y")
        e.add_command(label="Duplica", command=self.duplica, accelerator="Ctrl+D")
        e.add_command(label="Sterge", command=self.sterge, accelerator="Del")
        e.add_command(label="Selecteaza tot", command=self.select_all, accelerator="Ctrl+A")
        e.add_separator()
        e.add_command(label="Dimensiune eticheta...", command=self.dim_eticheta)
        e.add_command(label="Adu in fata", command=lambda: self.ordine(1))
        e.add_command(label="Trimite in spate", command=lambda: self.ordine(-1))
        i = tk.Menu(m, tearoff=0); m.add_cascade(label="Import", menu=i)
        i.add_command(label="Poza (vectorizare)...", command=self.import_poza)
        i.add_command(label="DXF (logo, simboluri)...", command=self.import_dxf)
        a = tk.Menu(m, tearoff=0); m.add_cascade(label="Aliniere", menu=a)
        for lab, k in (("Centreaza orizontal pe eticheta", "ch"), ("Centreaza vertical pe eticheta", "cv"),
                       ("Aliniaza la stanga", "l"), ("Aliniaza la dreapta", "r"), ("Aliniaza sus", "t"),
                       ("Aliniaza jos", "b"), ("Aliniaza centrele pe orizontala", "mh")):
            a.add_command(label=lab, command=lambda k=k: self.aliniaza(k))

        tb = ttk.Frame(self.root); tb.pack(side="top", fill="x")
        for lab, t in (("Selectie", "selectie"), ("Text", "text"), ("Dreptunghi", "dreptunghi"),
                       ("Rama", "rama"), ("Elipsa", "elipsa"), ("Gaura", "gaura"), ("Linie", "linie")):
            ttk.Radiobutton(tb, text=lab, value=t, variable=self.tool, style="Toolbutton").pack(side="left", padx=1, pady=2)
        ttk.Separator(tb, orient="vertical").pack(side="left", fill="y", padx=6)
        ttk.Label(tb, text="Grosime linie/rama (mm)").pack(side="left")
        ttk.Entry(tb, textvariable=self.v_grosime, width=5).pack(side="left", padx=3)
        ttk.Button(tb, text="Poza...", command=self.import_poza).pack(side="left", padx=2)
        ttk.Button(tb, text="DXF...", command=self.import_dxf).pack(side="left", padx=2)
        ttk.Separator(tb, orient="vertical").pack(side="left", fill="y", padx=6)
        ttk.Checkbutton(tb, text="Grila", variable=self.v_grila, command=self.redraw).pack(side="left")
        ttk.Entry(tb, textvariable=self.v_pas, width=4).pack(side="left")
        ttk.Checkbutton(tb, text="Doar contururi", variable=self.v_contur, command=self.redraw).pack(side="left", padx=6)
        ttk.Checkbutton(tb, text="Negativ (gravez fondul)", variable=self.v_invers, command=self.changed).pack(side="left")
        ttk.Button(tb, text="Incadreaza", command=self.zoom_fit).pack(side="left", padx=6)
        ttk.Button(tb, text="EXPORT EzCad", command=self.export).pack(side="right", padx=6)
        ttk.Button(tb, text="DATE + CALCUL", command=self.date_calcul).pack(side="right", padx=2)

        body = ttk.Frame(self.root); body.pack(fill="both", expand=True)
        self.cv = tk.Canvas(body, bg="#5a6068", highlightthickness=0, cursor="crosshair")
        self.cv.pack(side="left", fill="both", expand=True)
        self.pan = ttk.Frame(body, width=290); self.pan.pack(side="right", fill="y"); self.pan.pack_propagate(False)
        self.status = ttk.Label(self.root, text="", anchor="w"); self.status.pack(side="bottom", fill="x")

        c = self.cv
        c.bind("<Configure>", lambda e: self.redraw())
        c.bind("<ButtonPress-1>", self.on_down); c.bind("<B1-Motion>", self.on_move)
        c.bind("<ButtonRelease-1>", self.on_up); c.bind("<Double-Button-1>", self.on_double)
        c.bind("<Motion>", self.on_hover)
        c.bind("<MouseWheel>", self.on_wheel)
        for b in ("<ButtonPress-2>", "<ButtonPress-3>"):
            c.bind(b, lambda e: setattr(self, "_pan", (e.x, e.y, self.ox, self.oy)))
        for b in ("<B2-Motion>", "<B3-Motion>"):
            c.bind(b, self.on_pan)
        r = self.root
        r.bind("<Control-z>", lambda e: self.undo()); r.bind("<Control-y>", lambda e: self.redo())
        r.bind("<Control-d>", lambda e: self.duplica()); r.bind("<Control-a>", lambda e: self.select_all())
        r.bind("<Control-s>", lambda e: self.salveaza()); r.bind("<Control-o>", lambda e: self.deschide())
        r.bind("<Control-e>", lambda e: self.export())
        r.bind("<Control-t>", lambda e: self.date_calcul())
        r.bind("<Delete>", lambda e: self.sterge() if self._canvas_focus() else None)
        r.bind("<Escape>", lambda e: (self.tool.set("selectie"), self.set_sel([])))
        for k, d in (("Left", (-1, 0)), ("Right", (1, 0)), ("Up", (0, -1)), ("Down", (0, 1))):
            r.bind(f"<{k}>", lambda e, d=d: self.nudge(d, 0.1))
            r.bind(f"<Shift-{k}>", lambda e, d=d: self.nudge(d, 1.0))
        self.build_panel()

    def _canvas_focus(self):
        w = self.root.focus_get()
        return not isinstance(w, (tk.Entry, ttk.Entry, ttk.Combobox, tk.Text))

    # ---------- panou proprietati
    def build_panel(self):
        for w in self.pan.winfo_children():
            w.destroy()
        p = self.pan
        self.pv = {}
        ttk.Label(p, text="PROPRIETATI", font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=6, pady=(6, 2))
        if len(self.sel) != 1:
            t = (f"{len(self.sel)} obiecte selectate.\nSageti = deplasare 0,1 mm (Shift: 1 mm)."
                 if self.sel else
                 "Eticheta %.1f x %.1f mm, raza %.1f\n\n"
                 "Click = selectie, tras = mutare\nManere colturi = scalare (Shift = libera)\n"
                 "Manere laterale = intindere\nDublu-click pe text = editare\nRotita = zoom, "
                 "click dreapta tras = pan\nCtrl+D duplica, Del sterge, Ctrl+Z anuleaza" % (self.doc.W, self.doc.H, self.doc.R))
            ttk.Label(p, text=t, justify="left", wraplength=270).pack(anchor="w", padx=6)
            if self.sel:
                self._op_row(p)
            return
        o = self.sel[0]
        fr = ttk.Frame(p); fr.pack(fill="x", padx=6)

        def row(lab, key, val, w=12):
            r = len(fr.grid_slaves(column=0))
            ttk.Label(fr, text=lab).grid(row=r, column=0, sticky="w", pady=1)
            v = tk.StringVar(value=val)
            en = ttk.Entry(fr, textvariable=v, width=w); en.grid(row=r, column=1, sticky="ew", pady=1)
            en.bind("<Return>", lambda e: self.aplica()); en.bind("<FocusOut>", lambda e: self.aplica())
            self.pv[key] = v
            return en

        ttk.Label(fr, text="Tip: " + o.tip).grid(row=0, column=0, columnspan=2, sticky="w")
        if isinstance(o, TextObj):
            row("Text", "text", o.text, 26)
            r = len(fr.grid_slaves(column=0))
            ttk.Label(fr, text="Font").grid(row=r, column=0, sticky="w")
            v = tk.StringVar(value=o.font)
            cb = ttk.Combobox(fr, textvariable=v, values=sorted(_fonts), width=24)
            cb.grid(row=r, column=1, sticky="ew"); cb.bind("<<ComboboxSelected>>", lambda e: self.aplica())
            cb.bind("<Return>", lambda e: self.aplica())
            self.pv["font"] = v
            row("Inaltime litera (mm)", "cap", f"{o.cap_mm():.2f}")
            row("Latime relativa", "lat", f"{o.latime_rel():.3f}")
            r = len(fr.grid_slaves(column=0))
            ttk.Label(fr, text="Ancora la editare").grid(row=r, column=0, sticky="w")
            v = tk.StringVar(value=o.ancora)
            cb = ttk.Combobox(fr, textvariable=v, values=["stanga", "centru", "dreapta"], width=10, state="readonly")
            cb.grid(row=r, column=1, sticky="w"); cb.bind("<<ComboboxSelected>>", lambda e: self.aplica())
            self.pv["ancora"] = v
        row("X (mm)", "x", f"{o.x:.2f}")
        row("Y (mm)", "y", f"{o.y:.2f}")
        row("Latime (mm)", "w", f"{o.w:.2f}")
        row("Inaltime (mm)", "h", f"{o.h:.2f}")
        row("Rotatie (grade)", "rot", f"{o.rot:g}")
        if isinstance(o, (RectObj, EllipseObj)):
            row("Grosime contur (0=plin)", "grosime", f"{o.grosime:g}")
        if isinstance(o, RectObj):
            row("Raza colturi", "raza", f"{o.raza:g}")
        fr.columnconfigure(1, weight=1)
        self._op_row(p)
        ttk.Button(p, text="Aplica", command=self.aplica).pack(anchor="w", padx=6, pady=6)

    def _op_row(self, p):
        f = ttk.Frame(p); f.pack(fill="x", padx=6, pady=4)
        ttk.Label(f, text="Operatie:").pack(side="left")
        v = tk.StringVar(value=self.sel[0].op)
        for t in ("adauga", "scade"):
            ttk.Radiobutton(f, text=t, value=t, variable=v,
                            command=lambda: self._set_op(v.get())).pack(side="left")
        ttk.Label(p, text="'scade' = decupeaza din ce e sub el\n(ex. text alb pe fond hasurat, gauri)",
                  foreground="#555").pack(anchor="w", padx=6)

    def _set_op(self, op):
        for o in self.sel:
            o.op = op
        self.changed()

    def aplica(self):
        if len(self.sel) != 1:
            return
        o = self.sel[0]
        try:
            g = lambda k: float(self.pv[k].get().replace(",", "."))
            before = o._key()
            if isinstance(o, TextObj):
                nt, nf = self.pv["text"].get(), self.pv["font"].get()
                if nf not in _fonts:
                    nf = o.font
                if nt != o.text or nf != o.font:
                    o.set_text(nt, nf)
                    self.pv["w"].set(f"{o.w:.2f}"); self.pv["x"].set(f"{o.x:.2f}")
                o.ancora = self.pv["ancora"].get()
            o.x, o.y, o.rot = g("x"), g("y"), g("rot")
            nw, nh = g("w"), g("h")
            if nw > 0 and nh > 0:
                o.w, o.h = nw, nh
            if isinstance(o, TextObj):
                if abs(g("cap") - o.cap_mm()) > 1e-3:
                    s = g("cap") / o.cap_mm(); o.w *= s; o.h *= s
                if abs(g("lat") - o.latime_rel()) > 1e-4 and g("lat") > 0:
                    o.w *= g("lat") / o.latime_rel()
            if "grosime" in self.pv:
                o.grosime = max(0.0, g("grosime"))
            if "raza" in self.pv:
                o.raza = max(0.0, g("raza"))
        except (ValueError, KeyError) as ex:
            self.status.config(text=f"Valoare invalida: {ex}")
            return
        if o._key() != before:
            self.changed()
            self.build_panel()

    # ---------- undo
    def push_undo(self, first=False):
        s = json.dumps(self.doc.to_dict())
        if self.undo_st and self.undo_st[-1] == s:
            return
        self.undo_st.append(s)
        self.undo_st = self.undo_st[-200:]
        if not first:
            self.redo_st.clear()

    def _restore(self, s):
        ids = [self.doc.objs.index(o) for o in self.sel if o in self.doc.objs]
        self.doc.load(json.loads(s))
        self.sel = [self.doc.objs[i] for i in ids if i < len(self.doc.objs)]
        self._res_cache = (None, None)
        self.build_panel(); self.redraw()

    def undo(self):
        if len(self.undo_st) > 1:
            self.redo_st.append(self.undo_st.pop()); self._restore(self.undo_st[-1])

    def redo(self):
        if self.redo_st:
            s = self.redo_st.pop(); self.undo_st.append(s); self._restore(s)

    def changed(self):
        self.push_undo()
        self.redraw()

    # ---------- vedere
    def w2s(self, x, y):
        return self.ox + x * self.z, self.oy + y * self.z

    def s2w(self, sx, sy):
        return (sx - self.ox) / self.z, (sy - self.oy) / self.z

    def zoom_fit(self):
        W, H = max(self.cv.winfo_width(), 200), max(self.cv.winfo_height(), 200)
        self.z = min((W - 80) / self.doc.W, (H - 80) / self.doc.H)
        self.ox = (W - self.doc.W * self.z) / 2; self.oy = (H - self.doc.H * self.z) / 2
        self.redraw()

    def on_wheel(self, e):
        f = 1.2 if e.delta > 0 else 1 / 1.2
        x, y = self.s2w(e.x, e.y)
        self.z = min(200, max(0.5, self.z * f))
        self.ox = e.x - x * self.z; self.oy = e.y - y * self.z
        self.redraw()

    def on_pan(self, e):
        x0, y0, ox, oy = self._pan
        self.ox = ox + e.x - x0; self.oy = oy + e.y - y0
        self.redraw()

    def rezultat(self):
        k = (json.dumps(self.doc.to_dict(), default=str), self.v_invers.get())
        if self._res_cache[0] != k:
            self._res_cache = (k, self.doc.rezultat(self.v_invers.get()))
        return self._res_cache[1]

    def redraw(self):
        c = self.cv
        W, H = c.winfo_width(), c.winfo_height()
        if W < 10:
            return
        c.delete("all")
        im = Image.new("RGB", (W, H), (90, 96, 104))
        dr = ImageDraw.Draw(im)
        T = lambda a: [(self.ox + x * self.z, self.oy + y * self.z) for x, y in a]
        dr.polygon(T(rrect(0, 0, self.doc.W, self.doc.H, self.doc.R)), fill=(214, 218, 222), outline=(250, 250, 250))
        if self.v_grila.get():
            try:
                p = float(self.v_pas.get())
            except Exception:
                p = 0.5
            st = p
            while st * self.z < 8:
                st *= 2
            maj = 10.0
            x = 0.0
            while x <= self.doc.W + 1e-9:
                X = self.ox + x * self.z
                dr.line([(X, self.oy), (X, self.oy + self.doc.H * self.z)],
                        fill=(185, 190, 196) if abs(x / maj - round(x / maj)) < 1e-6 else (203, 207, 211))
                x += st
            y = 0.0
            while y <= self.doc.H + 1e-9:
                Y = self.oy + y * self.z
                dr.line([(self.ox, Y), (self.ox + self.doc.W * self.z, Y)],
                        fill=(185, 190, 196) if abs(y / maj - round(y / maj)) < 1e-6 else (203, 207, 211))
                y += st
        g = self.rezultat()
        ink, bg = (25, 25, 35), (214, 218, 222)
        if self.v_contur.get():
            for p in polys_of(g):
                dr.line(T(p.exterior.coords), fill=(0, 0, 160), width=1)
                for i in p.interiors:
                    dr.line(T(i.coords), fill=(0, 120, 0), width=1)
        else:
            for p in sorted(polys_of(g), key=lambda p: -Polygon(p.exterior).area):
                dr.polygon(T(p.exterior.coords), fill=ink)
                for i in p.interiors:
                    dr.polygon(T(i.coords), fill=bg)
        self._ph = ImageTk.PhotoImage(im)
        c.create_image(0, 0, anchor="nw", image=self._ph)
        # obiecte "scade" -> contur punctat
        for o in self.doc.objs:
            if o.op == "scade" and o not in self.sel:
                for p in polys_of(o.geom()):
                    c.create_line(*sum(T(p.exterior.coords), ()), fill="#c06000", dash=(2, 2))
        for o in self.sel:
            pts = [self.w2s(*o.to_world(u * o.w, v * o.h)) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1), (0, 0))]
            c.create_line(*sum(pts, ()), fill="#0070ff", dash=(4, 2))
        if len(self.sel) == 1:
            o = self.sel[0]
            for u, v in HANDLES:
                X, Y = self.w2s(*o.to_world(u * o.w, v * o.h))
                c.create_rectangle(X - 4, Y - 4, X + 4, Y + 4, fill="white", outline="#0070ff")
            X, Y = self.w2s(*o.to_world(o.w / 2, -18 / self.z))
            c.create_oval(X - 4, Y - 4, X + 4, Y + 4, fill="#ffd040", outline="#0070ff")
        if self.drag and self.drag[0] in ("band", "new"):
            x0, y0 = self.w2s(*self.drag[1]); x1, y1 = self.w2s(*self.drag[2])
            c.create_rectangle(x0, y0, x1, y1, outline="#ffff00", dash=(3, 3))
        self.status.config(text=f"Eticheta {self.doc.W:g} x {self.doc.H:g} mm | {len(self.doc.objs)} obiecte | "
                                f"{len(inele(g, 0))} contururi inchise pentru hasura | zoom {self.z:.1f} px/mm"
                                + (f" | fisier: {os.path.basename(self.fisier)}" if self.fisier else ""))

    # ---------- mouse
    def snap(self, v):
        if not self.v_grila.get():
            return v
        try:
            p = float(self.v_pas.get())
        except Exception:
            return v
        return round(v / p) * p if p > 0 else v

    def handle_at(self, sx, sy):
        if len(self.sel) != 1:
            return None
        o = self.sel[0]
        X, Y = self.w2s(*o.to_world(o.w / 2, -18 / self.z))
        if abs(sx - X) <= 6 and abs(sy - Y) <= 6:
            return "rot"
        for i, (u, v) in enumerate(HANDLES):
            X, Y = self.w2s(*o.to_world(u * o.w, v * o.h))
            if abs(sx - X) <= 6 and abs(sy - Y) <= 6:
                return i
        return None

    def obj_at(self, x, y):
        tol = 3 / self.z
        for o in reversed(self.doc.objs):
            if o.hit(x, y, tol):
                return o
        return None

    def set_sel(self, s):
        self.sel = s
        self.build_panel(); self.redraw()

    def on_hover(self, e):
        h = self.handle_at(e.x, e.y)
        cur = "crosshair"
        if h == "rot":
            cur = "exchange"
        elif h is not None:
            cur = "sizing"
        elif self.tool.get() == "selectie" and self.obj_at(*self.s2w(e.x, e.y)):
            cur = "fleur"
        self.cv.config(cursor=cur)

    def on_down(self, e):
        self.cv.focus_set()
        x, y = self.s2w(e.x, e.y)
        t = self.tool.get()
        if t == "text":
            s = simpledialog.askstring(APP, "Text:", parent=self.root)
            if s:
                o = TextObj(text=s, x=self.snap(x), y=self.snap(y), cap=3.0)
                self.doc.objs.append(o); self.set_sel([o]); self.changed()
            self.tool.set("selectie")
            return
        if t != "selectie":
            self.drag = ("new", (self.snap(x), self.snap(y)), (self.snap(x), self.snap(y)))
            return
        h = self.handle_at(e.x, e.y)
        if h is not None:
            o = self.sel[0]
            self.drag = ("handle", h, o.to_dict(), (x, y))
            return
        o = self.obj_at(x, y)
        shift = e.state & 1
        if o:
            if shift:
                self.set_sel([q for q in self.sel if q is not o] if o in self.sel else self.sel + [o])
            elif o not in self.sel:
                self.set_sel([o])
            self.drag = ("move", (x, y), [(q, q.x, q.y) for q in self.sel], False)
        else:
            if not shift:
                self.set_sel([])
            self.drag = ("band", (x, y), (x, y))

    def on_move(self, e):
        if not self.drag:
            return
        x, y = self.s2w(e.x, e.y)
        k = self.drag[0]
        if k in ("band", "new"):
            self.drag = (k, self.drag[1], (self.snap(x), self.snap(y)) if k == "new" else (x, y))
        elif k == "move":
            x0, y0 = self.drag[1]
            dx, dy = x - x0, y - y0
            if self.drag[2]:
                q0, qx, qy = self.drag[2][0]
                dx, dy = self.snap(qx + dx) - qx, self.snap(qy + dy) - qy
            for q, qx, qy in self.drag[2]:
                q.x, q.y = qx + dx, qy + dy
            self.drag = ("move", self.drag[1], self.drag[2], True)
        elif k == "handle":
            self.drag_handle(x, y, e.state & 1)
        self._schedule()

    def _schedule(self):
        if not getattr(self, "_pend", False):
            self._pend = True
            self.root.after(15, self._do_redraw)

    def _do_redraw(self):
        self._pend = False
        self.redraw()

    def drag_handle(self, x, y, shift):
        _, h, d0, (mx, my) = self.drag
        o = self.sel[0]
        for k in ("x", "y", "w", "h", "rot"):
            setattr(o, k, d0[k])
        if h == "rot":
            cx, cy = o.center()
            a = math.degrees(math.atan2(y - cy, x - cx)) + 90
            if not shift:
                a = round(a / 15) * 15
            o.rot = round(a % 360, 3)
            if o.rot > 180:
                o.rot -= 360
            return
        u, v = HANDLES[h]
        lx, ly = o.to_local(x, y)
        x0, x1, y0, y1 = 0.0, o.w, 0.0, o.h
        if u == 0: x0 = lx
        if u == 1: x1 = lx
        if v == 0: y0 = ly
        if v == 1: y1 = ly
        corner = u != 0.5 and v != 0.5
        if corner and (o.aspect != bool(shift)):
            sw, sh = (x1 - x0) / o.w, (y1 - y0) / o.h
            s = sw if abs(sw - 1) >= abs(sh - 1) else sh
            if u == 0: x0 = x1 - o.w * s
            else: x1 = x0 + o.w * s
            if v == 0: y0 = y1 - o.h * s
            else: y1 = y0 + o.h * s
        nw, nh = x1 - x0, y1 - y0
        if nw < 0.2 or nh < 0.2:
            return
        cx, cy = o.to_world((x0 + x1) / 2, (y0 + y1) / 2)
        o.w, o.h = nw, nh
        o.x, o.y = cx - nw / 2, cy - nh / 2

    def on_up(self, e):
        if not self.drag:
            return
        k = self.drag[0]
        if k == "band":
            (x0, y0), (x1, y1) = self.drag[1], self.drag[2]
            bx = sbox(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            s = [o for o in self.doc.objs if bx.contains(o.geom()) and not o.geom().is_empty]
            self.drag = None
            if s:
                self.set_sel(list(dict.fromkeys(self.sel + s)))
            else:
                self.redraw()
            return
        if k == "new":
            (x0, y0), (x1, y1) = self.drag[1], self.drag[2]
            self.drag = None
            self.creeaza(self.tool.get(), x0, y0, x1, y1)
            return
        moved = k != "move" or self.drag[3]
        self.drag = None
        if moved:
            self.changed(); self.build_panel()
        else:
            self.redraw()

    def creeaza(self, t, x0, y0, x1, y1):
        try:
            g = max(0.05, float(self.v_grosime.get()))
        except Exception:
            g = 0.4
        X0, X1, Y0, Y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        w, h = X1 - X0, Y1 - Y0
        o = None
        if t == "linie":
            if max(w, h) < 0.3:
                return
            if w >= h:
                o = RectObj(x=X0, y=y0 - g / 2, w=w, h=g)
            else:
                o = RectObj(x=x0 - g / 2, y=Y0, w=g, h=h)
        elif t == "gaura":
            d = max(w, h) if max(w, h) > 0.5 else 3.2
            o = EllipseObj(x=x0 - d / 2, y=y0 - d / 2, w=d, h=d, op="scade") if max(w, h) <= 0.5 else \
                EllipseObj(x=X0, y=Y0, w=d, h=d, op="scade")
        else:
            if w < 0.3 or h < 0.3:
                return
            if t == "dreptunghi":
                o = RectObj(x=X0, y=Y0, w=w, h=h)
            elif t == "rama":
                o = RectObj(x=X0, y=Y0, w=w, h=h, grosime=g)
            elif t == "elipsa":
                o = EllipseObj(x=X0, y=Y0, w=w, h=h)
        if o:
            self.doc.objs.append(o)
            self.tool.set("selectie")
            self.set_sel([o]); self.changed()

    def on_double(self, e):
        o = self.obj_at(*self.s2w(e.x, e.y))
        if isinstance(o, TextObj):
            s = simpledialog.askstring(APP, "Text:", initialvalue=o.text, parent=self.root)
            if s is not None and s != o.text:
                o.set_text(s); self.drag = None
                self.set_sel([o]); self.changed()

    # ---------- comenzi
    def nudge(self, d, step):
        if not self.sel or not self._canvas_focus():
            return
        for o in self.sel:
            o.x += d[0] * step; o.y += d[1] * step
        self.changed(); self.build_panel()

    def sterge(self):
        if self.sel:
            self.doc.objs = [o for o in self.doc.objs if o not in self.sel]
            self.sel = []; self.build_panel(); self.changed()

    def duplica(self):
        if not self.sel:
            return
        n = [obj_from_dict(o.to_dict()) for o in self.sel]
        for o in n:
            o.x += 2; o.y += 2
        self.doc.objs += n
        self.set_sel(n); self.changed()

    def select_all(self):
        if self._canvas_focus():
            self.set_sel(list(self.doc.objs))

    def ordine(self, d):
        for o in self.sel:
            self.doc.objs.remove(o)
            if d > 0:
                self.doc.objs.append(o)
            else:
                self.doc.objs.insert(0, o)
        self.changed()

    def aliniaza(self, k):
        if not self.sel:
            return
        bb = [o.geom().bounds for o in self.sel if not o.geom().is_empty]
        if not bb:
            return
        L = min(b[0] for b in bb); R = max(b[2] for b in bb); T_ = min(b[1] for b in bb); B = max(b[3] for b in bb)
        for o in self.sel:
            b = o.geom().bounds
            if k == "ch" and len(self.sel) >= 1:
                o.x += (self.doc.W - (R - L)) / 2 - L
            elif k == "cv":
                o.y += (self.doc.H - (B - T_)) / 2 - T_
            elif k == "l":
                o.x += L - b[0]
            elif k == "r":
                o.x += R - b[2]
            elif k == "t":
                o.y += T_ - b[1]
            elif k == "b":
                o.y += B - b[3]
            elif k == "mh":
                o.y += (T_ + B) / 2 - (b[1] + b[3]) / 2
        self.changed(); self.build_panel()

    def dim_eticheta(self):
        s = simpledialog.askstring(APP, "Latime x Inaltime x Raza colturi (mm):",
                                   initialvalue=f"{self.doc.W:g} x {self.doc.H:g} x {self.doc.R:g}", parent=self.root)
        if not s:
            return
        try:
            v = [float(q.replace(",", ".")) for q in s.lower().replace("*", "x").split("x")]
            self.doc.W, self.doc.H = v[0], v[1]
            self.doc.R = v[2] if len(v) > 2 else self.doc.R
        except Exception:
            messagebox.showerror(APP, "Format: 100 x 60 x 3"); return
        self.changed(); self.zoom_fit()

    def nou(self):
        self.doc = Doc(); self.sel = []; self.fisier = None
        self.changed(); self.build_panel(); self.zoom_fit()

    def date_calcul(self):
        tip = self.doc.sablon
        if tip not in SABLOANE:
            r = messagebox.askyesnocancel(APP, "Eticheta curenta nu provine dintr-un sablon.\n\n"
                                          "Da = creez eticheta de TRANSFORMATOR\nNu = creez eticheta de MOTOR")
            if r is None:
                return
            tip = "trafo" if r else "motor"
        DialogDate(self, tip)

    def aplica_date(self, tip, D):
        if self.doc.sablon != tip:
            self.doc = Doc()
        SABLOANE[tip](self.doc, D)
        self.sel = []
        self.changed(); self.build_panel(); self.zoom_fit()

    def sablon(self, fn):
        self.doc = Doc(); fn(self.doc); self.sel = []; self.fisier = None
        self.changed(); self.build_panel(); self.zoom_fit()

    def import_poza(self):
        p = filedialog.askopenfilename(title="Poza pentru vectorizare",
                                       filetypes=[("Imagini", "*.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff *.webp"), ("Toate", "*.*")])
        if not p:
            return
        d = DialogPoza(self, p)
        self.root.wait_window(d)
        if d.res:
            o = d.res
            o.x = (self.doc.W - o.w) / 2; o.y = (self.doc.H - o.h) / 2
            self.doc.objs.append(o); self.set_sel([o]); self.changed()

    def import_dxf(self):
        p = filedialog.askopenfilename(title="Import DXF", filetypes=[("DXF", "*.dxf")])
        if not p:
            return
        try:
            r = import_dxf(p)
        except Exception as ex:
            messagebox.showerror(APP, f"Nu pot citi DXF-ul:\n{ex}"); return
        if not r[0]:
            messagebox.showwarning(APP, "DXF-ul nu contine contururi utilizabile."); return
        cont, asp, W, H = r
        if W > self.doc.W or H > self.doc.H:
            s = min(self.doc.W * 0.5 / W, self.doc.H * 0.5 / H); W *= s; H *= s
        o = VectObj(contururi=cont, w=W, h=H, sursa=os.path.basename(p))
        o.x = (self.doc.W - o.w) / 2; o.y = (self.doc.H - o.h) / 2
        self.doc.objs.append(o); self.set_sel([o]); self.changed()

    def salveaza(self, ca=False):
        if ca or not self.fisier:
            p = filedialog.asksaveasfilename(defaultextension=".etl", filetypes=[("Proiect eticheta", "*.etl")])
            if not p:
                return
            self.fisier = p
        json.dump(self.doc.to_dict(), open(self.fisier, "w", encoding="utf-8"), ensure_ascii=False)
        self.redraw()

    def deschide(self):
        p = filedialog.askopenfilename(filetypes=[("Proiect eticheta", "*.etl")])
        if not p:
            return
        self.doc.load(json.load(open(p, encoding="utf-8")))
        self.fisier = p; self.sel = []
        self.undo_st.clear(); self.push_undo(first=True)
        self.build_panel(); self.zoom_fit()

    def export(self):
        d = tk.Toplevel(self.root); d.title("Export pentru EzCad"); d.transient(self.root)
        v_ct = tk.BooleanVar(value=False); v_cen = tk.BooleanVar(value=True); v_og = tk.BooleanVar(value=False)
        v_fmt = tk.StringVar(value=".dxf"); v_m = tk.StringVar(value="1.0")
        ttk.Label(d, text="Format").grid(row=0, column=0, sticky="w", padx=8, pady=4)
        f = ttk.Frame(d); f.grid(row=0, column=1, sticky="w")
        for t, v in (("DXF R12", ".dxf"), ("PLT (HPGL)", ".plt"), ("SVG", ".svg")):
            ttk.Radiobutton(f, text=t, value=v, variable=v_fmt).pack(side="left")
        ttk.Checkbutton(d, text="Centrat pe originea EzCad (0,0 = mijlocul etichetei)", variable=v_cen).grid(row=1, column=0, columnspan=2, sticky="w", padx=8)
        ttk.Checkbutton(d, text="Include conturul etichetei (strat separat, NU se hasureaza)", variable=v_ct).grid(row=2, column=0, columnspan=2, sticky="w", padx=8)
        ttk.Checkbutton(d, text="Oglindit (gravare pe spate, material transparent)", variable=v_og).grid(row=3, column=0, columnspan=2, sticky="w", padx=8)
        ttk.Label(d, text="Margine la Negativ (mm)").grid(row=4, column=0, sticky="w", padx=8)
        ttk.Entry(d, textvariable=v_m, width=6).grid(row=4, column=1, sticky="w")
        ttk.Label(d, text="Modul Negativ se ia din bara de unelte: " + ("ACTIV" if self.v_invers.get() else "inactiv"),
                  foreground="#555").grid(row=5, column=0, columnspan=2, sticky="w", padx=8)

        def go():
            ext = v_fmt.get()
            base = os.path.splitext(os.path.basename(self.fisier))[0] if self.fisier else "eticheta"
            p = filedialog.asksaveasfilename(parent=d, defaultextension=ext, initialfile=base + ext,
                                             filetypes=[(ext.upper()[1:], "*" + ext)])
            if not p:
                return
            try:
                n = export_fisier(self.doc, p, self.v_invers.get(), float(v_m.get().replace(",", ".")),
                                  v_ct.get(), v_cen.get(), v_og.get())
            except Exception as ex:
                messagebox.showerror(APP, f"Eroare export:\n{ex}", parent=d); return
            d.destroy()
            messagebox.showinfo(APP, f"Salvat: {p}\n{n} contururi inchise (strat GRAVURA).\n\n"
                                "In EzCad: Fisier > Import vector (Ctrl+B), selecteaza tot, "
                                "apoi Hatch (Ctrl+H).")
        ttk.Button(d, text="Salveaza...", command=go).grid(row=6, column=0, columnspan=2, pady=8)


# ---------------------------------------------------------------- autotest
def autotest(raport):
    out = []
    ok = True

    def chk(name, cond, info=""):
        nonlocal ok
        ok &= bool(cond)
        out.append(f"{'OK ' if cond else 'ERR'} {name} {info}")

    scan_fonturi()
    chk("fonturi gasite", len(_fonts) > 0, str(len(_fonts)))
    for fn, nume in ((sablon_motor, "motor"), (sablon_trafo, "trafo")):
        d = Doc(); fn(d)
        g = d.rezultat()
        chk(f"sablon {nume} geometrie valida", g.is_valid and not g.is_empty, f"arie {g.area:.1f} mm2")
        for ext in (".dxf", ".plt", ".svg"):
            p = os.path.join(BASE, "exemple", f"eticheta_{nume}{ext}")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            n = export_fisier(d, p, contur_eticheta=True)
            chk(f"export {nume}{ext}", os.path.getsize(p) > 100, f"{n} contururi")
        json.dump(d.to_dict(), open(os.path.join(BASE, "exemple", f"eticheta_{nume}.etl"), "w"))
        gi = d.rezultat(invers=True)
        chk(f"negativ {nume}", gi.is_valid and gi.area > 0)
    import ezdxf
    dd = ezdxf.readfile(os.path.join(BASE, "exemple", "eticheta_motor.dxf"))
    pl = [e for e in dd.modelspace() if e.dxftype() == "POLYLINE"]
    chk("DXF: toate polilinii inchise", pl and all(e.is_closed for e in pl), f"{len(pl)}")
    # text: 'O' are gaura, 'B' doua
    t = TextObj(text="OB8", cap=10)
    gp = polys_of(t.geom())
    chk("text O B 8: gauri interioare", sum(len(p.interiors) for p in gp) == 5, f"{[len(p.interiors) for p in gp]}")
    chk("inaltime litera 10 mm", abs(t.cap_mm() - 10) < 1e-6)
    t2 = TextObj(text="H", cap=10)
    b = t2.geom().bounds
    chk("H masoara 10 mm", abs((b[3] - b[1]) - 10) < 0.05, f"{b[3]-b[1]:.3f}")
    # vectorizare
    im = Image.new("L", (300, 200), 255); dr = ImageDraw.Draw(im)
    dr.ellipse((50, 50, 150, 150), fill=0); dr.ellipse((80, 80, 120, 120), fill=255); dr.rectangle((200, 60, 260, 140), fill=0)
    c, asp = vectorizeaza(im, 128)
    v = VectObj(contururi=c, w=30, h=20)
    gp = polys_of(v.geom())
    chk("vectorizare: inel + dreptunghi", len(gp) == 2 and sum(len(p.interiors) for p in gp) == 1,
        f"{len(c)} contururi, {len(gp)} poligoane")
    # scade: gaura
    d = Doc(); d.objs = [RectObj(x=0, y=0, w=20, h=10), EllipseObj(x=5, y=3, w=4, h=4, op="scade")]
    g = d.rezultat()
    chk("operatie scade", abs(g.area - (200 - math.pi * 4)) < 0.2, f"{g.area:.2f}")
    # grupe de conexiuni: fiecare grupa din baza se rezolva cu cifra de ceas ceruta
    bad = []
    for gname, _ in GRUPE_IMPLICITE:
        g, m = rezolva_grupa(gname)
        if not g:
            bad.append(gname); continue
        V = _potentiale(_infasurare(g["L"], g["vl"]))
        Vh = _potentiale(_infasurare(g["H"], g["vh"]))
        if round((_ora(V["T0"]) - _ora(Vh["T0"])) % 12) % 12 != g["c"]:
            bad.append(gname)
    chk("grupe conexiuni rezolvate", not bad, f"{len(GRUPE_IMPLICITE)} grupe {bad}")
    chk("grupa imposibila respinsa (Dyn0, Yyn11)", not rezolva_grupa("Dyn0")[0] and not rezolva_grupa("Yyn11")[0])
    R, msg = calc_trafo(dict(DATE_TRAFO))
    chk("I1n 630 kVA / 20 kV = 18,19 A", abs(R["I1"] - 18.187) < 0.01, fmt(R["I1"]))
    chk("I2n 630 kVA / 400 V = 909,3 A", abs(R["I2"] - 909.33) < 0.05, fmt(R["I2"]))
    chk("prize +/-2x2,5 %: 21000 ... 19000 V", [round(u) for _, u, _ in R["prize"]] == [21000, 20500, 20000, 19500, 19000])
    R, msg = calc_trafo(dict(DATE_TRAFO, ucc="3"))
    chk("avertizare ucc sub minim IEC 60076-5", any(l == "atentie" and "ucc" in m for l, m in msg))
    R, msg = calc_motor(dict(DATE_MOTOR))
    chk("motor 11 kW 400 V: I = 20,7 A, 4 poli", abs(R["ID"] - 20.68) < 0.05 and R["poli"] == 4, fmt(R["ID"]))
    for gname in ("Yzn5", "YNd11", "Dd0", "Dzn0"):
        d = Doc(); sablon_trafo(d, {"grupa": gname})
        g = d.rezultat()
        chk(f"eticheta trafo {gname}", g.is_valid and not g.is_empty and d.sablon == "trafo")
    d = Doc(); sablon_trafo(d); d.objs.append(TextObj(text="MANUAL", cap=3, x=10, y=90))
    sablon_trafo(d, {"Sn": "400"})
    chk("regenerare pastreaza obiectele adaugate manual", any(getattr(o, "text", "") == "MANUAL" for o in d.objs))
    open(raport, "w").write("\n".join(out) + f"\n{'TOTUL OK' if ok else 'ERORI'}\n")
    print("\n".join(out))
    return ok


def main():
    if "--autotest" in sys.argv:
        i = sys.argv.index("--autotest")
        rp = sys.argv[i + 1] if len(sys.argv) > i + 1 else os.path.join(BASE, "autotest.txt")
        sys.exit(0 if autotest(rp) else 1)
    root = tk.Tk()
    try:
        root.tk.call("tk", "scaling", 1.33)
    except Exception:
        pass
    root.title(APP + " - incarc fonturile...")
    root.update()
    scan_fonturi()
    app = App(root)
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith(".etl") and os.path.exists(sys.argv[1]):
        app.doc.load(json.load(open(sys.argv[1], encoding="utf-8")))
        app.fisier = sys.argv[1]; app.push_undo(); app.build_panel()
    root.mainloop()


if __name__ == "__main__":
    main()
