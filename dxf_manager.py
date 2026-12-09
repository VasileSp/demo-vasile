# -*- coding: utf-8 -*-
"""
DXF Manager
-----------
- vizualizare fisiere DXF (zoom cu rotita, pan cu butonul din mijloc / bara de unelte)
- cotare: aliniata, orizontala, verticala, diametru, raza (cu agatare pe puncte)
- baza de date SQLite cu desene: cod, denumire, destinatie, descriere
- cautare/filtrare dupa orice camp
- export PDF la scara standard, cu cartus
- generare nota de comanda (PDF), optional cu desenele atasate

Pornire:  python dxf_manager.py   (sau dublu-click pe DXF_Manager.bat)
"""
import os
import re
import sys
import math
import struct
import shutil
import sqlite3
import datetime
import time
import textwrap
import logging

from collections import Counter, defaultdict
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import numpy as np
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

import ezdxf
from ezdxf import recover, bbox, disassemble
from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy

logging.getLogger("ezdxf").setLevel(logging.ERROR)

# Desene R12 (AC1009) nu au LWPOLYLINE: add_lwpolyline face atunci un POLYLINE 2D echivalent
# (aceleasi varfuri, latimi si bulge) - altfel orice instrument care deseneaza polilinii da
# "LWPOLYLINE requires DXF R2000".
from ezdxf.layouts import BaseLayout as _BaseLayout
_add_lwpolyline_orig = _BaseLayout.add_lwpolyline
_R12_ATTRIBS = ("layer", "color", "linetype", "thickness", "ltscale")


def _add_lwpolyline_any(self, points, format="xyseb", *, close=False, dxfattribs=None):
    doc = self.doc
    if doc is None or doc.dxfversion > "AC1009":
        return _add_lwpolyline_orig(self, points, format, close=close, dxfattribs=dxfattribs)
    fmt = format.lower()
    pts = []
    for p in points:
        v = dict(zip(fmt, p))
        pts.append((v.get("x", 0.0), v.get("y", 0.0), v.get("s", 0.0), v.get("e", 0.0), v.get("b", 0.0)))
    a = {k: v for k, v in dict(dxfattribs or {}).items() if k in _R12_ATTRIBS}
    return self.add_polyline2d(pts, format="xyseb", close=close, dxfattribs=a)


_BaseLayout.add_lwpolyline = _add_lwpolyline_any
# tastele rapide matplotlib (l, g, s, p, o, ...) ar incurca tastarea coordonatelor
for _k in list(matplotlib.rcParams):
    if _k.startswith("keymap."):
        matplotlib.rcParams[_k] = []

FROZEN = bool(getattr(sys, "frozen", False))   # varianta portabila (DXF_Manager.exe facut cu PyInstaller)
BASE = os.path.dirname(sys.executable if FROZEN else os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "date") if FROZEN else BASE   # portabil: baza si desenele in subfolderul date\
DB_PATH = os.path.join(DATA_DIR, "desene.db")
STORE = os.path.join(DATA_DIR, "desene")    # aici se pastreaza DXF-urile din baza
OUT = os.path.join(BASE, "export")          # aici ies PDF-urile si notele de comanda
MANUAL_NAME = "Manual_DXF_Manager.pdf"
os.makedirs(STORE, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

FIELDS = [("cod", "Cod"), ("denumire", "Denumire"),
          ("destinatie", "Destinatie"), ("descriere", "Descriere")]
FIELD_BY_LABEL = {lbl: f for f, lbl in FIELDS}

PAPER = {"A4": (297, 210), "A3": (420, 297), "A2": (594, 420), "A1": (841, 594)}
# mm reali pe 1 mm de hartie (scari standard)
STD_SCALES = [0.1, 0.2, 0.5, 1, 2, 2.5, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000]
UNIT_MM = {1: 25.4, 2: 304.8, 4: 1.0, 5: 10.0, 6: 1000.0}   # $INSUNITS -> mm
TEXT_HEIGHTS = [0.25, 0.35, 0.5, 0.7, 1, 1.4, 2, 2.5, 3.5, 5, 7, 10, 14, 20, 25, 35, 50, 70, 100]


def safe_name(s):
    s = re.sub(r"[^\w\-]+", "_", fara_diacritice(s).strip(), flags=re.UNICODE).strip("_")
    return s or "desen"


def today():
    return datetime.date.today().strftime("%d.%m.%Y")


def open_path(p):
    try:
        os.startfile(p)
    except Exception:
        pass


# ============================================================ baza de date
class DB:
    def __init__(self, path):
        self.con = sqlite3.connect(path)
        self.con.row_factory = sqlite3.Row
        c = self.con
        c.execute("""CREATE TABLE IF NOT EXISTS desene(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cod TEXT UNIQUE NOT NULL,
            denumire TEXT NOT NULL,
            destinatie TEXT DEFAULT '',
            descriere TEXT DEFAULT '',
            fisier TEXT NOT NULL,
            data_adaugare TEXT,
            data_modificare TEXT)""")
        c.execute("CREATE TABLE IF NOT EXISTS setari(cheie TEXT PRIMARY KEY, valoare TEXT)")
        c.execute("""CREATE TABLE IF NOT EXISTS comenzi(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numar INTEGER, data TEXT, furnizor TEXT, termen TEXT,
            pozitii TEXT, fisier_pdf TEXT)""")
        c.commit()

    def search(self, field=None, value=""):
        value = (value or "").strip()
        sql = "SELECT * FROM desene"
        args = []
        if value:
            if field in dict(FIELDS):
                sql += f" WHERE {field} LIKE ?"
                args = [f"%{value}%"]
            else:  # toate campurile
                sql += " WHERE " + " OR ".join(f"{f} LIKE ?" for f, _ in FIELDS)
                args = [f"%{value}%"] * len(FIELDS)
        sql += " ORDER BY cod"
        return self.con.execute(sql, args).fetchall()

    def get(self, rid):
        return self.con.execute("SELECT * FROM desene WHERE id=?", (rid,)).fetchone()

    def cod_exists(self, cod, exclude_id=None):
        r = self.con.execute("SELECT id FROM desene WHERE cod=?", (cod,)).fetchone()
        return r is not None and r["id"] != exclude_id

    def add(self, cod, denumire, destinatie, descriere, fisier):
        now = datetime.datetime.now().isoformat(timespec="seconds")
        cur = self.con.execute(
            "INSERT INTO desene(cod,denumire,destinatie,descriere,fisier,data_adaugare,data_modificare)"
            " VALUES(?,?,?,?,?,?,?)", (cod, denumire, destinatie, descriere, fisier, now, now))
        self.con.commit()
        return cur.lastrowid

    def update(self, rid, **kw):
        kw["data_modificare"] = datetime.datetime.now().isoformat(timespec="seconds")
        cols = ", ".join(f"{k}=?" for k in kw)
        self.con.execute(f"UPDATE desene SET {cols} WHERE id=?", (*kw.values(), rid))
        self.con.commit()

    def delete(self, rid):
        self.con.execute("DELETE FROM desene WHERE id=?", (rid,))
        self.con.commit()

    def distinct(self, field):
        return [r[0] for r in self.con.execute(
            f"SELECT DISTINCT {field} FROM desene WHERE {field}<>'' ORDER BY {field}")]

    def setting(self, key, default=""):
        r = self.con.execute("SELECT valoare FROM setari WHERE cheie=?", (key,)).fetchone()
        return r[0] if r else default

    def set_setting(self, key, value):
        self.con.execute("INSERT OR REPLACE INTO setari(cheie,valoare) VALUES(?,?)", (key, str(value)))
        self.con.commit()

    def add_order(self, numar, data, furnizor, termen, pozitii, fisier):
        self.con.execute("INSERT INTO comenzi(numar,data,furnizor,termen,pozitii,fisier_pdf)"
                         " VALUES(?,?,?,?,?,?)", (numar, data, furnizor, termen, pozitii, fisier))
        self.con.commit()


# ============================================================ DXF helpers
def read_dxf(path):
    if path.lower().endswith(".pld"):          # desen Kovoprog / AGIEVision -> convertit in DXF
        return prepare_doc(pld_doc(path)[0])
    try:
        doc = ezdxf.readfile(path)
    except ezdxf.DXFStructureError:
        doc, _aud = recover.readfile(path)
    # fara $INSUNITS in fisier, ezdxf presupune metri -> pentru desene tehnice consideram mm
    try:
        with open(path, "rb") as fh:
            has_units = b"$INSUNITS" in fh.read(4_000_000)
    except OSError:
        has_units = True
    if not has_units or doc.units == 0:
        doc.units = 4
    return prepare_doc(doc)


def new_doc():
    doc = ezdxf.new("R2010", setup=True)
    doc.units = 4
    return prepare_doc(doc)


def prepare_doc(doc):
    if "EZDXF" not in doc.dimstyles:
        ezdxf.setup_dimstyles(doc)
    # dimrnd=0 salvat in fisier e interpretat de ezdxf ca rotunjire la intreg -> il eliminam
    doc.dimstyles.get("EZDXF").dxf.discard("dimrnd")
    if "COTE" not in doc.layers:
        doc.layers.add("COTE", color=1)
    # DXF-uri minimale (fara sectiunea TABLES): straturile folosite nu sunt definite si
    # ezdxf le deseneaza cu alb -> invizibile pe fond alb. Le definim cu culoarea 7.
    known = {l.dxf.name.lower() for l in doc.layers}
    layouts = [doc.modelspace()] + [b for b in doc.blocks]
    for lay in layouts:
        for e in lay:
            try:
                ln = e.dxf.get("layer", "0")
            except Exception:
                continue
            if ln and ln.lower() not in known:
                doc.layers.add(ln, color=7)
                known.add(ln.lower())
    return doc


def dim_override(h=3.5, dec=7, strip_zeros=False):
    """Parametri de cota: valoare reala (dimlfac=1), sageti pline, text deasupra liniei."""
    return {"dimlfac": 1.0, "dimscale": 1.0, "dimtxt": h, "dimasz": h, "dimexe": h * 0.5,
            "dimexo": h * 0.5, "dimgap": h * 0.25, "dimdec": dec, "dimtad": 1,
            "dimzin": 8 if strip_zeros else 0,
            "dimadec": min(dec, 4), "dimazin": 2 if strip_zeros else 0, "dimaunit": 0,   # unghiuri: grade zecimale
            "dimtsz": 0.0, "dimblk": "", "dimblk1": "", "dimblk2": "", "dimsah": 0,
            "dimdsep": ord(","), "dimclrd": 0, "dimclre": 0, "dimclrt": 0}   # 0 = BYBLOCK


def find_holes(doc):
    """Gauri rotunde: CIRCLE + polilinii inchise formate numai din arce cu acelasi centru
    (ex. 2 semicercuri cu bulge=1). Returneaza lista (x, y, diametru), fara dubluri."""
    from ezdxf.math import bulge_to_arc
    holes = []
    for e in disassemble.recursive_decompose(doc.modelspace()):
        t = e.dxftype()
        try:
            if t == "CIRCLE":
                c = e.dxf.center
                holes.append((c.x, c.y, 2 * e.dxf.radius))
                continue
            if t == "LWPOLYLINE":
                verts = [(x, y, b) for x, y, b in e.get_points("xyb")]
                closed = e.closed
            elif t == "POLYLINE":
                verts = [(v.dxf.location.x, v.dxf.location.y, v.dxf.get("bulge", 0)) for v in e.vertices]
                closed = e.is_closed
            else:
                continue
            if len(verts) > 1 and math.dist(verts[0][:2], verts[-1][:2]) < 1e-6:
                verts, closed = verts[:-1], True
            if not closed or len(verts) < 2:
                continue
            n, centers, total = len(verts), [], 0.0
            for i, (x, y, b) in enumerate(verts):
                if not b:
                    break
                x2, y2, _ = verts[(i + 1) % n]
                c, _sa, _ea, r = bulge_to_arc((x, y), (x2, y2), b)
                centers.append((c.x, c.y, r))
                total += abs(4 * math.atan(b))
            else:
                cx, cy, r = centers[0]
                tol = max(r * 1e-4, 1e-6)
                if abs(total - 2 * math.pi) < 1e-3 and all(
                        abs(a - cx) < tol and abs(b_ - cy) < tol and abs(rr - r) < tol for a, b_, rr in centers):
                    holes.append((cx, cy, 2 * r))
        except Exception:
            continue
    uniq = {}
    for x, y, d in holes:
        uniq.setdefault((round(x, 4), round(y, 4), round(d, 4)), (x, y, d))
    return list(uniq.values())


# ============================================================ geometrie 2D
# primitive: ("L", (x1,y1), (x2,y2))  sau  ("A", (cx,cy), r, a_start, a_end, cerc_complet)
def ent_prims(e):
    t = e.dxftype()
    if t == "LINE":
        s, n = e.dxf.start, e.dxf.end
        return [("L", (s.x, s.y), (n.x, n.y))]
    if t == "CIRCLE":
        c = e.dxf.center
        return [("A", (c.x, c.y), e.dxf.radius, 0.0, 360.0, True)]
    if t == "ARC":
        c = e.dxf.center
        return [("A", (c.x, c.y), e.dxf.radius, e.dxf.start_angle % 360, e.dxf.end_angle % 360, False)]
    if t in ("LWPOLYLINE", "POLYLINE"):
        out = []
        for v in e.virtual_entities():
            out += ent_prims(v)
        return out
    return []


# ---------------------------------------------------- calculator pentru campuri
import ast
import operator as _op

_OPS = {ast.Add: _op.add, ast.Sub: _op.sub, ast.Mult: _op.mul, ast.Div: _op.truediv,
        ast.Pow: _op.pow, ast.Mod: _op.mod}
_FUN = {
    "sqrt": math.sqrt, "rad": math.sqrt, "abs": abs, "round": round,
    "sin": lambda d: math.sin(math.radians(d)), "cos": lambda d: math.cos(math.radians(d)),
    "tan": lambda d: math.tan(math.radians(d)), "tg": lambda d: math.tan(math.radians(d)),
    "asin": lambda v: math.degrees(math.asin(v)), "acos": lambda v: math.degrees(math.acos(v)),
    "atan": lambda v: math.degrees(math.atan(v)), "arctg": lambda v: math.degrees(math.atan(v)),
}
_CONST = {"pi": math.pi}


def calc(s):
    """Evalueaza o expresie simpla: 12,5+3*2  (100-2*7.5)/2  2^3  sqrt(2)  25:2  cos(30)*40  pi*20.
    Virgula este separator zecimal, ':' = impartire, '^' = putere, unghiurile sunt in grade."""
    t = s.strip().replace(",", ".").replace("^", "**").replace("×", "*").replace(":", "/") \
        .replace("÷", "/").replace("π", "pi")
    t = re.sub(r"√\s*([\d.]+)", r"sqrt(\1)", t).replace("√", "sqrt")
    if not t:
        raise ValueError("camp gol")
    try:
        node = ast.parse(t, mode="eval")
    except SyntaxError:
        raise ValueError(f"expresie gresita: {s}")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(b) > 64:
                raise ValueError("exponent prea mare")
            return float(_OPS[type(n.op)](a, b))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id.lower() in _FUN \
                and len(n.args) == 1 and not n.keywords:
            return float(_FUN[n.func.id.lower()](ev(n.args[0])))
        if isinstance(n, ast.Name) and n.id.lower() in _CONST:
            return _CONST[n.id.lower()]
        raise ValueError(f"expresie nepermisa: {s}")
    try:
        return round(ev(node), 10) + 0.0      # fara zgomot numeric (cos 60° * 40 = 20, nu 20.000000000000004)
    except ZeroDivisionError:
        raise ValueError("impartire la zero")


def polar(x, y, L, deg):
    """Punct la distanta L si unghiul deg; elimina zgomotul numeric (cos 90° = 6e-17)."""
    a = math.radians(deg)
    return round(x + L * math.cos(a), 10) + 0.0, round(y + L * math.sin(a), 10) + 0.0


def _ang(c, p):
    return math.degrees(math.atan2(p[1] - c[1], p[0] - c[0])) % 360


def _span(A):
    return 360.0 if A[5] else ((A[4] - A[3]) % 360 or 360.0)


def on_arc(A, ang):
    return A[5] or (ang - A[3]) % 360 <= _span(A) + 1e-7


def seg_seg(a, b, c, d):
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-14:
        return []
    q = (c[0] - a[0], c[1] - a[1])
    t = (q[0] * s[1] - q[1] * s[0]) / den
    u = (q[0] * r[1] - q[1] * r[0]) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return [(a[0] + t * r[0], a[1] + t * r[1])]
    return []


def seg_arc(L, A):
    (x1, y1), (x2, y2) = L[1], L[2]
    (cx, cy), r = A[1], A[2]
    dx, dy, fx, fy = x2 - x1, y2 - y1, x1 - cx, y1 - cy
    a = dx * dx + dy * dy
    if a < 1e-20:
        return []
    # distanta centru–dreapta: la tangenta e egala cu raza (cu toleranta pentru rotunjiri)
    t0 = -(fx * dx + fy * dy) / a
    h = math.hypot(fx + t0 * dx, fy + t0 * dy)
    tol = 1e-7 * max(1.0, r)
    if h > r + tol:
        return []
    if abs(h - r) <= tol:
        ts = {t0}                                   # tangenta: un singur punct de contact
    else:
        w = math.sqrt(max(r * r - h * h, 0.0) / a)
        ts = {t0 - w, t0 + w}
    res = []
    for t in ts:
        if -1e-9 <= t <= 1 + 1e-9:
            p = (x1 + t * dx, y1 + t * dy)
            if on_arc(A, _ang((cx, cy), p)):
                res.append(p)
    return res


def arc_arc(A, B):
    (x0, y0), r0 = A[1], A[2]
    (x1, y1), r1 = B[1], B[2]
    d = math.hypot(x1 - x0, y1 - y0)
    if d < 1e-12 or d > r0 + r1 + 1e-9 or d < abs(r0 - r1) - 1e-9:
        return []
    a = (r0 * r0 - r1 * r1 + d * d) / (2 * d)
    h = math.sqrt(max(r0 * r0 - a * a, 0.0))
    xm, ym = x0 + a * (x1 - x0) / d, y0 + a * (y1 - y0) / d
    pts = {(xm + h * (y1 - y0) / d, ym - h * (x1 - x0) / d), (xm - h * (y1 - y0) / d, ym + h * (x1 - x0) / d)}
    return [p for p in pts if on_arc(A, _ang((x0, y0), p)) and on_arc(B, _ang((x1, y1), p))]


# ------------------------------------------------------------ tipuri de puncte de agatare
SNAP_PRIO = {"Orig": 8, "Tan": 7, "Int": 6, "End": 5, "Mid": 4, "Cen": 3, "Qua": 2, "Nod": 1}
SNAP_NAME = {"Orig": "originea 0;0", "Tan": "tangenta", "Int": "intersectie", "End": "capat", "Mid": "mijloc", "Cen": "centru",
             "Qua": "cadran", "Nod": "punct"}
SNAP_MARK = {"Orig": "P", "Tan": "o", "Int": "x", "End": "s", "Mid": "^", "Cen": "o", "Qua": "D", "Nod": "s"}


def _is_tangent(P, Q, X, tol=1e-6):
    """P si Q se ating tangent in X (linie-arc sau arc-arc)."""
    if P[0] == "L" and Q[0] == "L":
        return False
    if P[0] == "A" and Q[0] == "L":
        P, Q = Q, P
    if P[0] == "L":
        (x1, y1), (x2, y2) = P[1], P[2]
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 1e-12:
            return False
        c, R = Q[1], Q[2]
        dl = abs((x2 - x1) * (c[1] - y1) - (y2 - y1) * (c[0] - x1)) / L
        return abs(dl - R) <= tol * max(1.0, R)
    d = math.dist(P[1], Q[1])
    if d < 1e-12:
        return False
    return min(abs(d - (P[2] + Q[2])), abs(d - abs(P[2] - Q[2]))) <= tol * max(1.0, P[2], Q[2])


def typed_snap_points(prims, extra=(), max_pairs=600):
    """Puncte de agatare cu tip: End, Mid, Cen, Qua, Int, Tan (+ extra = [(x, y, tip)]).
    La acelasi loc ramane tipul cel mai important (Tan > Int > End > Mid > Cen > Qua > Nod)."""
    best = {}

    def add(q, t):
        k = (round(float(q[0]), 6), round(float(q[1]), 6))
        if k not in best or SNAP_PRIO[t] > SNAP_PRIO[best[k][2]]:
            best[k] = (float(q[0]), float(q[1]), t)

    ends_of = []
    for P in prims:
        if P[0] == "L":
            add(P[1], "End"); add(P[2], "End")
            add(((P[1][0] + P[2][0]) / 2, (P[1][1] + P[2][1]) / 2), "Mid")
            ends_of.append((tuple(P[1]), tuple(P[2])))
        else:
            c, r = P[1], P[2]
            add(c, "Cen")
            for a in (0, 90, 180, 270):
                if P[5] or on_arc(P, a):
                    add((c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a))), "Qua")
            if P[5]:
                ends_of.append(())
            else:
                a1, sp = P[3], _span(P)
                e1, e2 = _pt_at(P, a1), _pt_at(P, a1 + sp)
                add(e1, "End"); add(e2, "End"); add(_pt_at(P, a1 + sp / 2), "Mid")
                ends_of.append((e1, e2))
    for q in extra:
        add(q[:2], q[2])
    if len(prims) <= max_pairs:
        for i in range(len(prims)):
            for j in range(i + 1, len(prims)):
                try:
                    xs = inter_prims(prims[i], prims[j])
                except Exception:
                    continue
                for X in xs:
                    X = (float(X[0]), float(X[1]))
                    if _is_tangent(prims[i], prims[j], X):
                        add(X, "Tan")
                        continue
                    tol = 1e-6 * max(1.0, abs(X[0]), abs(X[1]))
                    shared = any(math.dist(X, e) <= tol for e in ends_of[i]) and \
                        any(math.dist(X, e) <= tol for e in ends_of[j])
                    add(X, "End" if shared else "Int")
    return list(best.values())


# ------------------------------------------------------------ prelungire (extend)
def _prim_geo(P):
    if P[0] == "L":
        d = np.subtract(P[2], P[1])
        return ("l", tuple(P[1]), d / max(np.hypot(*d), 1e-300))
    return ("c", tuple(P[1]), P[2])


def _end_pt(P, end):
    if P[0] == "L":
        return tuple(P[1]) if end == "s" else tuple(P[2])
    return _pt_at(P, P[3] if end == "s" else P[4])


def _move_end(P, end, X):
    """Primitiva P cu capatul `end` mutat in X (X trebuie sa fie pe dreapta / cercul lui P)."""
    X = (float(X[0]), float(X[1]))
    if P[0] == "L":
        return ("L", X, tuple(P[2])) if end == "s" else ("L", tuple(P[1]), X)
    a = _ang(P[1], X)
    return ("A", P[1], P[2], a, P[4], False) if end == "s" else ("A", P[1], P[2], P[3], a, False)


def _advance(P, end, X):
    """Cat 'inainteaza' capatul `end` al lui P pana in X: >0 = prelungire, <0 = scurtare (mm / grade)."""
    if P[0] == "L":
        A, O = (P[2], P[1]) if end == "e" else (P[1], P[2])
        u = np.subtract(A, O)
        L = float(np.hypot(*u))
        return float(np.dot(np.subtract(X, O), u / L)) - L
    a = _ang(P[1], X)
    gap = (P[3] - P[4]) % 360                                 # golul arcului (partea lipsa)
    adv = (a - P[4]) % 360 if end == "e" else (P[3] - a) % 360
    return adv if adv <= gap + 1e-9 else adv - 360


def extend_to(P, end, boundary):
    """Prelungeste capatul `end` al primitivei P pana la cea mai apropiata intersectie cu primitivele
    `boundary` (intai elementul real, apoi prelungirea lui). -> (P_nou, X) sau mesaj."""
    g = _prim_geo(P)
    for real in (True, False):
        best = None
        for Q in boundary:
            for X in _xsect(g, _prim_geo(Q)):
                X = (float(X[0]), float(X[1]))
                if real and prim_dist(Q, X) > 1e-7 * max(1.0, abs(X[0]), abs(X[1])):
                    continue
                adv = _advance(P, end, X)
                if adv > 1e-9 and (best is None or adv < best[0]):
                    best = (adv, X)
        if best:
            return _move_end(P, end, best[1]), best[1]
    return "elementul nu intalneste limita (nici prelungita) in directia capatului ales"


def _pos(P, q):
    """Pozitia lui q de-a lungul lui P (mm pe linie, grade pe arc, de la capatul 's') si lungimea lui P."""
    if P[0] == "L":
        u = np.subtract(P[2], P[1])
        L = float(np.hypot(*u))
        return float(np.dot(np.subtract(q, P[1]), u / L)), L
    return (_ang(P[1], q) - P[3]) % 360, _span(P)


def _end_for(P, X, k):
    """Capatul care se muta in X: daca X e in afara elementului, capatul cel mai apropiat de X;
    daca X cade pe element, ramane partea pe care s-a dat click (k)."""
    tX, L = _pos(P, X)
    if P[0] == "L":
        if tX >= L - 1e-9:
            return "e"
        if tX <= 1e-9:
            return "s"
    elif tX > L + 1e-9:
        return "e" if tX - L <= 360 - tX else "s"
    tk = _pos(P, k)[0]
    return "e" if tk < tX else "s"


def extend_pair(P1, k1, P2, k2):
    """Ambele elemente prelungite / scurtate pana la intersectia lor (k1, k2 = punctele de click).
    -> (P1_nou, P2_nou, X) sau mesaj."""
    xs = _xsect(_prim_geo(P1), _prim_geo(P2))
    if not xs:
        return "elementele nu se intersecteaza nici prelungite (linii paralele / cercuri departate)"
    X = min(((float(q[0]), float(q[1])) for q in xs), key=lambda q: math.dist(q, k1) + math.dist(q, k2))
    e1, e2 = _end_for(P1, X, k1), _end_for(P2, X, k2)
    out = []
    for P, e in ((P1, e1), (P2, e2)):
        if P[0] == "L":
            O = P[1] if e == "e" else P[2]
            A = _end_pt(P, e)
            if np.dot(np.subtract(X, O), np.subtract(A, O)) <= 1e-12:
                return "intersectia e de cealalta parte a liniei (linia s-ar intoarce) – alegeti celalalt capat"
        else:
            other = _pt_at(P, P[4] if e == "s" else P[3])
            if math.dist(X, other) < 1e-9:
                return "intersectia cade in celalalt capat al arcului"
        out.append(_move_end(P, e, X))
    return out[0], out[1], X


def inter_prims(p, q):
    if p[0] == "L" and q[0] == "L":
        return seg_seg(p[1], p[2], q[1], q[2])
    if p[0] == "L":
        return seg_arc(p, q)
    if q[0] == "L":
        return seg_arc(q, p)
    return arc_arc(p, q)


def prim_dist(P, p):
    if P[0] == "L":
        (x1, y1), (x2, y2) = P[1], P[2]
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 < 1e-30 else min(max(((p[0] - x1) * dx + (p[1] - y1) * dy) / L2, 0.0), 1.0)
        return math.hypot(x1 + t * dx - p[0], y1 + t * dy - p[1])
    c, r = P[1], P[2]
    if on_arc(P, _ang(c, p)):
        return abs(math.dist(c, p) - r)
    ends = [(c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a))) for a in (P[3], P[4])]
    return min(math.dist(e, p) for e in ends)


def trim_prim(T, cutters, pick):
    """Taie din primitiva T portiunea dintre cele mai apropiate intersectii din jurul punctului pick.
    Returneaza lista primitivelor ramase sau None daca nu exista intersectii."""
    pts = []
    tol = 1e-6 * max(1.0, T[2] if T[0] == "A" else math.dist(T[1], T[2]))
    for c in cutters:
        pts += inter_prims(T, c)
        # capetele obiectelor care ating T (ex. tangenta care porneste din cerc) sunt si ele taieturi
        if c[0] == "L":
            ends = [c[1], c[2]]
        elif not c[5]:
            ends = [(c[1][0] + c[2] * math.cos(math.radians(a)), c[1][1] + c[2] * math.sin(math.radians(a)))
                    for a in (c[3], c[4])]
        else:
            ends = []
        pts += [p for p in ends if prim_dist(T, p) <= tol]
    if T[0] == "L":
        (x1, y1), (x2, y2) = T[1], T[2]
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        par = lambda p: ((p[0] - x1) * dx + (p[1] - y1) * dy) / L2
        ts = sorted(t for t in map(par, pts) if 1e-9 < t < 1 - 1e-9)
        if not ts:
            return None
        tp = min(max(par(pick), 0.0), 1.0)
        lo = max([t for t in ts if t < tp], default=0.0)
        hi = min([t for t in ts if t > tp], default=1.0)
        out = []
        if lo > 1e-9:
            out.append(("L", (x1, y1), (x1 + lo * dx, y1 + lo * dy)))
        if hi < 1 - 1e-9:
            out.append(("L", (x1 + hi * dx, y1 + hi * dy), (x2, y2)))
        return out
    c, r, a1 = T[1], T[2], T[3]
    angs = [_ang(c, p) for p in pts]
    ap = _ang(c, pick)
    if T[5]:                                   # cerc complet: trebuie minim 2 taieturi
        u = sorted({round(a, 9) for a in angs})
        if len(u) < 2:
            return None
        rel = sorted(((a - ap) % 360, a) for a in u)
        return [("A", c, r, rel[0][1], rel[-1][1], False)]
    span = _span(T)
    ss = sorted(s for s in ((a - a1) % 360 for a in angs) if 1e-9 < s < span - 1e-9)
    if not ss:
        return None
    sp = (ap - a1) % 360
    if sp > span:
        sp = span if sp - span < 360 - sp else 0.0
    lo = max([s for s in ss if s < sp], default=0.0)
    hi = min([s for s in ss if s > sp], default=span)
    out = []
    if lo > 1e-9:
        out.append(("A", c, r, a1, (a1 + lo) % 360, False))
    if hi < span - 1e-9:
        out.append(("A", c, r, (a1 + hi) % 360, (a1 + span) % 360, False))
    return out


# ------------------------------------------------------------ separare profil (intrerupere in puncte)
def prim_closest(P, p):
    """Punctul de pe primitiva P cel mai apropiat de p."""
    if P[0] == "L":
        (x1, y1), (x2, y2) = P[1], P[2]
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 < 1e-30 else min(max(((p[0] - x1) * dx + (p[1] - y1) * dy) / L2, 0.0), 1.0)
        return (x1 + t * dx, y1 + t * dy)
    c = P[1]
    a = _ang(c, p) if math.dist(c, p) > 1e-12 else P[3]
    if on_arc(P, a):
        return _pt_at(P, a)
    ends = [_pt_at(P, P[3]), _pt_at(P, P[4])]
    return min(ends, key=lambda q: math.dist(q, p))


def _uniq_sorted(vals, eps):
    """Valorile sortate, fara cele mai apropiate de eps fata de precedenta."""
    out = []
    for v in sorted(vals):
        if not out or v - out[-1] > eps:
            out.append(v)
    return out


def _split_oriented(seg, pts, tol):
    """Segment orientat (s, e, bulge) impartit in punctele pts care cad in interiorul lui ->
    lista de segmente orientate (s, e, bulge), in sensul de mers."""
    s, e, b = seg
    if abs(b) < 1e-12:
        dx, dy = e[0] - s[0], e[1] - s[1]
        L = math.hypot(dx, dy)
        if L < 1e-12:
            return [seg]
        ts = []
        for q in pts:
            t = ((q[0] - s[0]) * dx + (q[1] - s[1]) * dy) / (L * L)
            if tol / L < t < 1 - tol / L and abs((q[0] - s[0]) * dy - (q[1] - s[1]) * dx) / L <= tol:
                ts.append(t)
        nodes = [tuple(s)] + [(s[0] + t * dx, s[1] + t * dy) for t in _uniq_sorted(ts, tol / L)] + [tuple(e)]
        return [(nodes[i], nodes[i + 1], 0.0) for i in range(len(nodes) - 1)]
    from ezdxf.math import bulge_to_arc
    c, _a1, _a2, R = bulge_to_arc(s, e, b)
    c = (c[0], c[1])
    sweep = abs(4.0 * math.atan(b))                    # radiani, in sensul de mers
    sg = 1.0 if b > 0 else -1.0
    a_s = math.atan2(s[1] - c[1], s[0] - c[0])
    eps = tol / R
    ds = []
    for q in pts:
        if abs(math.dist(c, q) - R) > tol:
            continue
        d = (sg * (math.atan2(q[1] - c[1], q[0] - c[0]) - a_s)) % (2 * math.pi)
        if eps < d < sweep - eps:
            ds.append(d)
    nodes = [0.0] + _uniq_sorted(ds, eps) + [sweep]
    pt = lambda d: (c[0] + R * math.cos(a_s + sg * d), c[1] + R * math.sin(a_s + sg * d))
    out = []
    for i in range(len(nodes) - 1):
        p0 = tuple(s) if i == 0 else pt(nodes[i])
        p1 = tuple(e) if i == len(nodes) - 2 else pt(nodes[i + 1])
        out.append((p0, p1, sg * math.tan((nodes[i + 1] - nodes[i]) / 4.0)))
    return out


def _oriented_item(piece, typ, attribs):
    """Bucata de lant orientat -> element pentru App.replace_entities: linie / arc sau polilinie DESCHISA."""
    if len(piece) == 1:
        return chain_items([piece], typ, attribs)[0]
    pts = [(*_RP(s), _RN(b)) for s, e, b in piece] + [(*_RP(piece[-1][1]), 0.0)]
    return (("POLY", typ, pts, False), attribs)


def break_entity(e, pts, tol=1e-6):
    """Intrerupe entitatea e (linie, arc, cerc, polilinie) in punctele pts aflate pe ea.
    -> (elemente noi pentru replace_entities, mesaj) ; elemente = None daca nu se schimba nimic."""
    t = e.dxftype()
    at = ent_attribs(e)
    near = lambda p, q: math.dist(p, q) <= tol
    if t == "CIRCLE":
        P = ent_prims(e)[0]
        c, r = P[1], P[2]
        u = _uniq_sorted([_ang(c, q) for q in pts if abs(math.dist(c, q) - r) <= tol], math.degrees(tol / r))
        if len(u) > 1 and u[-1] - u[0] > 360 - math.degrees(tol / r):
            u.pop()
        if len(u) < 2:
            return None, ("cercul se intrerupe in cel putin 2 puncte" if u else None)
        return [(("A", c, r, u[i], u[(i + 1) % len(u)], False), at) for i in range(len(u))], None
    prims = ent_prims(e)
    if not prims:
        return None, None
    items, changed = [], False
    typ = t if t in ("LWPOLYLINE", "POLYLINE") else "LWPOLYLINE"
    flag = bool(e.closed) if t == "LWPOLYLINE" else bool(e.is_closed) if t == "POLYLINE" else False
    for ch in prims_to_chains(prims, tol):
        closed = flag and len(ch) > 1 and near(ch[-1][1], ch[0][0])   # inchisa = steagul poliliniei
        pieces, cuts = [[]], 0
        for i, seg in enumerate(ch):
            subs = _split_oriented(seg, pts, tol)
            for k, sub in enumerate(subs):
                if k:
                    pieces.append([])
                    cuts += 1
                pieces[-1].append(sub)
            last = i == len(ch) - 1
            if not last and any(near(q, seg[1]) for q in pts):          # intrerupere intr-un varf
                pieces.append([])
                cuts += 1
        cut0 = closed and any(near(q, ch[0][0]) for q in pts)
        if closed and cuts and not cut0:
            pieces[0] = pieces.pop() + pieces[0]          # inelul se deschide doar in punctele alese
        if cuts or cut0:
            changed = True
        if len(ch) == 1 and not cuts:
            items += chain_items([ch], typ, at)
        elif not cuts and not cut0:
            items += chain_items([ch], typ, at)
        else:
            items += [_oriented_item(pc, typ, at) for pc in pieces if pc]
    return (items if changed else None), None


SEP_APPID = "DXFMGR_SEP"          # punctele in care profilul a fost separat (XDATA 1010 pe fiecare bucata)


def _raw_ends(e):
    """Inceputul si sfarsitul entitatii (si cand coincid, ex. inel deschis intr-un punct); [] la cerc."""
    from ezdxf import path as ezpath
    if e.dxftype() == "CIRCLE":
        return []
    try:
        p = ezpath.make_path(e)
        return [(p.start.x, p.start.y), (p.end.x, p.end.y)]
    except Exception:
        return []


def sep_points(e):
    """Punctele de separare marcate pe entitate (XDATA DXFMGR_SEP); [] daca nu are."""
    try:
        if not e.has_xdata(SEP_APPID):
            return []
        return [(float(v[0]), float(v[1])) for c, v in e.get_xdata(SEP_APPID) if c == 1010]
    except Exception:
        return []


def sep_mark(doc, e, pts, tol=1e-6):
    """Marcheaza capetele entitatii e care cad in punctele pts ca puncte de separare. True daca s-a schimbat."""
    have = sep_points(e)
    new = [q for q in _raw_ends(e) if any(math.dist(q, p_) <= tol for p_ in pts)]
    allp = list(have)
    for q in new:
        if all(math.dist(q, h) > tol for h in allp):
            allp.append(q)
    if len(allp) == len(have):
        return False
    if SEP_APPID not in doc.appids:
        doc.appids.new(SEP_APPID)
    e.set_xdata(SEP_APPID, [(1000, "SEP")] + [(1010, (x, y, 0.0)) for x, y in allp])
    return True


def _merge_oriented(a, b, tol=1e-6):
    """Doua segmente orientate consecutive (s, e, bulge, sweep) -> unul singur daca sunt pe aceeasi dreapta /
    acelasi arc, in acelasi sens; altfel None. sweep = unghiul arcului (radiani, cu semn), 0 la linie."""
    (s1, e1, b1, w1), (s2, e2, b2, w2) = a, b
    if abs(w1) < 1e-12 and abs(w2) < 1e-12:
        u = (e1[0] - s1[0], e1[1] - s1[1])
        v = (e2[0] - s2[0], e2[1] - s2[1])
        lu, lv = math.hypot(*u), math.hypot(*v)
        if lu < 1e-12 or lv < 1e-12:
            return None
        if abs(u[0] * v[1] - u[1] * v[0]) / (lu * lv) < 1e-9 and u[0] * v[0] + u[1] * v[1] > 0:
            return (s1, e2, 0.0, 0.0)
        return None
    if abs(w1) < 1e-12 or abs(w2) < 1e-12 or w1 * w2 < 0:
        return None
    from ezdxf.math import bulge_to_arc
    c1, _x, _y, r1 = bulge_to_arc(s1, e1, b1)
    c2, _x, _y, r2 = bulge_to_arc(s2, e2, b2)
    if math.dist((c1[0], c1[1]), (c2[0], c2[1])) > tol or abs(r1 - r2) > tol:
        return None
    w = w1 + w2
    if abs(w) >= 2 * math.pi - 1e-9:
        return (s1, e2, None, w)                 # cerc intreg
    return (s1, e2, math.tan(w / 4.0), w)


def sep_join_plan(chain, tol=1e-6):
    """Inchidere profil (inversul Separarii): bucatile din `chain` legate prin puncte de separare se reunesc.
    Liniile pe aceeasi dreapta / arcele pe acelasi cerc se contopesc in punctele de separare; daca grupul
    continea o polilinie rezulta o polilinie (inchisa daca inelul se inchide), altfel linii / arce / cerc.
    -> (removed, items pentru replace_entities, nr. de puncte de separare desfiintate)."""
    marks = {}
    for o in chain:
        for q in sep_points(o):
            marks.setdefault(_key(q, 4), q)
    if not marks:
        return [], [], 0
    parent = {id(o): id(o) for o in chain}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    at_key = {}
    for o in chain:
        for q in _raw_ends(o):
            k = _key(q, 4)
            if k in marks:
                at_key.setdefault(k, []).append(o)
    for lst in at_key.values():
        for o in lst[1:]:
            parent[find(id(o))] = find(id(lst[0]))
    groups = {}
    for o in chain:
        if any(_key(q, 4) in marks for q in _raw_ends(o)):
            groups.setdefault(find(id(o)), []).append(o)
    removed, items, nk = [], [], 0
    for grp in groups.values():
        prims = [P for o in grp for P in ent_prims(o)]
        r = join_many(prims, tol)
        if r["loose"] or r["branches"] or len(r["chains"]) != 1:
            continue
        ch, closed = r["chains"][0]
        segs = []
        for s_, e_, b_ in ch:
            segs.append((tuple(s_), tuple(e_), b_, 4.0 * math.atan(b_)))
        jk = {_key(q, 4) for q in [x[0] for x in segs[1:]]} & set(marks)
        out = [segs[0]]
        for sg in segs[1:]:
            m = _merge_oriented(out[-1], sg, tol) if _key(sg[0], 4) in marks else None
            if m is not None and m[2] is not None:
                out[-1] = m
            else:
                out.append(sg)
        full_circle = None
        if closed and len(out) > 1 and _key(out[0][0], 4) in marks:
            m = _merge_oriented(out[-1], out[0], tol)
            if m is not None:
                if m[2] is None:
                    full_circle = m
                else:
                    out = [m] + out[1:-1]
        elif closed and len(out) == 1 and abs(out[0][3]) >= 2 * math.pi - 1e-9:
            full_circle = out[0]
        nk += len(jk) + (1 if closed and _key(segs[0][0], 4) in marks else 0)
        at = ent_attribs(grp[0])
        polys = [o for o in grp if o.dxftype() in ("LWPOLYLINE", "POLYLINE")]
        if full_circle is not None:
            from ezdxf.math import bulge_to_arc
            a_ = segs[0]
            c, _x, _y, R = bulge_to_arc(a_[0], a_[1], a_[2])
            items.append((("A", _RP((c[0], c[1])), _RN(R), 0.0, 360.0, True), at))
        elif polys:
            typ = polys[0].dxftype()
            items += chain_items([[(x[0], x[1], x[2]) for x in out]], typ, ent_attribs(polys[0]), tol)
        else:
            items += chain_items([[(x[0], x[1], x[2])] for x in out], "LWPOLYLINE", at, tol)
        removed += grp
    return removed, items, nk


def tangent_lines(c1, r1, c2, r2):
    """Toate tangentele comune la 2 cercuri (r=0 -> punct). Lista de (t1, t2)."""
    dx, dy = c2[0] - c1[0], c2[1] - c1[1]
    d = math.hypot(dx, dy)
    if d < 1e-12:
        return []
    vx, vy = dx / d, dy / d
    res = []
    for s in (1, -1):
        c = (r1 - s * r2) / d
        if c * c > 1 + 1e-12:
            continue
        h = math.sqrt(max(0.0, 1 - c * c))
        for k in (1, -1):
            nx, ny = vx * c - k * h * vy, vy * c + k * h * vx
            res.append(((c1[0] + r1 * nx, c1[1] + r1 * ny), (c2[0] + s * r2 * nx, c2[1] + s * r2 * ny)))
    return res


def choose_tangent(c1, r1, k1, c2, r2, k2):
    """Alege tangenta care atinge fiecare cerc pe partea pe care s-a dat click (fata de linia centrelor):
    click-uri de aceeasi parte -> tangenta exterioara; parti opuse -> tangenta interioara (in cruce).
    Punctele de tangenta se recalculeaza pentru ambele cercuri (nu se folosesc punctele de click)."""
    cand = tangent_lines(c1, r1, c2, r2)
    if not cand:
        return None
    vx, vy = c2[0] - c1[0], c2[1] - c1[1]
    side = lambda p, c: vx * (p[1] - c[1]) - vy * (p[0] - c[0])

    def score(t):
        bad = 0
        if r1 > 0 and side(t[0], c1) * side(k1, c1) < 0:
            bad += 1
        if r2 > 0 and side(t[1], c2) * side(k2, c2) < 0:
            bad += 1
        return bad, (math.dist(t[0], k1) if r1 > 0 else 0) + (math.dist(t[1], k2) if r2 > 0 else 0)
    t1, t2 = min(cand, key=score)
    R = lambda p: (round(p[0], 10) + 0.0, round(p[1], 10) + 0.0)
    return R(t1), R(t2)


def add_prim(msp, P, attribs=None):
    attribs = attribs or {}
    if P[0] == "L":
        return msp.add_line(P[1], P[2], dxfattribs=attribs)
    if P[5]:
        return msp.add_circle(P[1], P[2], dxfattribs=attribs)
    return msp.add_arc(P[1], P[2], P[3], P[4], dxfattribs=attribs)


def ent_attribs(e):
    return {k: e.dxf.get(k) for k in ("layer", "color", "linetype", "lineweight") if e.dxf.hasattr(k)}


def corner_geom(L1, L2, c1, c2, kind, a, b=None):
    """Fillet (kind='fillet', a=raza) sau chamfer (kind='chamfer', a/b = distante pe linia 1/2)
    intre doua segmente. c1/c2 = punctele de click (indica ce parte a fiecarei linii ramane).
    Returneaza (linie1_noua | None, linie2_noua | None, arc/tesitura | None) sau text de eroare."""
    p1, q1 = np.array(L1[1]), np.array(L1[2])
    p2, q2 = np.array(L2[1]), np.array(L2[2])
    d1, d2 = q1 - p1, q2 - p2
    n1, n2 = np.linalg.norm(d1), np.linalg.norm(d2)
    if n1 < 1e-12 or n2 < 1e-12:
        return "linie de lungime zero"
    d1, d2 = d1 / n1, d2 / n2
    cr = lambda u, v: u[0] * v[1] - u[1] * v[0]
    den = cr(d1, d2)
    if abs(den) < 1e-12:
        return "liniile sunt paralele"
    P = p1 + d1 * (cr(p2 - p1, d2) / den)
    u1 = d1 if np.dot(np.array(c1) - P, d1) >= 0 else -d1
    u2 = d2 if np.dot(np.array(c2) - P, d2) >= 0 else -d2
    f1 = max((p1, q1), key=lambda p: np.dot(p - P, u1))
    f2 = max((p2, q2), key=lambda p: np.dot(p - P, u2))
    theta = math.acos(max(-1.0, min(1.0, float(np.dot(u1, u2)))))
    if theta < 1e-9 or theta > math.pi - 1e-9:
        return "liniile sunt coliniare"
    extra = None
    if kind == "fillet":
        r = a
        if r <= 1e-12:
            T1 = T2 = P
        else:
            t = r / math.tan(theta / 2)
            T1, T2 = P + u1 * t, P + u2 * t
            bis = (u1 + u2) / np.linalg.norm(u1 + u2)
            C = P + bis * (r / math.sin(theta / 2))
            a1, a2 = _ang(C, T1), _ang(C, T2)
            if (a2 - a1) % 360 > 180:
                a1, a2 = a2, a1
            extra = ("A", (float(C[0]), float(C[1])), r, a1, a2, False)
    else:
        T1, T2 = P + u1 * a, P + u2 * (a if b is None else b)
        if np.linalg.norm(T1 - T2) > 1e-12:
            extra = ("L", tuple(map(float, T1)), tuple(map(float, T2)))
    if np.dot(f1 - P, u1) < np.linalg.norm(T1 - P) - 1e-9:
        return "prima linie e prea scurta pentru valoarea data"
    if np.dot(f2 - P, u2) < np.linalg.norm(T2 - P) - 1e-9:
        return "a doua linie e prea scurta pentru valoarea data"
    mk = lambda f, T: ("L", tuple(map(float, f)), tuple(map(float, T))) if np.linalg.norm(f - T) > 1e-12 else None
    return mk(f1, T1), mk(f2, T2), extra


# ------------------------------------------- racordare adevarata la colt (linie/arc)
_RN = lambda v: round(float(v), 10) + 0.0
_RP = lambda p: (_RN(p[0]), _RN(p[1]))


def _pt_at(A, deg):
    a = math.radians(deg)
    return (A[1][0] + A[2] * math.cos(a), A[1][1] + A[2] * math.sin(a))


def prim_branches(P, V, tol=1e-6):
    """Ramurile primitivei P care pleaca din punctul V (capat sau punct interior).
    Ramura = (primitiva ramurii, 's'/'e' = V e la inceputul/sfarsitul arcului, u = directia din V)."""
    out = []
    if P[0] == "L":
        for F in (P[1], P[2]):
            d = math.dist(F, V)
            if d > tol:
                out.append((("L", tuple(V), tuple(F)), "s", ((F[0] - V[0]) / d, (F[1] - V[1]) / d)))
        if len(out) == 2 and (math.dist(P[1], V) <= tol or math.dist(P[2], V) <= tol):
            out = out[:1]
        return out
    if P[5]:
        return []                                       # cerc complet: fara colt
    c, r, a1, a2 = P[1], P[2], P[3], P[4]
    aV = _ang(c, V)
    at_s, at_e = math.dist(_pt_at(P, a1), V) <= tol, math.dist(_pt_at(P, a2), V) <= tol
    ccw = lambda a: (-math.sin(math.radians(a)), math.cos(math.radians(a)))
    if not at_e:                                        # ramura spre sfarsit (sens trigonometric)
        out.append((("A", c, r, a1 if at_s else aV, a2, False), "s", ccw(a1 if at_s else aV)))
    if not at_s:                                        # ramura spre inceput (sens orar)
        b = a2 if at_e else aV
        u = ccw(b)
        out.append((("A", c, r, a1, b, False), "e", (-u[0], -u[1])))
    return out


def _xsect(g1, g2):
    """Intersectia a doua curbe infinite: ('l', punct, directie) sau ('c', centru, raza)."""
    if g1[0] == "c" and g2[0] == "l":
        g1, g2 = g2, g1
    if g1[0] == "l" and g2[0] == "l":
        p, u, q, v = np.array(g1[1]), np.array(g1[2]), np.array(g2[1]), np.array(g2[2])
        den = u[0] * v[1] - u[1] * v[0]
        if abs(den) < 1e-14:
            return []
        w = q - p
        t = (w[0] * v[1] - w[1] * v[0]) / den
        return [p + u * t]
    if g1[0] == "l":
        p, u, c, R = np.array(g1[1]), np.array(g1[2]), np.array(g2[1]), g2[2]
        f = p - c
        b, cc = float(np.dot(f, u)), float(np.dot(f, f)) - R * R
        D = b * b - cc
        if D < -1e-12:
            return []
        s = math.sqrt(max(D, 0.0))
        return [p + u * (-b - s), p + u * (-b + s)]
    (x0, y0), r0, (x1, y1), r1 = g1[1], g1[2], g2[1], g2[2]
    d = math.hypot(x1 - x0, y1 - y0)
    if d < 1e-12 or d > r0 + r1 + 1e-9 or d < abs(r0 - r1) - 1e-9:
        return []
    a = (r0 * r0 - r1 * r1 + d * d) / (2 * d)
    h = math.sqrt(max(r0 * r0 - a * a, 0.0))
    xm, ym = x0 + a * (x1 - x0) / d, y0 + a * (y1 - y0) / d
    return [np.array((xm + h * (y1 - y0) / d, ym - h * (x1 - x0) / d)),
            np.array((xm - h * (y1 - y0) / d, ym + h * (x1 - x0) / d))]


def fillet_branches(B1, B2, V, r):
    """Racordare de raza r intre doua ramuri care pleaca din coltul V (linie-linie, linie-arc, arc-arc).
    Returneaza (ramura1_scurtata | None, ramura2_scurtata | None, arc_racordare | None) sau text de eroare."""
    (P1, s1, u1), (P2, s2, u2) = B1, B2
    V = np.array(V, float)
    u1, u2 = np.array(u1), np.array(u2)
    if abs(u1[0] * u2[1] - u1[1] * u2[0]) < 1e-9:
        return "elementele sunt tangente sau in prelungire – nu exista colt de rotunjit"
    if r <= 0:
        return P1, P2, None

    def normal_to(u, w):
        n = np.array((-u[1], u[0]))
        return n if np.dot(n, w) > 0 else -n

    def offset(P, u, n):
        if P[0] == "L":
            return ("l", V + n * r, u)
        O = np.array(P[1])
        Rr = P[2] + r if np.dot(V - O, n) > 0 else P[2] - r
        if Rr <= 1e-9:
            return None
        return ("c", P[1], Rr)

    g1, g2 = offset(P1, u1, normal_to(u1, u2)), offset(P2, u2, normal_to(u2, u1))
    if g1 is None or g2 is None:
        return "raza este mai mare decat raza arcului (racordarea nu incape)"

    def touch(P, s, u, C):
        """Punctul de tangenta pe ramura si distanta lui fata de V (None daca e in afara ramurii)."""
        if P[0] == "L":
            F = np.array(P[2])
            t = float(np.dot(C - V, u))
            if t < -1e-9 or t > np.linalg.norm(F - V) + 1e-9:
                return None
            return V + u * t, t
        O, R = np.array(P[1]), P[2]
        w = C - O
        if np.linalg.norm(w) < 1e-12:
            return None
        T = O + w / np.linalg.norm(w) * R
        aT = _ang(P[1], T)
        d = (aT - P[3]) % 360 if s == "s" else (P[4] - aT) % 360
        if d > 360 - 1e-7:
            d = 0.0
        if d > _span(P) + 1e-7:
            return None
        return T, math.radians(d) * R

    best = None
    for C in _xsect(g1, g2):
        k1, k2 = touch(P1, s1, u1, C), touch(P2, s2, u2, C)
        if k1 and k2 and (best is None or k1[1] + k2[1] < best[0]):
            best = (k1[1] + k2[1], C, k1[0], k2[0])
    if best is None:
        return "raza prea mare – racordarea nu incape pe elementele coltului"
    _, C, T1, T2 = best

    def shorten(P, s, T):
        if P[0] == "L":
            return ("L", _RP(T), P[2]) if math.dist(T, P[2]) > 1e-9 else None
        aT = _RN(_ang(P[1], T))
        Q = ("A", P[1], P[2], aT, P[4], False) if s == "s" else ("A", P[1], P[2], P[3], aT, False)
        return Q if math.radians((Q[4] - Q[3]) % 360) * P[2] > 1e-9 else None

    a, b = _ang(C, T1), _ang(C, T2)
    mid = math.radians(a + ((b - a) % 360) / 2)
    if math.cos(mid) * (V[0] - C[0]) + math.sin(mid) * (V[1] - C[1]) < 0:
        a, b = b, a
    arc = ("A", _RP(C), r, _RN(a), _RN(b), False)
    return shorten(P1, s1, T1), shorten(P2, s2, T2), arc


def _prim_ends(P):
    if P[0] == "L":
        return [P[1], P[2]]
    return [] if P[5] else [_pt_at(P, P[3]), _pt_at(P, P[4])]


def _refillet(N1, S, N2, E, A, r):
    """Reface racordarea A (intre vecinii N1 la capatul S si N2 la capatul E) cu raza r:
    prelungeste vecinii pana la coltul virtual si racordeaza din nou, tangent."""
    def curve(N):
        if N[0] == "L":
            d = np.array(N[2], float) - np.array(N[1], float)
            return ("l", N[1], d / np.linalg.norm(d))
        return ("c", N[1], N[2])
    cands = _xsect(curve(N1), curve(N2))
    if not cands:
        return "elementele vecine racordarii nu se intersecteaza"
    mid = _pt_at(A, A[3] + _span(A) / 2)
    V = min(cands, key=lambda p: math.dist(p, mid))
    V = (float(V[0]), float(V[1]))

    def extend(N, P):
        if N[0] == "L":
            far = N[2] if math.dist(N[1], P) < math.dist(N[2], P) else N[1]
            return ("L", V, far)
        aV = _ang(N[1], V)
        if math.dist(_pt_at(N, N[3]), P) < math.dist(_pt_at(N, N[4]), P):
            return ("A", N[1], N[2], aV, N[4], False)
        return ("A", N[1], N[2], N[3], aV, False)
    B1, B2 = prim_branches(extend(N1, S), V), prim_branches(extend(N2, E), V)
    if not B1 or not B2:
        return "coltul virtual nu poate fi reconstruit"
    return fillet_branches(B1[0], B2[0], V, r)


def refillet_plan(items, c, r0, r1, tol):
    """Pentru cota R/Ø pe o racordare: arcele (c, r0) legate la ambele capete de alte elemente
    se refac tangent cu raza r1. items = [(entitate, primitive)].
    Returneaza ({id(e): [e, primitive_noi]} pentru entitatile schimbate, [(arc_vechi, arc_nou)]) sau text."""
    lists = {id(e): [e, list(p)] for e, p in items}
    ends = {}
    for e, prims in items:
        for k, P in enumerate(prims):
            for q in _prim_ends(P):
                ends.setdefault(_nkey(q), []).append((id(e), k))
    same = lambda P: P[0] == "A" and math.dist(P[1], c) <= tol and abs(P[2] - r0) <= tol
    changed, moved = set(), []
    for e, prims in items:
        for k, P in enumerate(prims):
            if P[0] != "A" or P[5] or not same(P):
                continue
            S, E = _pt_at(P, P[3]), _pt_at(P, P[4])
            nS = [x for x in ends.get(_nkey(S), []) if x != (id(e), k)]
            nE = [x for x in ends.get(_nkey(E), []) if x != (id(e), k)]
            if len(nS) != 1 or len(nE) != 1 or nS[0] == nE[0]:
                continue
            (ia, ka), (ib, kb) = nS[0], nE[0]
            N1, N2 = lists[ia][1][ka], lists[ib][1][kb]
            if N1 is None or N2 is None or same(N1) or same(N2):
                continue                                  # parte din acelasi cerc (gaura), nu racordare
            # capat de canal: semicerc intre doua linii paralele -> se schimba latimea canalului
            if N1[0] == "L" and N2[0] == "L" and abs(_span(P) - 180) < 1e-4:
                d1 = np.subtract(N1[2], N1[1]); d2 = np.subtract(N2[2], N2[1])
                if abs(d1[0] * d2[1] - d1[1] * d2[0]) < 1e-9 * np.linalg.norm(d1) * np.linalg.norm(d2):
                    far = lambda N, Q: N[2] if math.dist(N[1], Q) < math.dist(N[2], Q) else N[1]
                    F1, F2 = far(N1, S), far(N2, E)
                    cand = [x for x in ends.get(_nkey(F1), []) if x != (ia, ka)]
                    B = lists[cand[0][0]][1][cand[0][1]] if len(cand) == 1 else None
                    if not (B and B[0] == "A" and not B[5] and abs(B[2] - r0) <= tol
                            and abs(_span(B) - 180) < 1e-4 and any(math.dist(q, F2) < 1e-6 for q in _prim_ends(B))):
                        return ("arcul de 180° e capatul unui canal deschis (intre doua linii paralele); "
                                "latimea canalului depinde si de alte elemente – modificati-o cu o cota liniara")
                    dk = r1 - r0

                    def off(N):
                        a, b = np.array(N[1], float), np.array(N[2], float)
                        d = (b - a) / np.linalg.norm(b - a)
                        n = np.array((-d[1], d[0]))
                        if np.dot(a - np.array(c), n) < 0:
                            n = -n
                        return ("L", _RP(a + n * dk), _RP(b + n * dk))
                    ic, kc = cand[0]
                    newA = ("A", P[1], r1, P[3], P[4], False)
                    lists[ia][1][ka], lists[ib][1][kb] = off(N1), off(N2)
                    lists[id(e)][1][k] = newA
                    lists[ic][1][kc] = ("A", B[1], r1, B[3], B[4], False)
                    changed |= {ia, ib, ic, id(e)}
                    moved.append((P, newA))
                    continue
            res = _refillet(N1, S, N2, E, P, r1)
            if isinstance(res, str) and "prea mare" in res:
                lo, hi = 0.0, r1                          # cea mai mare raza care incape
                for _ in range(50):
                    mid = (lo + hi) / 2
                    if isinstance(_refillet(N1, S, N2, E, P, mid), str):
                        hi = mid
                    else:
                        lo = mid
                return (f"raza R{r1:g} nu incape: elementele vecine racordarii sunt prea scurte. "
                        f"Aici incape cel mult R{math.floor(lo * 1e4) / 1e4:g} (R actual {r0:g}). "
                        "Pentru mai mult, scurtati intai elementele vecine (alte racordari / linii).")
            if isinstance(res, str):
                return res
            n1, n2, arc = res
            if arc is None:
                return "raza noua nu poate fi 0"
            lists[ia][1][ka], lists[ib][1][kb], lists[id(e)][1][k] = n1, n2, arc
            changed |= {ia, ib, id(e)}
            moved.append((P, arc))
    return {i: lists[i] for i in changed}, moved


# ------------------------------------------- constrangeri automate de tangenta
def tangent_links(items, tol=1e-6):
    """Liniile tangente la cercuri/arce: [(A, B, capat_A, capat_B)], capat = (primitiva_cerc, parte) sau None.
    parte = de ce parte a dreptei orientate A->B se afla centrul (+1 stanga, -1 dreapta)."""
    circ = {}
    for _, prims in items:
        for P in prims:
            if P[0] == "A" and P[2] > 1e-9:
                circ.setdefault((_nkey(P[1]), round(P[2], 6)), P)
    if not circ:
        return []
    C = list(circ.values())
    cx = np.array([P[1][0] for P in C]); cy = np.array([P[1][1] for P in C]); cr = np.array([P[2] for P in C])
    links = []
    for _, prims in items:
        for P in prims:
            if P[0] != "L":
                continue
            A, B = P[1], P[2]
            L = math.dist(A, B)
            if L < 1e-9:
                continue
            d = ((B[0] - A[0]) / L, (B[1] - A[1]) / L)
            ends = []
            for E in (A, B):
                ex, ey = E[0] - cx, E[1] - cy
                on = np.abs(np.hypot(ex, ey) - cr) < tol * np.maximum(1, cr)
                perp = np.abs(d[0] * ex + d[1] * ey) < 1e-6 * np.maximum(1, cr)
                idx = np.where(on & perp)[0]
                if len(idx):
                    Q = C[int(idx[0])]
                    side = 1 if d[0] * (Q[1][1] - E[1]) - d[1] * (Q[1][0] - E[0]) > 0 else -1
                    ends.append((Q, side))
                else:
                    ends.append(None)
            if ends[0] or ends[1]:
                links.append((A, B, ends[0], ends[1]))
    return links


def _side(u, T, c):
    return 1 if u[0] * (c[1] - T[1]) - u[1] * (c[0] - T[0]) > 0 else -1


def tangent_cc(c1, r1, s1, c2, r2, s2, near1, near2):
    """Tangenta T1->T2 la doua cercuri, cu centrele de partile s1, s2 ale dreptei (cea mai apropiata de near)."""
    dx, dy = c2[0] - c1[0], c2[1] - c1[1]
    d = math.hypot(dx, dy)
    if d < 1e-12:
        return None
    phi = math.atan2(dy, dx)
    best = None
    for o1 in (1, -1):
        for o2 in (1, -1):
            k = (o2 * r2 - o1 * r1) / d
            if abs(k) > 1 + 1e-12:
                continue
            a = math.acos(max(-1.0, min(1.0, k)))
            for th in (phi + a, phi - a):
                n = (math.cos(th), math.sin(th))
                T1 = (c1[0] - o1 * r1 * n[0], c1[1] - o1 * r1 * n[1])
                T2 = (c2[0] - o2 * r2 * n[0], c2[1] - o2 * r2 * n[1])
                L = math.dist(T1, T2)
                if L < 1e-9:
                    continue
                u = ((T2[0] - T1[0]) / L, (T2[1] - T1[1]) / L)
                if (r1 > 1e-9 and _side(u, T1, c1) != s1) or (r2 > 1e-9 and _side(u, T2, c2) != s2):
                    continue
                sc = math.dist(T1, near1) + math.dist(T2, near2)
                if best is None or sc < best[0]:
                    best = (sc, T1, T2)
    return (best[1], best[2]) if best else None


def tangent_pc(F, c, r, s, at_start, near):
    """Punctul de tangenta pe cercul (c, r) al dreptei prin F; at_start = tangenta e la inceputul liniei."""
    D = math.dist(F, c)
    if D <= r + 1e-12:
        return None
    base = math.atan2(F[1] - c[1], F[0] - c[0])
    a = math.acos(r / D)
    best = None
    for ang in (base + a, base - a):
        T = (c[0] + r * math.cos(ang), c[1] + r * math.sin(ang))
        L = math.dist(T, F)
        u = ((F[0] - T[0]) / L, (F[1] - T[1]) / L) if at_start else ((T[0] - F[0]) / L, (T[1] - F[1]) / L)
        if _side(u, T, c) != s:
            continue
        if best is None or math.dist(T, near) < best[0]:
            best = (math.dist(T, near), T)
    return best[1] if best else None


def _seg_ends(P):
    if P[0] == "L":
        return tuple(P[1]), tuple(P[2]), 0.0
    return _pt_at(P, P[3]), _pt_at(P, P[4]), math.tan(math.radians(_span(P)) / 4)


def prims_to_chains(prims, tol=1e-6):
    """Grupeaza primitivele (in ordine) in lanturi continue orientate: [(start, end, bulge), ...]."""
    near = lambda p, q: math.dist(p, q) <= tol
    chains, cur = [], None
    for P in prims:
        if P is None:
            continue
        s, e, b = _seg_ends(P)
        if cur:
            last = cur[-1][1]
            if near(s, last):
                cur.append((s, e, b)); continue
            if near(e, last):
                cur.append((e, s, -b)); continue
            if len(cur) == 1:
                s0, e0, b0 = cur[0]
                if near(s, s0) or near(e, s0):
                    cur[0] = (e0, s0, -b0)
                    cur.append((s, e, b) if near(s, s0) else (e, s, -b)); continue
            chains.append(cur)
        cur = [(s, e, b)]
    if cur:
        chains.append(cur)
    if len(chains) > 1 and near(chains[-1][-1][1], chains[0][0][0]):
        chains[0] = chains.pop() + chains[0]
    return chains


# ------------------------------------------------------------ offset de contur (cu semn)
def order_segments(prims, nd=4):
    """Primitive (L / A, fara cercuri intregi) -> lant orientat [{'k','s','e','c','R','ccw'}], inchis?
    Returneaza None daca primitivele nu formeaza un singur lant simplu."""
    segs = []
    for P in prims:
        if P[0] == "L":
            segs.append({"k": "L", "s": tuple(P[1][:2]), "e": tuple(P[2][:2])})
        else:
            if P[5]:
                return None
            segs.append({"k": "A", "s": _pt_at(P, P[3]), "e": _pt_at(P, P[4]), "c": tuple(P[1][:2]),
                         "R": P[2], "ccw": True})
    if not segs:
        return None
    K = lambda q: _key(q, nd)
    ends = {}
    for i, g in enumerate(segs):
        ends.setdefault(K(g["s"]), []).append(i)
        ends.setdefault(K(g["e"]), []).append(i)
    if any(len(v) > 2 for v in ends.values()):
        return None                                           # ramificatie
    free = [k for k, v in ends.items() if len(v) == 1]
    if len(free) not in (0, 2):
        return None
    flip = lambda g: dict(g, s=g["e"], e=g["s"], ccw=not g.get("ccw", True))
    if free:
        i0 = ends[free[0]][0]
        g = segs[i0] if K(segs[i0]["s"]) == free[0] else flip(segs[i0])
    else:
        i0, g = 0, segs[0]
    out, used = [g], {i0}
    while len(used) < len(segs):
        nxt = [i for i in ends.get(K(out[-1]["e"]), []) if i not in used]
        if not nxt:
            return None                                       # mai multe lanturi
        i = nxt[0]
        h = segs[i] if K(segs[i]["s"]) == K(out[-1]["e"]) else flip(segs[i])
        out.append(h)
        used.add(i)
    closed = not free and K(out[-1]["e"]) == K(out[0]["s"])
    return out, closed


def _arc_theta(g):
    a = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0])
    b = math.atan2(g["e"][1] - g["c"][1], g["e"][0] - g["c"][0])
    t = (b - a) % (2 * math.pi) if g["ccw"] else (a - b) % (2 * math.pi)
    return t if t > 1e-12 else 2 * math.pi


def _seg_bulge(g):
    if g["k"] == "L":
        return 0.0
    t = math.tan(_arc_theta(g) / 4)
    return t if g["ccw"] else -t


def chain_area(segs):
    """Aria cu semn (CCW > 0) a lantului inchis imaginar intre capete; arcele contribuie cu segmentul lor."""
    A = 0.0
    for g in segs:
        (x1, y1), (x2, y2) = g["s"], g["e"]
        A += x1 * y2 - x2 * y1
    A /= 2
    if segs[-1]["e"] != segs[0]["s"]:
        (x1, y1), (x2, y2) = segs[-1]["e"], segs[0]["s"]
        A += (x1 * y2 - x2 * y1) / 2
    for g in segs:
        if g["k"] == "A":
            t = _arc_theta(g)
            A += (1 if g["ccw"] else -1) * g["R"] ** 2 / 2 * (t - math.sin(t))
    return A


def offset_chain(segs, closed, d):
    """Offset al lantului: d > 0 = spre exterior, d < 0 = spre interior (la lanturi deschise, exteriorul
    formei inchise imaginar intre capete; la o linie dreapta: + = in sus / la dreapta).
    -> lista de segmente noi sau mesaj de eroare."""
    A = chain_area(segs)
    scale = max(max(abs(v) for g in segs for q in (g["s"], g["e"]) for v in q), 1.0)
    if abs(A) > 1e-9 * scale * scale:
        delta = -d if A > 0 else d                 # deplasare spre STANGA sensului de parcurgere
    else:                                          # lant drept: + = normala cu y > 0 (sau x > 0)
        (x1, y1), (x2, y2) = segs[0]["s"], segs[0]["e"]
        L = math.hypot(x2 - x1, y2 - y1) or 1.0
        nl = (-(y2 - y1) / L, (x2 - x1) / L)
        up = nl[1] > 1e-12 or (abs(nl[1]) <= 1e-12 and nl[0] > 0)
        delta = d if up else -d
    new, collapsed = [], 0
    for g in segs:
        if g["k"] == "L":
            (x1, y1), (x2, y2) = g["s"], g["e"]
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 1e-12:
                continue
            n = (-(y2 - y1) / L * delta, (x2 - x1) / L * delta)
            new.append({"k": "L", "s": (x1 + n[0], y1 + n[1]), "e": (x2 + n[0], y2 + n[1]),
                        "o": g, "V0": g["s"], "V1": g["e"]})
        else:
            R2 = g["R"] - delta if g["ccw"] else g["R"] + delta
            if R2 <= 1e-9:
                # racordarea mai mica decat distanta dispare (ca in orice CAD): vecinii se unesc la
                # intersectia lor, coltul devine ascutit (ex. R0,02 la offset -0,15)
                collapsed += 1
                continue
            c = g["c"]
            f = lambda q: (c[0] + (q[0] - c[0]) * R2 / g["R"], c[1] + (q[1] - c[1]) * R2 / g["R"])
            new.append({"k": "A", "s": f(g["s"]), "e": f(g["e"]), "c": c, "R": R2, "ccw": g["ccw"],
                        "o": g, "V0": g["s"], "V1": g["e"], "t0": _arc_theta(g)})
    if not new:
        return ("distanta prea mare: toate arcele conturului ar disparea" if collapsed
                else "conturul nu are elemente")
    if collapsed and not closed:
        # la un lant deschis, un arc disparut de la capat nu are vecin de unit
        if segs[0]["k"] == "A" and new[0]["o"] is not segs[0] or \
                segs[-1]["k"] == "A" and new[-1]["o"] is not segs[-1]:
            return "distanta prea mare: arcul de la capatul lantului ar disparea (raza ≤ 0)"
    geo = lambda g: ("l", g["s"], np.subtract(g["e"], g["s"]) / max(math.dist(g["s"], g["e"]), 1e-300)) \
        if g["k"] == "L" else ("c", g["c"], g["R"])
    joins = range(len(new)) if closed else range(len(new) - 1)
    extra = {}
    for i in joins:
        a, b = new[i], new[(i + 1) % len(new)]
        if math.dist(a["e"], b["s"]) < 1e-9:
            continue
        V = a["V1"]
        xs = _xsect(geo(a), geo(b))
        if xs:
            X = min(xs, key=lambda q: math.dist(q, V))
            if math.dist(X, V) <= abs(d) * 50 + 1e-9:
                a["e"] = b["s"] = (float(X[0]), float(X[1]))
                continue
        # fara intersectie utila: colt rotunjit in jurul varfului original
        ccw = (a["e"][0] - V[0]) * (b["s"][1] - V[1]) - (a["e"][1] - V[1]) * (b["s"][0] - V[0]) > 0
        extra[i] = {"k": "A", "s": a["e"], "e": b["s"], "c": tuple(V), "R": abs(delta), "ccw": ccw}
    out = []
    for i, g in enumerate(new):
        if g["k"] == "L":
            o = g["o"]
            if np.dot(np.subtract(g["e"], g["s"]), np.subtract(o["e"], o["s"])) <= 1e-12:
                return "distanta prea mare: o latura a conturului ar disparea sau s-ar intoarce"
        else:
            if _arc_theta(g) - g["t0"] > math.pi + 1e-9 or _arc_theta(g) < 1e-9:
                return "distanta prea mare: un arc al conturului ar disparea"
        out.append(g)
        if i in extra:
            out.append(extra[i])
    return out


def segs_to_chain(segs):
    return [(g["s"], g["e"], _seg_bulge(g)) for g in segs]


def segs_xy(segs, n=40):
    xs, ys = [], []
    for g in segs:
        if g["k"] == "L":
            xs += [g["s"][0], g["e"][0]]
            ys += [g["s"][1], g["e"][1]]
        else:
            a = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0])
            t = _arc_theta(g) * (1 if g["ccw"] else -1)
            for k in range(n + 1):
                u = a + t * k / n
                xs.append(g["c"][0] + g["R"] * math.cos(u))
                ys.append(g["c"][1] + g["R"] * math.sin(u))
        xs.append(np.nan)
        ys.append(np.nan)
    return xs, ys


def chain_items(chains, typ, attribs, tol=1e-6):
    """Lanturi -> elemente pentru App.replace_entities: polilinie (tip original) sau linie/arc singular."""
    from ezdxf.math import bulge_to_arc
    out = []
    for ch in chains:
        if len(ch) == 1:
            s, e, b = ch[0]
            if abs(b) < 1e-12:
                out.append((("L", _RP(s), _RP(e)), attribs))
            else:
                c, a1, a2, R = bulge_to_arc(s, e, b)
                out.append((("A", _RP(c), _RN(R), _RN(math.degrees(a1) % 360), _RN(math.degrees(a2) % 360),
                             False), attribs))
            continue
        closed = math.dist(ch[-1][1], ch[0][0]) <= tol
        pts = [(*_RP(s), _RN(b)) for s, e, b in ch]
        if not closed:
            pts.append((*_RP(ch[-1][1]), 0.0))
        out.append((("POLY", typ, pts, closed), attribs))
    return out


def prim_xy(P, n=60):
    if P[0] == "L":
        return [P[1][0], P[2][0]], [P[1][1], P[2][1]]
    c, r = P[1], P[2]
    a1 = P[3]
    a2 = a1 + _span(P)
    t = np.radians(np.linspace(a1, a2, n))
    return list(c[0] + r * np.cos(t)), list(c[1] + r * np.sin(t))


def prims_bbox(prims):
    """Gabaritul EXACT al primitivelor (x0, y0, x1, y1): la arce / cercuri capetele + punctele de cadran
    (0, 90, 180, 270°) care cad pe arc - nu un poligon aproximativ. None daca nu exista primitive."""
    xs, ys = [], []
    for P in prims:
        if P[0] == "L":
            xs += [P[1][0], P[2][0]]
            ys += [P[1][1], P[2][1]]
            continue
        pts = [_pt_at(P, P[3]), _pt_at(P, P[3] + _span(P))]
        pts += [_pt_at(P, q) for q in (0.0, 90.0, 180.0, 270.0) if on_arc(P, q)]
        xs += [p[0] for p in pts]
        ys += [p[1] for p in pts]
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def mirror_entity(msp, e, A, B):
    """Copie oglindita a lui e fata de dreapta AB. Returneaza lista entitatilor noi."""
    from ezdxf.math import Matrix44
    ax_, ay_ = A
    phi = math.atan2(B[1] - ay_, B[0] - ax_)
    cs, sn = math.cos(2 * phi), math.sin(2 * phi)

    def refl(p):
        x, y = p[0] - ax_, p[1] - ay_
        return (round(ax_ + x * cs + y * sn, 10) + 0.0, round(ay_ + x * sn - y * cs, 10) + 0.0)

    t = e.dxftype()
    at = ent_attribs(e)
    phid = math.degrees(phi)
    if t == "LINE":
        return [msp.add_line(refl(e.dxf.start), refl(e.dxf.end), dxfattribs=at)]
    if t == "CIRCLE":
        return [msp.add_circle(refl(e.dxf.center), e.dxf.radius, dxfattribs=at)]
    if t == "ARC":
        return [msp.add_arc(refl(e.dxf.center), e.dxf.radius, (2 * phid - e.dxf.end_angle) % 360,
                            (2 * phid - e.dxf.start_angle) % 360, dxfattribs=at)]
    if t == "POINT":
        return [msp.add_point(refl(e.dxf.location), dxfattribs=at)]
    if t == "LWPOLYLINE":
        pts = [(*refl((x, y)), s, w, -b) for x, y, s, w, b in e.get_points("xyseb")]
        return [msp.add_lwpolyline(pts, format="xyseb", close=e.closed, dxfattribs=at)]
    if t == "POLYLINE":
        out = []
        for P in ent_prims(e):
            if P[0] == "L":
                out.append(msp.add_line(refl(P[1]), refl(P[2]), dxfattribs=at))
            else:
                out.append(add_prim(msp, ("A", refl(P[1]), P[2], (2 * phid - P[4]) % 360,
                                          (2 * phid - P[3]) % 360, P[5]), at))
        return out
    m = Matrix44.chain(Matrix44.translate(-ax_, -ay_, 0), Matrix44.z_rotate(-phi), Matrix44.scale(1, -1, 1),
                       Matrix44.z_rotate(phi), Matrix44.translate(ax_, ay_, 0))
    c = e.copy()
    msp.add_entity(c)
    c.transform(m)
    clean_entity(c)
    return [c]


def clean_entity(e, nd=10):
    """Rotunjeste coordonatele la nd zecimale (elimina zgomotul numeric dupa rotiri/oglindiri)."""
    R = lambda v: round(v, nd) + 0.0
    RP = lambda p: (R(p[0]), R(p[1]), R(p[2]) if len(p) > 2 else 0.0)
    try:
        t = e.dxftype()
        if t == "LINE":
            e.dxf.start, e.dxf.end = RP(e.dxf.start), RP(e.dxf.end)
        elif t in ("CIRCLE", "ARC"):
            e.dxf.center = RP(e.dxf.center)
            if t == "ARC":
                e.dxf.start_angle, e.dxf.end_angle = R(e.dxf.start_angle % 360), R(e.dxf.end_angle % 360)
        elif t == "POINT":
            e.dxf.location = RP(e.dxf.location)
        elif t == "LWPOLYLINE":
            e.set_points([(R(x), R(y), s, w, b) for x, y, s, w, b in e.get_points("xyseb")], format="xyseb")
    except Exception:
        pass


# ---------------------------------------------------- cote parametrice
DIM_PTS = ("defpoint", "defpoint2", "defpoint3", "defpoint4", "defpoint5")


def line_x(P1, P2):
    """Intersectia dreptelor-suport a doua segmente (None daca sunt paralele)."""
    (a, b), (c, d) = (P1[1], P1[2]), (P2[1], P2[2])
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-12 * max(1.0, math.hypot(*r) * math.hypot(*s)):
        return None
    t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / den
    return (a[0] + t * r[0], a[1] + t * r[1])


def angle_rays(P1, P2, loc):
    """Cota unghiulara intre doua linii: alege sectorul (<180°) in care se afla `loc`.
    Returneaza (varf, punct pe raza 1, punct pe raza 2, unghi in grade) cu masurarea in sens
    trigonometric de la raza 1 la raza 2, sau None daca liniile sunt paralele."""
    V = line_x(P1, P2)
    if V is None:
        return None
    unit = lambda P: (lambda dx, dy, L: (dx / L, dy / L))(P[2][0] - P[1][0], P[2][1] - P[1][1],
                                                         math.hypot(P[2][0] - P[1][0], P[2][1] - P[1][1]))
    d1, d2 = unit(P1), unit(P2)
    w = (loc[0] - V[0], loc[1] - V[1])
    cr = lambda a, b: a[0] * b[1] - a[1] * b[0]
    best = None
    for s1 in (1, -1):
        for s2 in (1, -1):
            r1, r2 = (d1[0] * s1, d1[1] * s1), (d2[0] * s2, d2[1] * s2)
            c12 = cr(r1, r2)
            if cr(r1, w) * c12 >= 0 and cr(w, r2) * c12 >= 0:
                best = (r1, r2) if c12 > 0 else (r2, r1)
    if best is None:
        best = (d1, d2) if cr(d1, d2) > 0 else (d2, d1)
    r1, r2 = best

    def ray_pt(r):
        for P in (P1, P2):
            ends = [P[1], P[2]]
            if abs(cr((P[2][0] - P[1][0], P[2][1] - P[1][1]), r)) < 1e-9 * math.dist(P[1], P[2]):
                t = max((q[0] - V[0]) * r[0] + (q[1] - V[1]) * r[1] for q in ends)
                if t > 1e-9:
                    return (V[0] + r[0] * t, V[1] + r[1] * t)
        L = max(math.hypot(*w), 1.0) * 0.6
        return (V[0] + r[0] * L, V[1] + r[1] * L)
    ang = math.degrees(math.atan2(cr(r1, r2), r1[0] * r2[0] + r1[1] * r2[1])) % 360
    return V, ray_pt(r1), ray_pt(r2), ang


def ang_value(V, p1, p2):
    """Unghiul masurat trigonometric de la V->p1 la V->p2, in grade (0..360)."""
    return (math.degrees(math.atan2(p2[1] - V[1], p2[0] - V[0]) - math.atan2(p1[1] - V[1], p1[0] - V[0]))) % 360


def ent_points(e):
    """Punctele caracteristice ale unei entitati (pentru intindere / stretch)."""
    t = e.dxftype()
    try:
        if t == "LINE":
            return [e.dxf.start, e.dxf.end]
        if t == "LWPOLYLINE":
            return [(x, y) for x, y in e.get_points("xy")]
        if t == "POLYLINE":
            return [v.dxf.location for v in e.vertices]
        if t in ("CIRCLE", "ARC", "ELLIPSE"):
            return [e.dxf.center]
        if t == "POINT":
            return [e.dxf.location]
        if t in ("TEXT", "MTEXT", "INSERT"):
            return [e.dxf.insert]
        if t == "DIMENSION":
            return [e.dxf.get(a) for a in DIM_PTS if e.dxf.hasattr(a)]
    except Exception:
        pass
    return []


def map_entity(e, fn):
    """Aplica fn((x,y)) -> (x,y) pe toate punctele caracteristice ale lui e."""
    t = e.dxftype()
    F = lambda p: (*fn((p[0], p[1])), p[2] if len(p) > 2 else 0.0)
    if t == "LINE":
        e.dxf.start, e.dxf.end = F(e.dxf.start), F(e.dxf.end)
    elif t == "LWPOLYLINE":
        e.set_points([(*fn((x, y)), s, w, b) for x, y, s, w, b in e.get_points("xyseb")], format="xyseb")
    elif t == "POLYLINE":
        for v in e.vertices:
            v.dxf.location = F(v.dxf.location)
    elif t in ("CIRCLE", "ARC", "ELLIPSE"):
        e.dxf.center = F(e.dxf.center)
    elif t == "POINT":
        e.dxf.location = F(e.dxf.location)
    elif t in ("TEXT", "MTEXT", "INSERT"):
        e.dxf.insert = F(e.dxf.insert)
        if t == "TEXT" and e.dxf.hasattr("align_point"):
            e.dxf.align_point = F(e.dxf.align_point)
    elif t == "DIMENSION":
        for a in DIM_PTS:
            if e.dxf.hasattr(a):
                e.dxf.set(a, F(e.dxf.get(a)))


def _nkey(p):
    return (round(p[0], 5) + 0.0, round(p[1], 5) + 0.0)


def _akey(P):
    return (_nkey(P[1]), round(P[2], 6), round(P[3] % 360, 5), round(P[4] % 360, 5), P[5])


LOCK_APPID = "DXFMGR"


def is_locked(dim):
    """Cota impusa (blocata): nu se modifica atunci cand se editeaza alte cote."""
    try:
        return dim.has_xdata(LOCK_APPID) and any(t.value == "IMPUSA" for t in dim.get_xdata(LOCK_APPID))
    except Exception:
        return False


def set_locked(doc, dim, flag):
    if flag:
        if LOCK_APPID not in doc.appids:
            doc.appids.new(LOCK_APPID)
        dim.set_xdata(LOCK_APPID, [(1000, "IMPUSA")])
    elif dim.has_xdata(LOCK_APPID):
        dim.discard_xdata(LOCK_APPID)


def stretch_prep(msp):
    """Geometria pentru intindere: noduri (capete), arce rigide si linii elastice."""
    pts, arcs, lines = {}, [], []
    for e in msp:
        if e.dxftype() not in ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE"):
            continue
        try:
            prims = ent_prims(e)
        except Exception:
            continue
        for P in prims:
            if P[0] == "L":
                q = [P[1], P[2]]
                lines.append(P)
            else:
                q = [] if P[5] else [_pt_at(P, P[3]), _pt_at(P, P[4])]
                arcs.append((P, [_nkey(p) for p in q]))
            for p in q:
                pts.setdefault(_nkey(p), p)
    return pts, arcs, lines


def stretch_plan(msp, moves, tol, prep=None):
    """Plan de intindere care pastreaza profilul coerent.
    moves = [(punct mobil, directie exterioara, distanta)].
    Liniile sunt elastice (capetele se muta separat); arcele si cercurile sunt rigide: un arc se muta
    INTREG daca un capat sau centrul lui e in zona mobila, iar capetele lui antreneaza liniile legate.
    Returneaza (deplasare pe nod {cheie: (dx,dy)}, deplasare pe arc {cheie_arc: (dx,dy)})."""
    def rshift(p):
        sx = sy = 0.0
        for pm, uo, d in moves:
            if (p[0] - pm[0]) * uo[0] + (p[1] - pm[1]) * uo[1] >= -tol:
                sx, sy = sx + uo[0] * d, sy + uo[1] * d
        return sx, sy
    nz = lambda v: abs(v[0]) > 1e-15 or abs(v[1]) > 1e-15
    pts, arcs, _ = prep or stretch_prep(msp)
    node = {k: rshift(p) for k, p in pts.items()}
    arc_sh = {}
    for _ in range(200):                                   # propagare prin lanturi de arce
        changed = False
        for P, ks in arcs:
            ak = _akey(P)
            s = arc_sh.get(ak)
            if s is None:
                cands = [node[k] for k in ks if nz(node[k])] + [rshift(P[1])]
                s = next((c for c in cands if nz(c)), None)
                if s is None:
                    continue
                arc_sh[ak] = s
                changed = True
            for k in ks:
                if node[k] != s:
                    node[k] = s
                    changed = True
        if not changed:
            break
    for P, ks in arcs:                                     # centrele arcelor mutate (pentru cote Ø/R)
        s = arc_sh.get(_akey(P))
        if s:
            node.setdefault(_nkey(P[1]), s)
    return node, arc_sh


def dim_geom(dim):
    """Tipul cotei si geometria ei: dict(kind, value, p1, p2, u) sau (center, r)."""
    t = dim.dimtype & 7
    if t == 5:                                             # unghiulara prin 3 puncte (varf + 2 raze)
        c, a, b = dim.dxf.defpoint4, dim.dxf.defpoint2, dim.dxf.defpoint3
        V, p1, p2 = (c.x, c.y), (a.x, a.y), (b.x, b.y)
        return dict(kind="unghiulara", linear=False, angular=True, value=ang_value(V, p1, p2),
                    vertex=V, p1=p1, p2=p2, center=None, r=None)
    if t == 2:                                             # unghiulara intre 2 linii (din alte programe)
        try:
            val = dim.get_measurement()
        except Exception:
            val = 0.0
        return dict(kind="unghiulara", linear=False, angular=True, value=val, vertex=None,
                    p1=None, p2=None, center=None, r=None)
    if t in (0, 1):
        p1, p2 = dim.dxf.defpoint2, dim.dxf.defpoint3
        if t == 0:
            a = math.radians(dim.dxf.get("angle", 0.0))
            u = (math.cos(a), math.sin(a))
        else:
            L = math.hypot(p2.x - p1.x, p2.y - p1.y) or 1.0
            u = ((p2.x - p1.x) / L, (p2.y - p1.y) / L)
        val = abs((p2.x - p1.x) * u[0] + (p2.y - p1.y) * u[1])
        kind = "aliniata" if t == 1 else ("orizontala" if abs(u[1]) < 1e-9 else
                                          "verticala" if abs(u[0]) < 1e-9 else "liniara rotita")
        return dict(kind=kind, linear=True, value=val, p1=(p1.x, p1.y), p2=(p2.x, p2.y), u=u)
    if t in (3, 4):
        a, b = dim.dxf.defpoint, dim.dxf.defpoint4
        if t == 3:
            c = ((a.x + b.x) / 2, (a.y + b.y) / 2)
            r = math.hypot(b.x - a.x, b.y - a.y) / 2
            return dict(kind="diametru", linear=False, value=2 * r, center=c, r=r)
        r = math.hypot(b.x - a.x, b.y - a.y)
        return dict(kind="raza", linear=False, value=r, center=(a.x, a.y), r=r)
    return dict(kind="nesuportata", linear=False, value=dim.get_measurement() if hasattr(dim, "get_measurement")
                else 0.0, center=None, r=None)


def arc_3p(p1, p2, p3):
    """Arc prin 3 puncte (start, punct pe arc, final) -> (centru, raza, unghi_start, unghi_final)
    in sens trigonometric, cum cere DXF. None daca punctele sunt coliniare."""
    (x1, y1), (x2, y2), (x3, y3) = p1, p2, p3
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    if abs(d) < 1e-12:
        return None
    s1, s2, s3 = x1 * x1 + y1 * y1, x2 * x2 + y2 * y2, x3 * x3 + y3 * y3
    cx = (s1 * (y2 - y3) + s2 * (y3 - y1) + s3 * (y1 - y2)) / d
    cy = (s1 * (x3 - x2) + s2 * (x1 - x3) + s3 * (x2 - x1)) / d
    r = math.hypot(x1 - cx, y1 - cy)
    ang = lambda x, y: math.degrees(math.atan2(y - cy, x - cx)) % 360
    a1, am, a3 = ang(x1, y1), ang(x2, y2), ang(x3, y3)
    span = (a3 - a1) % 360
    if (am - a1) % 360 <= span:        # punctul din mijloc e pe drumul trigonometric 1 -> 3
        return (cx, cy), r, a1, a3
    return (cx, cy), r, a3, a1


# ============================================================ roata dintata (evolventa)
def _bulge(C, P, Q):
    """Bulge pentru arcul mic de la P la Q cu centrul C (pozitiv = trigonometric)."""
    a1 = math.atan2(P[1] - C[1], P[0] - C[0])
    a2 = math.atan2(Q[1] - C[1], Q[0] - C[0])
    d = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
    return math.tan(d / 4)


def inv_fn(a):
    return math.tan(a) - a


def gear_data(m, z, alpha_deg=20.0, x=0.0, ha=1.0, hf=1.25):
    a = math.radians(alpha_deg)
    d = m * z
    db = d * math.cos(a)
    da = d + 2 * m * (ha + x)
    df = d - 2 * m * (hf - x)
    k = max(2, int(round(z * alpha_deg / 180.0 + 0.5)))
    Wk = m * math.cos(a) * (math.pi * (k - 0.5) + z * inv_fn(a)) + 2 * x * m * math.sin(a)
    zmin = 2 * (ha - x) / math.sin(a) ** 2
    return dict(d=d, db=db, da=da, df=df, p=math.pi * m, k=k, Wk=Wk, zmin=zmin,
                s=m * (math.pi / 2 + 2 * x * math.tan(a)))


def gear_profile(m, z, alpha_deg=20.0, x=0.0, ha=1.0, hf=1.25, rho_f=0.38, npts=30, rot_deg=0.0):
    """Profil exterior de roata dintata cilindrica cu dinti drepti, centrul in origine.
    Returneaza (varfuri [(x, y, bulge)], avertismente). Flancuri: evolventa (puncte);
    cap, fund si racordare la picior: arce reale. Sub cercul de baza flancul continua radial."""
    if m <= 0:
        raise ValueError("modulul trebuie > 0")
    if z < 3 or z != int(z):
        raise ValueError("numarul de dinti trebuie intreg ≥ 3")
    z = int(z)
    npts = max(5, int(npts))
    a = math.radians(alpha_deg)
    if not 5 <= alpha_deg <= 40:
        raise ValueError("unghiul de presiune trebuie intre 5° si 40°")
    rp = m * z / 2
    rb = rp * math.cos(a)
    ra = rp + m * (ha + x)
    rf = rp - m * (hf - x)
    if rf <= 0:
        raise ValueError("diametrul de picior ar fi ≤ 0")
    if ra <= rb:
        raise ValueError("cercul de cap e sub cercul de baza")
    psi = (math.pi / 2 + 2 * x * math.tan(a)) / z          # jumatatea grosimii dintelui pe divizare [rad]
    th = lambda r: psi + inv_fn(a) - inv_fn(math.acos(min(1.0, rb / r)))
    half = math.pi / z
    warn = []
    if th(ra) <= 0:
        raise ValueError("dinte ascutit (varful dispare) – micsorati x sau ha*")
    if th(ra) * 2 * ra < 0.2 * m:
        warn.append(f"varf foarte subtire: sa = {2 * ra * th(ra):.3f} mm")
    r0 = max(rb, rf)
    if th(r0) >= half:
        raise ValueError("dintii se suprapun la picior – verificati x / hf*")
    gd = gear_data(m, z, alpha_deg, x, ha, hf)
    if z < gd["zmin"] - 1e-9:
        warn.append(f"z < z_min = {gd['zmin']:.1f}: roata reala ar fi subtaiata; profilul generat "
                    "nu modeleaza subtaierea")
    rho = 0.0
    if rf < rb:
        thb = th(rb)
        beta = half - thb
        rmax1 = (rb * rb - rf * rf) / (2 * rf)
        rmax2 = rf * math.sin(beta) / (1 - math.sin(beta)) if 0 < beta < math.pi / 2 else 0.0
        rho = max(0.0, min(rho_f * m, rmax1, rmax2))
        if rho < rho_f * m - 1e-9:
            warn.append(f"raza de racordare redusa la {rho:.4f} mm (nu incape {rho_f * m:.4f})")
        if rho > 1e-9:
            dline = math.sqrt(rf * rf + 2 * rf * rho)
            thc = thb + math.asin(rho / (rf + rho))
        else:
            dline, thc = rf, thb
    t0 = math.tan(math.acos(min(1.0, rb / r0)))
    ta = math.tan(math.acos(rb / ra))
    rs = [rb * math.sqrt(1 + (t0 + (ta - t0) * i / (npts - 1)) ** 2) for i in range(npts)]
    rs[0], rs[-1] = r0, ra
    rot = math.radians(rot_deg)
    R = lambda v: round(v, 10) + 0.0
    P = lambda r, ang: (R(r * math.cos(ang)), R(r * math.sin(ang)))
    V = []                                                   # [x, y, bulge]
    step = 2 * math.pi / z
    for k in range(z):
        phi = rot + k * step
        nxt = phi + step
        # --- partea din stanga (sens orar) a dintelui: racordare + linie radiala
        if rf < rb:
            if rho > 1e-9:
                A, B = P(rf, phi - thc), P(dline, phi - thb)
                V.append([*A, _bulge(P(rf + rho, phi - thc), A, B)])
                V.append([*B, 0.0])
            else:
                V.append([*P(rf, phi - thb), 0.0])
        # --- flancul urcator
        for r in rs:
            V.append([*P(r, phi - th(r)), 0.0])
        V[-1][2] = _bulge((0, 0), P(ra, phi - th(ra)), P(ra, phi + th(ra)))      # arcul de cap
        # --- flancul coborator
        for r in reversed(rs):
            V.append([*P(r, phi + th(r)), 0.0])
        # --- racordare + fundul golului pana la dintele urmator
        if rf < rb:
            if rho > 1e-9:
                B, A = P(dline, phi + thb), P(rf, phi + thc)
                V.append([*B, _bulge(P(rf + rho, phi + thc), B, A)])
                V.append([*A, _bulge((0, 0), A, P(rf, nxt - thc))])
            else:
                A = P(rf, phi + thb)
                V.append([*A, _bulge((0, 0), A, P(rf, nxt - thb))])
        else:
            V[-1][2] = _bulge((0, 0), V[-1][:2], P(rf, nxt - th(rf)))
    # elimina varfurile duble consecutive (ex. linie radiala de lungime zero)
    out = []
    for v in V:
        if out and math.dist(out[-1][:2], v[:2]) < 1e-9:
            out[-1][2] = v[2] if v[2] else out[-1][2]
            continue
        out.append(v)
    if math.dist(out[0][:2], out[-1][:2]) < 1e-9:
        out.pop()
    return [tuple(v) for v in out], warn


def flank_deviation(m, z, alpha_deg, x, ha, hf, npts):
    """Abaterea maxima coarda–evolventa pentru numarul de puncte ales [mm]."""
    a = math.radians(alpha_deg)
    rp = m * z / 2
    rb, ra, rf = rp * math.cos(a), rp + m * (ha + x), rp - m * (hf - x)
    r0 = max(rb, rf)
    t0, ta = math.tan(math.acos(min(1.0, rb / r0))), math.tan(math.acos(rb / ra))
    f = lambda t: (rb * (math.cos(t) + t * math.sin(t)), rb * (math.sin(t) - t * math.cos(t)))
    ts = [t0 + (ta - t0) * i / (npts - 1) for i in range(npts)]
    mx = 0.0
    for i in range(npts - 1):
        p, q, c = f(ts[i]), f(ts[i + 1]), f((ts[i] + ts[i + 1]) / 2)
        dx, dy = q[0] - p[0], q[1] - p[1]
        mx = max(mx, abs(dx * (p[1] - c[1]) - (p[0] - c[0]) * dy) / (math.hypot(dx, dy) or 1))
    return mx


_NO_DIA = str.maketrans("ăâîșțşţĂÂÎȘȚŞŢ",
                        "aaistst" + "AAISTST")


def fara_diacritice(s):
    """Elimina diacriticele romanesti (a-caciula, i-caciula, s, t cu virgula sau sedila)."""
    return "" if s is None else str(s).translate(_NO_DIA)


dxf_ro = fara_diacritice


# ---------------------------------------------------- profil pentru masina
GEOM_TYPES = ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE", "SPLINE", "ELLIPSE")
AXES_LAYER = "AXE"                  # axele X / Y (referinta pentru cote; nu intra in profil)
AXES_COLOR = 1                      # rosu: axele se vad clar langa contur
FIX_LAYER = "PUNCTE_FIXE"                 # puncte fixe de referinta pentru intindere (POINT + XDATA FIX_APPID)
FIX_APPID = "DXFMGR_FIX"
NON_PROFILE_LAYERS = {"COTE", "CONSTRUCTIE", "TABEL", "TABEL_GAURI", "DEFPOINTS", AXES_LAYER, "FILET", FIX_LAYER}


def is_fix_point(e):
    """Punct fix de referinta (nu se misca la intinderea / comprimarea prin cote)."""
    try:
        return e.dxftype() == "POINT" and (e.dxf.layer == FIX_LAYER or e.has_xdata(FIX_APPID))
    except Exception:
        return False


def fixed_points(doc):
    """Coordonatele punctelor fixe din desen."""
    return [(e.dxf.location.x, e.dxf.location.y) for e in doc.modelspace() if is_fix_point(e)]


def geom_nodes(ents):
    """Capetele si centrele elementelor geometrice (pentru verificarea punctelor fixe)."""
    out = []
    for e in ents:
        if e.dxftype() not in ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE"):
            continue
        try:
            for P in ent_prims(e):
                if P[0] == "L":
                    out += [P[1], P[2]]
                else:
                    out.append(P[1])
                    if not P[5]:
                        out += [_pt_at(P, P[3]), _pt_at(P, P[4])]
        except Exception:
            continue
    return out


def is_profile_entity(e):
    return e.dxftype() in GEOM_TYPES and e.dxf.get("layer", "0").upper() not in NON_PROFILE_LAYERS


def ent_ends(e):
    """Capetele unei entitati deschise ([] pentru contururi inchise / cercuri)."""
    from ezdxf import path as ezpath
    if e.dxftype() == "CIRCLE":
        return []
    try:
        p = ezpath.make_path(e)
        s, n = (p.start.x, p.start.y), (p.end.x, p.end.y)
    except Exception:
        return []
    return [] if math.dist(s, n) < 1e-7 else [s, n]


def _key(p, nd=4):
    return (round(p[0], nd), round(p[1], nd))


def chain_of(start, candidates, nd=4, stop=False):
    """Toate entitatile legate cap la cap de `start` (contur). stop=True: lantul se opreste in punctele de
    separare (Separare profil) - se alege doar bucata."""
    ends = {}
    for e in candidates:
        for p in ent_ends(e):
            ends.setdefault(_key(p, nd), []).append(e)
    sk = {}
    if stop:
        for e in list(candidates) + [start]:
            sp_ = sep_points(e)
            if sp_:
                sk[id(e)] = {_key(q, nd) for q in sp_}
    seen, stack = {id(start): start}, [start]
    while stack:
        e = stack.pop()
        for p in ent_ends(e):
            k = _key(p, nd)
            if k in sk.get(id(e), ()):
                continue
            for o in ends.get(k, []):
                if id(o) not in seen and k not in sk.get(id(o), ()):
                    seen[id(o)] = o
                    stack.append(o)
    return list(seen.values())


def join_group(start, candidates, tol):
    """Entitatile legate cap la cap de `start`, cu capetele la cel mult `tol` unul de altul."""
    ends = [(e, ent_ends(e)) for e in candidates]
    seen, stack = {id(start): start}, [start]
    while stack:
        e = stack.pop()
        for p in ent_ends(e):
            for o, op in ends:
                if id(o) not in seen and any(math.dist(p, q) <= tol for q in op):
                    seen[id(o)] = o
                    stack.append(o)
    return list(seen.values())


def line_align(S, T):
    """Aliniaza dreapta S = (A, B) pe dreapta T: rotire minima (|unghi| <= 90) in jurul mijlocului lui S,
    apoi translatie perpendiculara pe T. -> (unghi in grade, centrul rotirii, dx, dy)."""
    (a, b), (c, d) = S, T
    us = math.atan2(b[1] - a[1], b[0] - a[0])
    ut = math.atan2(d[1] - c[1], d[0] - c[0])
    th = math.degrees(ut - us)
    th = (th + 90.0) % 180.0 - 90.0                       # in [-90, 90)
    if abs(th) < 1e-10:
        th = 0.0
    M = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    L = math.dist(c, d)
    n = (-(d[1] - c[1]) / L, (d[0] - c[0]) / L)
    w = (M[0] - c[0]) * n[0] + (M[1] - c[1]) * n[1]
    return th, M, -w * n[0], -w * n[1]


def dim_upright(d):
    """Textul cotei liniare / aliniate sa se poata citi (de jos sau din dreapta): daca linia de cota e intoarsa
    (unghi intre 90° si 270°, de ex. dupa rotire / oglindire), se intoarce cu 180° - valoarea ramane aceeasi.
    -> True daca s-a schimbat (cota trebuie redesenata)."""
    try:
        t = d.dimtype & 7
        if t == 0:
            a = (d.dxf.get("angle", 0.0) or 0.0) % 360
            if 90 + 1e-9 < a <= 270 + 1e-9:
                d.dxf.angle = round(a - 180, 10) + 0.0
                return True
        elif t == 1:
            p, q = d.dxf.defpoint2, d.dxf.defpoint3
            a = math.degrees(math.atan2(q.y - p.y, q.x - p.x)) % 360
            if 90 + 1e-9 < a <= 270 + 1e-9:
                d.dxf.defpoint2, d.dxf.defpoint3 = q, p
                return True
    except Exception:
        pass
    return False


def dim_meas_points(d):
    """Punctele masurate ale unei cote (pe geometrie) - pentru a sti daca cota apartine unei piese."""
    t = d.dxf.get("dimtype", 0) & 7
    keys = {0: ("defpoint2", "defpoint3"), 1: ("defpoint2", "defpoint3"),
            2: ("defpoint2", "defpoint3", "defpoint4", "defpoint5"), 3: ("defpoint", "defpoint4"),
            4: ("defpoint", "defpoint4"), 5: ("defpoint2", "defpoint3", "defpoint4"), 6: ("defpoint2",)}
    out = []
    for k in keys.get(t, ()):
        if d.dxf.hasattr(k):
            p = d.dxf.get(k)
            out.append((p[0], p[1]))
    return out


def bisector(L1, c1, L2, c2):
    """Bisectoarea unghiului dintre segmentele L1, L2 (fiecare (A, B)), in sectorul ales de click-urile c1, c2.
    -> ("ray", varf, directie unitara, lungime implicita) | ("mid", P, Q) la paralele | mesaj."""
    (a1, b1), (a2, b2) = L1, L2
    d1 = (b1[0] - a1[0], b1[1] - a1[1])
    d2 = (b2[0] - a2[0], b2[1] - a2[1])
    n1, n2 = math.hypot(*d1), math.hypot(*d2)
    if n1 < 1e-12 or n2 < 1e-12:
        return "linie de lungime zero"
    d1, d2 = (d1[0] / n1, d1[1] / n1), (d2[0] / n2, d2[1] / n2)
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-9:                                   # paralele: linia de mijloc pe portiunea comuna
        w = (a2[0] - a1[0]) * -d1[1] + (a2[1] - a1[1]) * d1[0]
        if abs(w) < 1e-9:
            return "liniile sunt suprapuse (pe aceeasi dreapta)"
        t = lambda p: (p[0] - a1[0]) * d1[0] + (p[1] - a1[1]) * d1[1]
        lo = max(min(t(a1), t(b1)), min(t(a2), t(b2)))
        hi = min(max(t(a1), t(b1)), max(t(a2), t(b2)))
        if hi - lo < 1e-9:                                # nu se suprapun pe lungime: toata intinderea
            lo = min(t(a1), t(b1), t(a2), t(b2))
            hi = max(t(a1), t(b1), t(a2), t(b2))
        nx, ny = -d1[1] * w / 2, d1[0] * w / 2
        P = (a1[0] + d1[0] * lo + nx, a1[1] + d1[1] * lo + ny)
        Q = (a1[0] + d1[0] * hi + nx, a1[1] + d1[1] * hi + ny)
        return ("mid", P, Q)
    s = ((a2[0] - a1[0]) * d2[1] - (a2[1] - a1[1]) * d2[0]) / den
    X = (a1[0] + d1[0] * s, a1[1] + d1[1] * s)
    u1 = d1 if (c1[0] - X[0]) * d1[0] + (c1[1] - X[1]) * d1[1] >= 0 else (-d1[0], -d1[1])
    u2 = d2 if (c2[0] - X[0]) * d2[0] + (c2[1] - X[1]) * d2[1] >= 0 else (-d2[0], -d2[1])
    bx, by = u1[0] + u2[0], u1[1] + u2[1]
    nb = math.hypot(bx, by)
    if nb < 1e-12:
        return "laturile alese sunt in prelungire (unghi de 180 grade)"
    far = lambda A, B, u: max((p[0] - X[0]) * u[0] + (p[1] - X[1]) * u[1] for p in (A, B))
    Ldef = min(far(a1, b1, u1), far(a2, b2, u2))
    if Ldef <= 1e-9:
        Ldef = max(far(a1, b1, u1), far(a2, b2, u2), 10.0)
    return ("ray", X, (bx / nb, by / nb), Ldef)


def clean_overlaps(prims, tol=0.001):
    """Elimina segmentele suprapuse: linii coliniare care se suprapun (sau dubluri) se reunesc intr-una,
    la fel arcele cu acelasi centru si raza. -> (primitive_noi, numar_elemente_eliminate)."""
    lines = [P for P in prims if P[0] == "L"]
    arcs = [P for P in prims if P[0] == "A" and not P[5]]
    other = [P for P in prims if P[0] == "A" and P[5]]
    out, removed = [], 0
    # --- linii: grupate pe dreapta suport
    groups = []
    for P in lines:
        a, b = tuple(P[1][:2]), tuple(P[2][:2])
        L = math.dist(a, b)
        if L < 1e-12:
            removed += 1
            continue
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        if u[0] < -1e-12 or (abs(u[0]) <= 1e-12 and u[1] < 0):
            u = (-u[0], -u[1])
        for g in groups:
            o, v = g["o"], g["u"]
            if abs(u[0] * v[1] - u[1] * v[0]) < 1e-7 and \
                    abs((a[0] - o[0]) * v[1] - (a[1] - o[1]) * v[0]) <= tol and \
                    abs((b[0] - o[0]) * v[1] - (b[1] - o[1]) * v[0]) <= tol:
                g["p"].append((a, b))
                break
        else:
            groups.append({"o": a, "u": u, "p": [(a, b)]})
    for g in groups:
        o, v = g["o"], g["u"]
        t = lambda q: (q[0] - o[0]) * v[0] + (q[1] - o[1]) * v[1]
        iv = sorted((min(t(a), t(b)), max(t(a), t(b)), a, b) for a, b in g["p"])
        cur = None
        for t0, t1, a, b in iv:
            ends = {t0: a if t(a) == t0 else b, t1: b if t(b) == t1 else a}
            if cur and t0 < cur[1] - tol:              # suprapunere reala (nu doar atingere)
                removed += 1
                if t1 > cur[1]:
                    cur[1], cur[3] = t1, ends[t1]
                continue
            if cur:
                out.append(("L", cur[2], cur[3]))
            cur = [t0, t1, ends[t0], ends[t1]]
        if cur:
            out.append(("L", cur[2], cur[3]))
    # --- arce: grupate pe cerc (centru + raza)
    agroups = []
    for P in arcs:
        for g in agroups:
            if math.dist(g["c"], P[1][:2]) <= tol and abs(g["r"] - P[2]) <= tol:
                g["p"].append(P)
                break
        else:
            agroups.append({"c": tuple(P[1][:2]), "r": P[2], "p": [P]})
    for g in agroups:
        if len(g["p"]) == 1:
            out.append(g["p"][0])
            continue
        # intervale unghiulare; se taie cercul intr-un punct neacoperit
        iv = [(P[3] % 360.0, P[3] % 360.0 + _span(P), P) for P in g["p"]]
        tol_a = math.degrees(tol / max(g["r"], 1e-9))
        cover = sorted(iv)
        base = cover[0][0]
        segs = []
        for a1, a2, P in cover:
            a1, a2 = (a1 - base) % 360.0, (a1 - base) % 360.0 + (a2 - a1)
            segs.append([a1, a2, P])
        segs.sort()
        merged = []
        for a1, a2, P in segs:
            if merged and a1 < merged[-1][1] - tol_a:
                removed += 1
                merged[-1][1] = max(merged[-1][1], a2)
                merged[-1][2] = None
            else:
                merged.append([a1, a2, P])
        if len(merged) > 1 and merged[-1][1] - 360.0 > merged[0][0] + tol_a:   # ultimul trece peste primul
            removed += 1
            merged[0][0] = merged[-1][0] - 360.0
            merged[0][1] = max(merged[0][1], merged[-1][1] - 360.0)
            merged[0][2] = None
            merged.pop()
        for a1, a2, P in merged:
            if P is not None:
                out.append(P)
            elif a2 - a1 >= 360.0 - tol_a:
                out.append(("A", g["c"], g["r"], 0.0, 360.0, True))
            else:
                out.append(("A", g["c"], g["r"], (base + a1) % 360.0, (base + a2) % 360.0, False))
    return out + other, removed


def join_many(prims, tol):
    """Toate lanturile din primitive, cu golurile <= tol inchise.
    -> dict(chains=[(lant, inchis)], loose=[primitive ramase separat: cercuri, ramificatii],
            branches=[puncte de ramificatie], gaps=[(punct, marime)])."""
    segs = []
    loose, branches, gaps = [], [], []
    for P in prims:
        if P[0] == "A" and P[5]:
            loose.append(P)
            continue
        plen = math.dist(P[1], P[2]) if P[0] == "L" else P[2] * math.radians(_span(P))
        if plen <= 1e-9:                    # element de lungime zero (arc degenerat, linie punct): nu conteaza
            continue
        s, e, b = _seg_ends(P)
        segs.append((tuple(s[:2]), tuple(e[:2]), b, P))
    n = len(segs)
    pts = [(i, k, g[k]) for i, g in enumerate(segs) for k in (0, 1)]
    cell = max(tol, 1e-6)
    grid = {}
    for i, k, p in pts:
        grid.setdefault((math.floor(p[0] / cell), math.floor(p[1] / cell)), []).append((i, k, p))
    # perechi de capete posibile (<= tol); ramificatie = 3+ capete EXACT in acelasi punct
    EXACT = 1e-6
    cand, exact, same = [], {}, []
    for i, k, p in pts:
        cx, cy = math.floor(p[0] / cell), math.floor(p[1] / cell)
        for gx in (cx - 1, cx, cx + 1):
            for gy in (cy - 1, cy, cy + 1):
                for j, l, q in grid.get((gx, gy), ()):
                    if i == j:
                        continue
                    d = math.dist(p, q)
                    if d <= EXACT:
                        exact[(i, k)] = exact.get((i, k), 0) + 1
                        same.append((i, j))
                    if (i, k) < (j, l) and d <= tol:
                        cand.append((d, (i, k), (j, l)))
    # fiecare capat se lipeste de CEL MAI APROPIAT capat liber (elementele mai scurte decat toleranta,
    # ex. racordari R0,02, nu mai dau ramificatii false)
    cand.sort()
    mate = {}
    for d, a, b in cand:
        if a not in mate and b not in mate:
            mate[a], mate[b] = b, a
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for (i, _k), (j, _l) in mate.items():
        parent[find(i)] = find(j)
    for i, j in same:                            # capete in acelasi punct (ramificatie T = o singura componenta)
        parent[find(i)] = find(j)
    comps = {}
    for i in range(n):
        comps.setdefault(find(i), []).append(i)
    chains = []
    for idx in comps.values():
        bad = [segs[i][k] for i in idx for k in (0, 1) if exact.get((i, k), 0) > 1]
        if bad:
            branches.append(bad[0])
            loose += [segs[i][3] for i in idx]
            continue
        if len(idx) == 1:
            s, e, b, P = segs[idx[0]]
            if math.dist(s, e) <= tol and abs(b) < 1e-12:
                continue
            chains.append(([(s, e, b)], False))
            continue
        # parcurgere: de la un capat fara pereche (lant deschis) sau de oriunde (contur inchis)
        start = next(((i, k) for i in idx for k in (0, 1) if (i, k) not in mate), (idx[0], 0))
        closed = (start[0], start[1]) in mate
        i, k = start
        chain, seen = [], set()
        while i not in seen:
            seen.add(i)
            s, e, b = segs[i][:3]
            chain.append([s, e, b] if k == 0 else [e, s, -b])
            nxt = mate.get((i, 1 - k))
            if nxt is None:
                break
            i, k = nxt
        if len(seen) != len(idx):
            loose += [segs[q][3] for q in idx]
            continue
        ch, closed, gp = _close_gaps(chain, closed and len(chain) > 1, tol)
        gaps += gp
        chains.append((ch, closed))
    return {"chains": chains, "loose": loose, "branches": branches, "gaps": gaps}


def _order_chain(segs, tol):
    """Ordoneaza segmente (s, e, bulge) dintr-o componenta fara ramificatii; inchide golurile:
    se muta capatul unei LINII (arcele raman neatinse cand se poate)."""
    def partners(p, used):
        return [(math.dist(p, q), i, k) for i, g in enumerate(segs) if i not in used
                for k, q in ((0, g[0]), (1, g[1])) if math.dist(p, q) <= tol]
    start, flip = 0, False
    for i, g in enumerate(segs):
        if not partners(g[0], {i}):
            start, flip = i, False
            break
        if not partners(g[1], {i}):
            start, flip = i, True
            break
    s, e, b = segs[start]
    chain = [[e, s, -b] if flip else [s, e, b]]
    used, gaps = {start}, []
    while len(used) < len(segs):
        cur = chain[-1][1]
        cand = partners(cur, used)
        if not cand:
            return "componenta nu formeaza un singur lant"
        d, i, k = min(cand)
        s, e, b = segs[i]
        if k == 1:
            s, e, b = e, s, -b
        chain.append([s, e, b])
        used.add(i)
    closed = math.dist(chain[-1][1], chain[0][0]) <= tol and len(chain) > 1
    return _close_gaps(chain, closed, tol)


def _close_gaps(chain, closed, tol):
    """Lant ordonat [[s, e, bulge], ...] -> golurile dintre elemente vecine inchise:
    doua linii = coltul la intersectia lor; altfel se muta capatul liniei (arcele raman neatinse)."""
    gaps, bridges = [], []
    m = len(chain)
    for j in range(m if closed else m - 1):         # golurile: capetele vecine se aduc in acelasi punct
        A, B = chain[j], chain[(j + 1) % m]
        d = math.dist(A[1], B[0])
        if d <= 1e-12:
            B[0] = A[1]
            continue
        X = None
        if abs(A[2]) < 1e-12 and abs(B[2]) < 1e-12:  # doua linii: coltul la intersectia dreptelor
            ux, uy = A[1][0] - A[0][0], A[1][1] - A[0][1]
            vx, vy = B[1][0] - B[0][0], B[1][1] - B[0][1]
            den = ux * vy - uy * vx
            nn = math.hypot(ux, uy) * math.hypot(vx, vy)
            if abs(den) <= math.sin(math.radians(0.5)) * nn and d > 1e-4:
                # linii (aproape) paralele decalate: segment de legatura, liniile raman neschimbate
                bridges.append(j)
                gaps.append((A[1], d))
                continue
            if abs(den) > 1e-12 * nn:
                t = ((B[0][0] - A[0][0]) * vy - (B[0][1] - A[0][1]) * vx) / den
                X = (A[0][0] + ux * t, A[0][1] + uy * t)
                if max(math.dist(X, A[1]), math.dist(X, B[0])) > 3 * tol:
                    X = None                          # intersectia e departe: nu e un colt rupt
        if X is not None:
            A[1] = B[0] = X
        elif abs(A[2]) < 1e-12:                       # linia anterioara se lungeste / scurteaza
            A[1] = B[0]
        else:                                         # altfel se muta inceputul urmatorului
            B[0] = A[1]
        gaps.append((A[1], d))
    if bridges:
        out = []
        for j, q in enumerate(chain):
            out.append(q)
            if j in bridges:
                out.append([q[1], chain[(j + 1) % m][0], 0.0])
        chain, m = out, len(out)
    for j in range(1, m):                             # consecventa dupa mutari
        chain[j][0] = chain[j - 1][1]
    if closed:
        chain[0][0] = chain[-1][1]
    return [tuple(q) for q in chain], closed, gaps


def profile_prims(ents, tol=0.001):
    """Primitive de masina (L/A/cerc). SPLINE/ELLIPSE -> linii cu abatere <= tol."""
    from ezdxf import path as ezpath
    out = []
    for e in ents:
        t = e.dxftype()
        if t in ("SPLINE", "ELLIPSE"):
            pts = [(v.x, v.y) for v in ezpath.make_path(e).flattening(tol)]
            out += [("L", pts[i], pts[i + 1]) for i in range(len(pts) - 1) if math.dist(pts[i], pts[i + 1]) > 1e-9]
        else:
            out += ent_prims(e)
    return out


def open_ends(prims, nd=4):
    """Capetele libere (contur neinchis) dintr-o lista de primitive."""
    cnt = {}
    for P in prims:
        if P[0] == "L":
            pts = [P[1], P[2]]
        elif P[5]:
            continue
        else:
            c, r = P[1], P[2]
            pts = [(c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a))) for a in (P[3], P[4])]
        for p in pts:
            k = _key(p, nd)
            cnt[k] = cnt.get(k, 0) + 1
    return [k for k, v in cnt.items() if v % 2]


def profile_props(ents, nd=4):
    """Proprietatile profilului format din ents: dict(n, prims, perim, loops=[{closed, length, area, ...}],
    closed (toate contururile inchise), free (capete libere), area_outer, area_net, holes, bbox)."""
    from shapely.geometry import Polygon, Point
    prims = [P for P in profile_prims([e for e in ents if is_profile_entity(e)])]
    plen = lambda P: math.dist(P[1], P[2]) if P[0] == "L" else P[2] * math.radians(_span(P))
    out = dict(n=len(ents), prims=len(prims), perim=sum(plen(P) for P in prims), loops=[], free=0)
    # componente legate (dupa capete)
    K = lambda q: _key(q, nd)
    parent = list(range(len(prims)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    first = {}
    for i, P in enumerate(prims):
        ends = [P[1], P[2]] if P[0] == "L" else ([] if P[5] else [_pt_at(P, P[3]), _pt_at(P, P[4])])
        for q in ends:
            k = K(q)
            if k in first:
                parent[find(i)] = find(first[k])
            else:
                first[k] = i
    comps = {}
    for i in range(len(prims)):
        comps.setdefault(find(i), []).append(prims[i])
    for ps in comps.values():
        L = sum(plen(P) for P in ps)
        if len(ps) == 1 and ps[0][0] == "A" and ps[0][5]:
            c, r = ps[0][1], ps[0][2]
            out["loops"].append(dict(closed=True, length=L, area=math.pi * r * r, ring=circle_ring(c, r), free=0))
            continue
        fr = len(open_ends(ps, nd))
        res = order_segments(ps, nd)
        if res and res[1]:
            segs = res[0]
            ring = []
            for g in segs:
                ring += list(zip(*segs_xy([g], 24)))[:-1] if g["k"] == "A" else [g["s"]]
            out["loops"].append(dict(closed=True, length=L, area=abs(chain_area(segs)), ring=ring, free=0))
        else:
            out["loops"].append(dict(closed=False, length=L, area=None, ring=None, free=fr or 0))
    out["free"] = sum(lp["free"] for lp in out["loops"])
    out["closed"] = bool(out["loops"]) and all(lp["closed"] for lp in out["loops"])
    cl = [lp for lp in out["loops"] if lp["closed"]]
    polys = []
    for lp in cl:
        try:
            polys.append(Polygon(lp["ring"]).buffer(0))
        except Exception:
            polys.append(None)
    net, outer, holes = 0.0, 0.0, 0
    for i, lp in enumerate(cl):
        depth = 0
        if polys[i] is not None:
            rp = polys[i].representative_point()
            depth = sum(1 for j, q in enumerate(polys) if j != i and q is not None and cl[j]["area"] > lp["area"]
                        and q.contains(rp))
        lp["depth"] = depth
        if depth % 2:
            net -= lp["area"]
            holes += 1
        else:
            net += lp["area"]
            if depth == 0:
                outer += lp["area"]
    out.update(area_outer=outer if cl else None, area_net=net if cl else None, holes=holes)
    try:
        bb = bbox.extents([e for e in ents if is_profile_entity(e)])
        out["bbox"] = (bb.size.x, bb.size.y) if bb.has_data else None
    except Exception:
        out["bbox"] = None
    return out


def write_machine_dxf(path, ents, version="R12", explode=True):
    """DXF curat: doar geometrie, strat 0, fara cote/texte/blocuri. Returneaza statistici."""
    ver = {"R12": "R12", "R2000": "R2000"}[version]
    doc = ezdxf.new(ver)
    if ver != "R12":
        doc.units = 4
    doc.header["$MEASUREMENT"] = 1
    msp = doc.modelspace()
    at = {"layer": "0"}
    stats = {"LINE": 0, "ARC": 0, "CIRCLE": 0, "LWPOLYLINE": 0}
    prims_all = []
    for e in ents:
        if not explode and ver != "R12" and e.dxftype() == "LWPOLYLINE":
            msp.add_lwpolyline(list(e.get_points("xyseb")), format="xyseb", close=e.closed, dxfattribs=at)
            stats["LWPOLYLINE"] += 1
            prims_all += ent_prims(e)
            continue
        for P in profile_prims([e]):
            add_prim(msp, P, at)
            stats["LINE" if P[0] == "L" else ("CIRCLE" if P[5] else "ARC")] += 1
            prims_all.append(P)
    doc.saveas(path)
    ext = bbox.extents(msp)
    stats["open"] = open_ends(prims_all)
    stats["size"] = (ext.size.x, ext.size.y) if ext.has_data else (0, 0)
    stats["min"] = (ext.extmin.x, ext.extmin.y) if ext.has_data else (0, 0)
    return stats


TABLE_LAYERS = ("TABEL", "TABEL_GAURI")
HOLE_APPID = "DXFMGR_GAURI"                 # setarile tabelului de gauri (pe textul titlului)


def tag_table(doc, ents):
    """Marcheaza entitatile unui tabel (XDATA DXFMGR "TABEL" + id) ca sa se poata muta impreuna."""
    import uuid
    if LOCK_APPID not in doc.appids:
        doc.appids.new(LOCK_APPID)
    uid = uuid.uuid4().hex[:12]
    for e in ents:
        e.set_xdata(LOCK_APPID, [(1000, "TABEL"), (1000, uid)])
    return uid


def table_id(e):
    try:
        if e.has_xdata(LOCK_APPID):
            v = [t.value for t in e.get_xdata(LOCK_APPID)]
            if len(v) >= 2 and v[0] == "TABEL":
                return v[1]
    except Exception:
        pass
    return None


def table_group(msp, e):
    """Toate entitatile tabelului din care face parte e (lista goala daca e nu e intr-un tabel).
    Tabelele noi au eticheta; la cele vechi: liniile legate intre ele (cadrul, minim 6 linii) + textele din cadru."""
    uid = table_id(e)
    if uid:
        return [o for o in msp if table_id(o) == uid]
    lay = e.dxf.get("layer", "0").upper()
    if lay not in TABLE_LAYERS:
        return []
    lines = [o for o in msp if o.dxftype() == "LINE" and o.dxf.get("layer", "0").upper() == lay and not table_id(o)]
    tol = 1e-6

    def box(o):
        a, b = o.dxf.start, o.dxf.end
        return min(a.x, b.x) - tol, min(a.y, b.y) - tol, max(a.x, b.x) + tol, max(a.y, b.y) + tol
    bx = [box(o) for o in lines]
    parent = list(range(len(lines)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(lines)):
        for j in range(i + 1, len(lines)):
            a, b = bx[i], bx[j]
            if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                parent[find(i)] = find(j)
    comps = {}
    for i in range(len(lines)):
        comps.setdefault(find(i), []).append(i)
    for idx in comps.values():
        if len(idx) < 6:
            continue
        x0 = min(bx[i][0] for i in idx); y0 = min(bx[i][1] for i in idx)
        x1 = max(bx[i][2] for i in idx); y1 = max(bx[i][3] for i in idx)
        grp = [lines[i] for i in idx]
        for o in msp:
            if o.dxftype() in ("TEXT", "MTEXT") and o.dxf.get("layer", "0").upper() == lay:
                p = o.dxf.insert
                if x0 <= p.x <= x1 and y0 <= p.y <= y1:
                    grp.append(o)
        if any(o is e for o in grp):
            return grp
    return []


def draw_table(msp, x0, ytop, title, rows, cw, h, layer):
    """Tabel DXF (linii + texte). rows: lista de tupluri cu len(cw) coloane. Returneaza entitatile."""
    from ezdxf.enums import TextEntityAlignment as TA
    at = {"layer": layer}
    ents = []
    rh = 2 * h
    W = sum(cw)
    n = len(rows) + 1
    ybot = ytop - n * rh
    for k in range(n + 1):
        ents.append(msp.add_line((x0, ytop - k * rh), (x0 + W, ytop - k * rh), dxfattribs=at))
    ents.append(msp.add_line((x0, ytop), (x0, ybot), dxfattribs=at))
    ents.append(msp.add_line((x0 + W, ytop), (x0 + W, ybot), dxfattribs=at))
    xc = x0
    for w in cw[:-1]:
        xc += w
        ents.append(msp.add_line((xc, ytop - rh), (xc, ybot), dxfattribs=at))

    def txt(s, x, y, align, hh):
        t = msp.add_text(dxf_ro(s), height=hh, dxfattribs=at)
        t.set_placement((x, y), align=align)
        ents.append(t)
    txt(title, x0 + W / 2, ytop - rh / 2, TA.MIDDLE_CENTER, h * 1.1)
    for i, row in enumerate(rows):
        y = ytop - (i + 1.5) * rh
        xl = x0
        for j, s in enumerate(row):
            if j == 0:
                txt(s, xl + 0.5 * h, y, TA.MIDDLE_LEFT, h * 0.9)
            else:
                txt(s, xl + cw[j] / 2, y, TA.MIDDLE_CENTER, h * 0.9)
            xl += cw[j]
    return ents


def bore_with_key(dia, b=0.0, t2=0.0):
    """Alezaj Ø dia cu canal de pana (latime b, fundul canalului la y = dia/2 + t2). Varfuri (x, y, bulge)."""
    r = dia / 2
    if b <= 0 or t2 <= 0:
        return None
    if b >= dia:
        raise ValueError("latimea penei trebuie < diametrul alezajului")
    y0 = math.sqrt(r * r - (b / 2) ** 2)
    a_start = math.atan2(y0, -b / 2)              # (−b/2, y0)
    a_end = math.atan2(y0, b / 2) + 2 * math.pi   # (b/2, y0), mergand trigonometric prin partea de jos
    bul = math.tan((a_end - a_start) / 4)
    return [(b / 2, r + t2, 0.0), (-b / 2, r + t2, 0.0), (-b / 2, y0, bul), (b / 2, y0, 0.0)]


# DIN 6885-1 (pene paralele): (d peste, d pana la, b, h, t1 arbore, t2 butuc)
KEY_STD = [(6, 8, 2, 2, 1.2, 1.0), (8, 10, 3, 3, 1.8, 1.4), (10, 12, 4, 4, 2.5, 1.8), (12, 17, 5, 5, 3.0, 2.3),
           (17, 22, 6, 6, 3.5, 2.8), (22, 30, 8, 7, 4.0, 3.3), (30, 38, 10, 8, 5.0, 3.3), (38, 44, 12, 8, 5.0, 3.3),
           (44, 50, 14, 9, 5.5, 3.8), (50, 58, 16, 10, 6.0, 4.3), (58, 65, 18, 11, 7.0, 4.4),
           (65, 75, 20, 12, 7.5, 4.9), (75, 85, 22, 14, 9.0, 5.4), (85, 95, 25, 14, 9.0, 5.4),
           (95, 110, 28, 16, 10.0, 6.4), (110, 130, 32, 18, 11.0, 7.4), (130, 150, 36, 20, 12.0, 8.4),
           (150, 170, 40, 22, 13.0, 9.4), (170, 200, 45, 25, 15.0, 10.4), (200, 230, 50, 28, 17.0, 11.4),
           (230, 260, 56, 32, 20.0, 12.4), (260, 290, 63, 32, 20.0, 12.4), (290, 330, 70, 36, 22.0, 14.4),
           (330, 380, 80, 40, 25.0, 15.4), (380, 440, 90, 45, 28.0, 17.4), (440, 500, 100, 50, 31.0, 19.5)]


def key_std(d):
    """Pana paralela DIN 6885-1 pentru diametrul d: (b, h, t1, t2, d_min, d_max) sau None."""
    for lo, hi, b, h, t1, t2 in KEY_STD:
        if lo < d <= hi + 1e-9:
            return b, h, t1, t2, lo, hi
    return None


def key_profile(dia, b, depth, cx=0.0, cy=0.0, ang=90.0):
    """Contur inchis Ø dia cu canal de pana de latime b, fundul canalului la R + depth de centru
    (depth > 0 = canal in butuc / alezaj, depth < 0 = canal in arbore), canalul spre unghiul ang [grade].
    Varfuri (x, y, bulge) pentru LWPOLYLINE."""
    r = dia / 2
    if dia <= 0:
        raise ValueError("diametrul trebuie > 0")
    if not 0 < b < dia:
        raise ValueError("latimea canalului b trebuie intre 0 si diametru")
    y0 = math.sqrt(r * r - (b / 2) ** 2)
    yt = r + depth
    if depth < 0 and yt >= y0 - 1e-9:
        raise ValueError("canalul din arbore e prea putin adanc (nu taie cercul)")
    if yt <= -r + 1e-9:
        raise ValueError("canalul din arbore e mai adanc decat diametrul")
    a_start = math.atan2(y0, -b / 2)
    a_end = math.atan2(y0, b / 2) + 2 * math.pi
    bul = math.tan((a_end - a_start) / 4)
    V = [(b / 2, yt, 0.0), (-b / 2, yt, 0.0), (-b / 2, y0, bul), (b / 2, y0, 0.0)]
    t = math.radians(ang - 90)
    c, s_ = math.cos(t), math.sin(t)
    return [(cx + x * c - y * s_, cy + x * s_ + y * c, w) for x, y, w in V]


# ======================================================================= tolerante ISO 286 / ISO 2768
ISO_STEPS = [3, 6, 10, 18, 30, 50, 80, 120, 180, 250, 315, 400, 500]          # "peste ... pana la" (mm)
# tolerante fundamentale IT1...IT18 [um], ISO 286-1
IT_TABLE = {
    1: [0.8, 1, 1, 1.2, 1.5, 1.5, 2, 2.5, 3.5, 4.5, 6, 7, 8],
    2: [1.2, 1.5, 1.5, 2, 2.5, 2.5, 3, 4, 5, 7, 8, 9, 10],
    3: [2, 2.5, 2.5, 3, 4, 4, 5, 6, 8, 10, 12, 13, 15],
    4: [3, 4, 4, 5, 6, 7, 8, 10, 12, 14, 16, 18, 20],
    5: [4, 5, 6, 8, 9, 11, 13, 15, 18, 20, 23, 25, 27],
    6: [6, 8, 9, 11, 13, 16, 19, 22, 25, 29, 32, 36, 40],
    7: [10, 12, 15, 18, 21, 25, 30, 35, 40, 46, 52, 57, 63],
    8: [14, 18, 22, 27, 33, 39, 46, 54, 63, 72, 81, 89, 97],
    9: [25, 30, 36, 43, 52, 62, 74, 87, 100, 115, 130, 140, 155],
    10: [40, 48, 58, 70, 84, 100, 120, 140, 160, 185, 210, 230, 250],
    11: [60, 75, 90, 110, 130, 160, 190, 220, 250, 290, 320, 360, 400],
    12: [100, 120, 150, 180, 210, 250, 300, 350, 400, 460, 520, 570, 630],
    13: [140, 180, 220, 270, 330, 390, 460, 540, 630, 720, 810, 890, 970],
    14: [250, 300, 360, 430, 520, 620, 740, 870, 1000, 1150, 1300, 1400, 1550],
    15: [400, 480, 580, 700, 840, 1000, 1200, 1400, 1600, 1850, 2100, 2300, 2500],
    16: [600, 750, 900, 1100, 1300, 1600, 1900, 2200, 2500, 2900, 3200, 3600, 4000],
    17: [1000, 1200, 1500, 1800, 2100, 2500, 3000, 3500, 4000, 4600, 5200, 5700, 6300],
    18: [1400, 1800, 2200, 2700, 3300, 3900, 4600, 5400, 6300, 7200, 8100, 8900, 9700],
}
# abaterea fundamentala a arborilor [um]: es pentru d...h, ei pentru k...s (pe treptele ISO_STEPS)
SHAFT_ES = {
    "d": [-20, -30, -40, -50, -65, -80, -100, -120, -145, -170, -190, -210, -230],
    "e": [-14, -20, -25, -32, -40, -50, -60, -72, -85, -100, -110, -125, -135],
    "f": [-6, -10, -13, -16, -20, -25, -30, -36, -43, -50, -56, -62, -68],
    "g": [-2, -4, -5, -6, -7, -9, -10, -12, -14, -15, -17, -18, -20],
    "h": [0] * 13,
}
SHAFT_EI = {
    "k": [0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5],          # pentru IT4...IT7; altfel 0
    "m": [2, 4, 6, 7, 8, 9, 11, 13, 15, 17, 20, 21, 23],
    "n": [4, 8, 10, 12, 15, 17, 20, 23, 27, 31, 34, 37, 40],
    "p": [6, 12, 15, 18, 22, 26, 32, 37, 43, 50, 56, 62, 68],
}
RS_STEPS = [3, 6, 10, 18, 30, 50, 65, 80, 100, 120, 140, 160, 180, 200, 225, 250, 280, 315, 355, 400, 450, 500]
SHAFT_EI_RS = {
    "r": [10, 15, 19, 23, 28, 34, 41, 43, 51, 54, 63, 65, 68, 77, 80, 84, 94, 98, 108, 114, 126, 132],
    "s": [14, 19, 23, 28, 35, 43, 53, 59, 71, 79, 92, 100, 108, 122, 130, 140, 158, 170, 190, 208, 232, 252],
}
ISO_LETTERS = "d e f g h js k m n p r s".split()


def _step(size, steps):
    if not 0 < size <= steps[-1] + 1e-9:
        raise ValueError(f"dimensiunea trebuie sa fie intre 0 si {steps[-1]} mm (ISO 286)")
    return next(i for i, b in enumerate(steps) if size <= b + 1e-9)


def iso_it(grade, size):
    """Toleranta fundamentala IT<grade> [mm] pentru dimensiunea nominala size [mm]."""
    if grade not in IT_TABLE:
        raise ValueError("treapta de toleranta IT1...IT18")
    return IT_TABLE[grade][_step(size, ISO_STEPS)] / 1000.0


def iso_fit(spec, size):
    """Campul de toleranta ISO 286 (ex. "H7", "g6", "JS9") -> (abatere superioara, abatere inferioara) in mm.
    Literele mari = alezaje (gauri), mici = arbori. Litere: D E F G H JS K M N P R S, d e f g h js k m n p r s."""
    m = re.fullmatch(r"\s*([A-Za-z]{1,2})\s*(\d{1,2})\s*", spec or "")
    if not m:
        raise ValueError("camp ISO de forma H7, g6, JS9 ...")
    let, grade = m.group(1), int(m.group(2))
    hole = let[0].isupper()
    lo = let.lower()
    if lo not in ISO_LETTERS or (len(let) == 2 and let not in ("js", "JS")):
        raise ValueError(f"litera {let} nu e in baza (D E F G H JS K M N P R S / d e f g h js k m n p r s)")
    it = IT_TABLE.get(grade)
    if it is None:
        raise ValueError("treapta de toleranta IT1...IT18")
    i = _step(size, ISO_STEPS)
    T = it[i]                                               # um

    def ei_shaft():                                         # abaterea fundamentala de jos a arborelui
        if lo == "k":
            return SHAFT_EI["k"][i] if 4 <= grade <= 7 else 0
        if lo in SHAFT_EI:
            return SHAFT_EI[lo][i]
        return SHAFT_EI_RS[lo][_step(size, RS_STEPS)]
    if lo == "js":
        h_ = (T - 1) / 2 if 7 <= grade <= 11 and T == int(T) and int(T) % 2 else T / 2
        up, dn = h_, -h_
    elif not hole:
        if lo in SHAFT_ES:
            up = SHAFT_ES[lo][i]
            dn = up - T
        else:
            dn = ei_shaft()
            up = dn + T
    else:
        if lo in SHAFT_ES:                                  # D...H: EI = -es
            dn = -SHAFT_ES[lo][i]
            up = dn + T
        else:
            ei = SHAFT_EI["k"][i] if lo == "k" else ei_shaft()
            delta = 0.0 if size <= 3 or grade < 2 else T - IT_TABLE[grade - 1][i]
            if lo == "k":
                up = (-ei + delta) if grade <= 8 else 0
            elif lo == "m":
                up = (-ei + delta) if grade <= 8 else -ei
            elif lo == "n":
                up = (-ei + delta) if grade <= 8 else 0
            else:                                           # P, R, S
                up = (-ei + delta) if grade <= 7 else -ei
            dn = up - T
    return round(up / 1000.0, 6) + 0.0, round(dn / 1000.0, 6) + 0.0


# ISO 2768-1: tolerante generale pentru dimensiuni liniare (+-, mm)
ISO2768_STEPS = [(0.5, 3), (3, 6), (6, 30), (30, 120), (120, 400), (400, 1000), (1000, 2000), (2000, 4000)]
ISO2768 = {"f": [0.05, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, None],
           "m": [0.1, 0.1, 0.2, 0.3, 0.5, 0.8, 1.2, 2.0],
           "c": [0.2, 0.3, 0.5, 0.8, 1.2, 2.0, 3.0, 4.0],
           "v": [None, 0.5, 1.0, 1.5, 2.5, 4.0, 6.0, 8.0]}
ISO2768_RAD = {"f": [0.2, 0.5, 1.0], "m": [0.2, 0.5, 1.0], "c": [0.4, 1.0, 2.0], "v": [0.4, 1.0, 2.0]}
ISO2768_ANG = {"f": ["±1°", "±0°30'", "±0°20'", "±0°10'", "±0°5'"], "m": ["±1°", "±0°30'", "±0°20'", "±0°10'", "±0°5'"],
               "c": ["±1°30'", "±1°", "±0°30'", "±0°15'", "±0°10'"], "v": ["±3°", "±2°", "±1°", "±0°30'", "±0°20'"]}


def iso2768(cls, size):
    """Toleranta generala ISO 2768-1 (+- mm) pentru clasa f / m / c / v."""
    c = (cls or "").strip().lower()
    if c not in ISO2768:
        raise ValueError("clasa ISO 2768: f, m, c sau v")
    if size < 0.5 - 1e-9:
        raise ValueError("sub 0,5 mm toleranta se scrie la cota (ISO 2768)")
    for k, (a, b) in enumerate(ISO2768_STEPS):
        if size <= b + 1e-9:
            t = ISO2768[c][k]
            if t is None:
                raise ValueError(f"clasa {c} nu are toleranta pentru {size:g} mm")
            return t
    raise ValueError("peste 4000 mm ISO 2768 nu da toleranta")


TOL_APPID = "DXFMGR_TOL"


def tol_tag(doc, e, kind=None, spec=""):
    """Marcheaza cota cu campul ISO 286 / clasa ISO 2768 (kind "ISO286" / "ISO2768"); kind None = sterge."""
    try:
        if kind is None:
            if e.has_xdata(TOL_APPID):
                e.discard_xdata(TOL_APPID)
            return
        if TOL_APPID not in doc.appids:
            doc.appids.new(TOL_APPID)
        e.set_xdata(TOL_APPID, [(1000, "TOL"), (1000, kind), (1000, spec)])
    except Exception:
        pass


def tol_info(e):
    """(kind, spec) al cotei sau None."""
    try:
        if e.has_xdata(TOL_APPID):
            v = [t.value for t in e.get_xdata(TOL_APPID)]
            if len(v) >= 3 and v[0] == "TOL":
                return v[1], v[2]
    except Exception:
        pass
    return None


def tol_dev(kind, spec, size):
    """(abatere sup, abatere inf) [mm] dupa ISO 286 sau ISO 2768."""
    if kind == "ISO286":
        return iso_fit(spec, size)
    t = iso2768(spec, size)
    return t, -t


# ======================================================================= filete metrice ISO
THREAD_COARSE = [(1, 0.25), (1.2, 0.25), (1.4, 0.3), (1.6, 0.35), (2, 0.4), (2.5, 0.45), (3, 0.5), (3.5, 0.6),
                 (4, 0.7), (5, 0.8), (6, 1.0), (8, 1.25), (10, 1.5), (12, 1.75), (14, 2.0), (16, 2.0), (18, 2.5),
                 (20, 2.5), (22, 2.5), (24, 3.0), (27, 3.0), (30, 3.5), (33, 3.5), (36, 4.0), (39, 4.0), (42, 4.5),
                 (45, 4.5), (48, 5.0), (52, 5.0), (56, 5.5), (60, 5.5), (64, 6.0), (68, 6.0)]
THREAD_FINE = [(3, 0.35), (4, 0.5), (5, 0.5), (6, 0.75), (8, 1.0), (10, 1.0), (10, 1.25), (12, 1.25), (12, 1.5),
               (14, 1.5), (16, 1.5), (18, 1.5), (18, 2.0), (20, 1.5), (20, 2.0), (22, 1.5), (24, 1.5), (24, 2.0),
               (27, 2.0), (30, 1.5), (30, 2.0), (33, 2.0), (36, 1.5), (36, 3.0), (39, 3.0), (42, 3.0), (45, 3.0),
               (48, 3.0), (52, 4.0), (56, 4.0), (60, 4.0), (64, 4.0), (68, 4.0)]
# gauri de trecere ISO 273: fin / mijlociu / grosier
THREAD_CLEAR = {1: (1.1, 1.2, 1.3), 1.2: (1.3, 1.4, 1.5), 1.4: (1.5, 1.6, 1.8), 1.6: (1.7, 1.8, 2.0),
                2: (2.2, 2.4, 2.6), 2.5: (2.7, 2.9, 3.1), 3: (3.2, 3.4, 3.6), 3.5: (3.7, 3.9, 4.2),
                4: (4.3, 4.5, 4.8), 5: (5.3, 5.5, 5.8), 6: (6.4, 6.6, 7.0), 8: (8.4, 9.0, 10.0),
                10: (10.5, 11.0, 12.0), 12: (13.0, 13.5, 14.5), 14: (15.0, 15.5, 16.5), 16: (17.0, 17.5, 18.5),
                18: (19.0, 20.0, 21.0), 20: (21.0, 22.0, 24.0), 22: (23.0, 24.0, 26.0), 24: (25.0, 26.0, 28.0),
                27: (28.0, 30.0, 32.0), 30: (31.0, 33.0, 35.0), 33: (34.0, 36.0, 38.0), 36: (37.0, 39.0, 42.0),
                39: (40.0, 42.0, 45.0), 42: (43.0, 45.0, 48.0), 45: (46.0, 48.0, 52.0), 48: (50.0, 52.0, 56.0),
                52: (54.0, 56.0, 62.0), 56: (58.0, 62.0, 66.0), 60: (62.0, 66.0, 70.0), 64: (66.0, 70.0, 74.0),
                68: (70.0, 74.0, 78.0)}
THREAD_LAYER = "FILET"
# burghiu pentru filet, pas gros (DIN 336 / ISO 2306)
THREAD_DRILL = {1: 0.75, 1.2: 0.95, 1.4: 1.1, 1.6: 1.25, 2: 1.6, 2.5: 2.05, 3: 2.5, 3.5: 2.9, 4: 3.3, 5: 4.2,
                6: 5.0, 8: 6.8, 10: 8.5, 12: 10.2, 14: 12.0, 16: 14.0, 18: 15.5, 20: 17.5, 22: 19.5, 24: 21.0,
                27: 24.0, 30: 26.5, 33: 29.5, 36: 32.0, 39: 35.0, 42: 37.5, 45: 40.5, 48: 43.0, 52: 47.0,
                56: 50.5, 60: 54.5, 64: 58.0, 68: 62.0}


def thread_name(d, P):
    coarse = (d, P) in THREAD_COARSE
    return f"M{d:g}" if coarse else f"M{d:g}x{P:g}".replace(".", ",")


def thread_data(d, P):
    """Dimensiunile filetului metric ISO (ISO 68-1 / 724): d2, d3 (arbore), D1 (piulita), burghiu, trecere."""
    H = math.sqrt(3) / 2 * P
    drill = d - P
    if (d, P) in THREAD_COARSE and d in THREAD_DRILL:
        drill = THREAD_DRILL[d]
    elif d >= 3:                                            # pas fin: d - P rotunjit la 0,1 (8,75 -> 8,8)
        drill = math.floor(drill * 10 + 0.5 + 1e-9) / 10
    return dict(name=thread_name(d, P), d=d, P=P, H=H, d2=d - 0.649519 * P, d3=d - 1.226869 * P,
                D1=d - 1.082532 * P, drill=round(drill, 3), coarse=(d, P) in THREAD_COARSE,
                clear=THREAD_CLEAR.get(d))


def thread_parse(t):
    """"M10", "M10x1,25", "10x1.25" -> (d, P)."""
    s = (t or "").strip().upper().replace(",", ".").replace(" ", "").lstrip("M")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(?:[X×*](\d+(?:\.\d+)?))?", s)
    if not m:
        raise ValueError("filet de forma M10 sau M10x1,25")
    d = float(m.group(1))
    if m.group(2):
        P = float(m.group(2))
    else:
        P = next((p for dd, p in THREAD_COARSE if abs(dd - d) < 1e-9), None)
        if P is None:
            raise ValueError(f"M{d:g} nu are pas gros in baza - scrieti si pasul (ex. M{d:g}x1,5)")
    if P <= 0 or P >= d:
        raise ValueError("pasul trebuie > 0 si mai mic decat diametrul")
    return d, P


THREAD_APPID = "DXFMGR_FILET"


def hole_threads(doc):
    """{(x, y) rotunjit la 4 zecimale: "M10"} pentru gaurile filetate: cercul marcat de butonul Filet sau,
    la desenele vechi / din alte programe, arcul de pe stratul FILET concentric cu o gaura."""
    msp = doc.modelspace()
    out, circles, arcs = {}, [], []
    for e in msp:
        t = e.dxftype()
        try:
            if t == "CIRCLE":
                c = e.dxf.center
                k = (round(c.x, 4), round(c.y, 4))
                circles.append((k, 2 * e.dxf.radius))
                if e.has_xdata(THREAD_APPID):
                    v = [x.value for x in e.get_xdata(THREAD_APPID)]
                    if v and v[0]:
                        out[k] = v[0]
            elif t == "ARC" and e.dxf.get("layer", "").upper() == THREAD_LAYER:
                c = e.dxf.center
                arcs.append(((round(c.x, 4), round(c.y, 4)), 2 * e.dxf.radius))
        except Exception:
            continue
    for k, D in arcs:
        if k in out:
            continue
        holes_ = [dh for kk, dh in circles if kk == k and dh < D]
        cands = [(d, P) for d, P in THREAD_COARSE + THREAD_FINE if abs(d - D) < 0.05]
        if not holes_ or not cands:
            continue
        dh = max(holes_)
        best = min(cands, key=lambda t_: min(abs(thread_data(*t_)["drill"] - dh), abs(thread_data(*t_)["D1"] - dh)))
        out[k] = thread_name(*best)
    return out


def thread_for_hole(dia):
    """Filetul (pas gros) potrivit pentru o gaura de diametrul dia: diametrul nominal egal, altfel burghiul cel
    mai apropiat."""
    for d, P in THREAD_COARSE:
        if abs(d - dia) < 1e-6:
            return d, P
    return min(THREAD_COARSE, key=lambda t: abs(thread_data(*t)["drill"] - dia))


# ======================================================================= gaurile ca in Tabel gauri
HOLE_ORIGINS = ["Originea desenului (0,0)", "Colt stanga-jos", "Colt stanga-sus", "Punct ales pe desen"]


def hole_origin(doc, idx, picked=None):
    """Originea coordonatelor gaurilor: 0 = originea desenului, 1/2 = colt stanga-jos/sus al piesei, 3 = punct ales."""
    if idx == 3 and picked:
        return picked
    if idx in (1, 2):
        ext = bbox.extents([e for e in doc.modelspace() if is_profile_entity(e)])
        if ext.has_data:
            return (ext.extmin.x, ext.extmin.y if idx == 1 else ext.extmax.y)
    return (0.0, 0.0)


def concentric_inner(holes, tol=1e-4):
    """Cercuri concentrice (acelasi centru): ramane doar cel interior (cel mai mic diametru), o singura data."""
    out = []
    for x, y, d in sorted(holes, key=lambda h: h[2]):
        if not any(abs(x - u) <= tol and abs(y - v) <= tol for u, v, _ in out):
            out.append((x, y, d))
    return out


def hole_rows(doc, ox, oy, group=False):
    """Gaurile numerotate exact ca in Tabel gauri: [(nr, x, y, d, X, Y)] (X, Y fata de origine)."""
    holes = concentric_inner(find_holes(doc))
    if group:
        holes.sort(key=lambda h: (-round(h[2], 3), -round(h[1], 2), h[0]))
    else:
        holes.sort(key=lambda h: (-round(h[1], 2), h[0]))
    return [(i, x, y, d, x - ox, y - oy) for i, (x, y, d) in enumerate(holes, 1)]


def hole_table_settings(doc):
    """Setarile tabelului de gauri pus in desen (origine, punct ales, zecimale, grupare) sau None."""
    try:
        t = next((e for e in doc.modelspace() if e.dxftype() == "TEXT" and e.dxf.text == "TABEL GAURI"
                  and e.dxf.get("layer", "0").upper() == "TABEL_GAURI"), None)
        if t is None or not t.has_xdata(HOLE_APPID):
            return None
        v = [x.value for x in t.get_xdata(HOLE_APPID)]
        if len(v) < 6 or v[0] != "SETARI":
            return None
        return dict(origin=int(v[1]), picked=(float(v[2]), float(v[3])) if int(v[1]) == 3 else None,
                    dec=int(v[4]), group=bool(v[5]))
    except Exception:
        return None


# ======================================================================= postprocesor Fidia (centru vertical)
# Ciclurile fixe G80-G86 din manualul Fidia MDO2491 v6.1.0 (cap. 2.1.5). Sunt MODALE: blocul cu ciclul gaureste
# prima pozitie, fiecare bloc urmator cu X/Y gaureste alta pozitie, G80 anuleaza ciclul.
# Bloc: G8x X.. Y.. Z.. R.. E.. ; Z = planul de pornire / retragere, R = sfarsitul apropierii rapide,
# E = fundul gaurii (R si E absolute cand CLFINCR = OF; incrementale cand CLFINCR = ON).
FIDIA_CYCLES = [
    ("G82", "Gaurire simpla",
     "Gaurire dintr-o singura trecere (gauri scurte, centruire, lamare).\n"
     "Miscari: rapid in X Y la cota Z  ->  rapid pana la R  ->  avans F pana la E  ->  pauza H (daca e data)  ->  "
     "rapid inapoi la Z.\n"
     "Folositi-l pentru gauri cu adancimea pana la ~3 x diametrul."),
    ("G83", "Gaurire adanca cu ciupire",
     "Gaurire in pasi de cate D mm (D = ciupirea), pentru gauri adanci (peste ~3 x diametrul) si materiale cu "
     "span lung.\n"
     "H = 0: dupa fiecare pas burghiul iese rapid la R (evacueaza spanul) si revine rapid pana la 1,5 mm "
     "(parametrul G83K) deasupra fundului atins.\n"
     "H > 0: dupa fiecare pas se opreste H secunde (rupe spanul), fara sa iasa.\n"
     "La sfarsit: rapid inapoi la Z."),
    ("G84", "Tarodare",
     "Filetare cu tarodul: avans F pana la E, inversarea sensului axului, iesire cu avans F pana la R, "
     "inversarea din nou, rapid la Z.\n"
     "F = S x pas (calculat automat). In timpul ciclului potentiometrele de avans si turatie sunt blocate.\n"
     "Tarodare rigida (ax cu traductor, MDG84 = ON): se scrie si L = pasul; ciclul porneste si se termina "
     "cu axul oprit (se pune M19 inainte). Fara traductor: tarodul in mandrina compensatoare si axul pornit cu M03."),
    ("G85", "Alezare (iesire cu avans)",
     "Pentru alezor sau cutit de alezat: avans F pana la E, pauza H, iesire tot cu avans F pana la R "
     "(peretele ramane curat), apoi rapid la Z.\n"
     "Turatie mica, avans mai mare decat la gaurire."),
    ("G86", "Alezare cu oprirea axului",
     "Pentru bara de alezat: avans F pana la E, axul se opreste, pauza (H secunde; fara H = 5 s), iesire rapida "
     "la Z, axul porneste din nou.\n"
     "H negativ: axele se opresc la E, axul se opreste dupa H secunde."),
]
FIDIA_CYCLE = {c[0]: c for c in FIDIA_CYCLES}
TOOL_TYPES = ["HSS", "HSS-Co", "Carbura"]
PIECE_MATERIALS = ["Otel carbon (OL, C45)", "Otel aliat / tratat", "Inox", "Fonta", "Aluminiu", "Alama / bronz"]
# viteze de aschiere orientative [m/min] pentru HSS, HSS-Co, Carbura
DRILL_VC = [(25, 32, 90), (15, 22, 70), (10, 14, 50), (20, 26, 80), (60, 75, 200), (35, 45, 120)]
TAP_VC = [(10, 13, 25), (6, 8, 18), (4, 5, 12), (8, 10, 22), (20, 25, 50), (12, 15, 30)]
FEED_K = [1.0, 0.8, 0.6, 1.2, 1.3, 1.1]           # avansul pe rotatie fata de otel carbon
DRILL_TIP = 0.3                                    # varful burghiului 118°: 0,3 x D


def tap_speed(S, P):
    """Turatia cea mai apropiata (in jos) pentru care F = S x P iese numar intreg de mm/min."""
    S = max(int(S), 1)
    for s in range(S, 0, -1):
        if abs(s * P - round(s * P)) < 1e-6:
            return s
    return S


def cut_data(cycle, tool, mat, D, P=None, smax=None):
    """Turatia S [rot/min] si avansul F [mm/min] recomandate (valori orientative din tabelele de aschiere).
    Rezultat: dict(S, F, vc, f, text)."""
    ti = TOOL_TYPES.index(tool) if tool in TOOL_TYPES else 0
    mi = PIECE_MATERIALS.index(mat) if mat in PIECE_MATERIALS else 0
    D = max(float(D), 0.1)
    k = FEED_K[mi]
    f0 = 0.02 + 0.016 * D                           # avans gaurire otel carbon [mm/rot]
    if cycle == "G84":
        P = float(P or 1.0)
        vc = TAP_VC[mi][ti]
        S = 1000 * vc / (math.pi * D)
        if smax:
            S = min(S, smax)
        S = tap_speed(S, P)
        F = int(round(S * P))
        return dict(S=S, F=F, vc=vc, f=P, text=f"Vc {vc} m/min, F = S x pas = {S} x {P:g}")
    vc = DRILL_VC[mi][ti]
    if cycle == "G82":
        f = f0 * k
    elif cycle == "G83":
        f = f0 * k * 0.9
    elif cycle == "G85":
        vc, f = vc * 0.4, f0 * k * 1.6
    else:                                           # G86 bara de alezat
        vc, f = vc * 1.2, min(0.15, 0.04 + 0.004 * D) * k
    if ti == 2 and cycle in ("G82", "G83"):
        f *= 1.15
    f = min(0.45, max(0.01, round(f / 0.005) * 0.005))
    S = 1000 * vc / (math.pi * D)
    if smax:
        S = min(S, smax)
    S = int(round(S / 10) * 10) if S > 500 else max(int(round(S)), 1)
    F = max(int(round(S * f)), 1)
    return dict(S=S, F=F, vc=round(vc, 1), f=f, text=f"Vc {vc:g} m/min, f {f:g} mm/rot")


def nc_num(v, dec=3):
    """Cota in format Fidia: 15. / -23.5 / 0.  (punct zecimal obligatoriu, fara -0.)"""
    v = round(float(v), dec) + 0.0
    s = f"{v:.{dec}f}".rstrip("0")
    return "0." if s in ("-0.", "0.") else s


def ro_num(v, dec=3):
    """Numar scurt pentru campurile ferestrelor: 8,5 / 10 / 0,75."""
    return nc_num(v, dec).rstrip(".").replace(".", ",")


def order_nearest(pts):
    """Ordinea pozitiilor cu cel mai scurt drum aproximativ (cel mai apropiat vecin, pornind de la prima)."""
    if len(pts) < 3:
        return list(pts)
    rest, out = list(pts[1:]), [pts[0]]
    while rest:
        x, y = out[-1][1], out[-1][2]
        j = min(range(len(rest)), key=lambda i: (rest[i][1] - x) ** 2 + (rest[i][2] - y) ** 2)
        out.append(rest.pop(j))
    return out


def fidia_op_coords(op, z0, incr=False):
    """(R, E) pentru blocul ciclului: absolute (CLFINCR = OF) sau incrementale (CLFINCR = ON)."""
    r_abs = z0 + op["r"]
    e_abs = z0 - op["depth"] - (DRILL_TIP * op["D"] if op.get("tip") and op["cycle"] in ("G82", "G83") else 0.0)
    if incr:
        return op["zs"] - r_abs, r_abs - e_abs
    return r_abs, e_abs


def fidia_program(ops, s):
    """Programul pentru Fidia (centru vertical, plan G17 Q1) din operatiile de gaurire.
    s = setari: name, piece, origin, z0, zend, coolant, comments, incr, nnum. Rezultat: lista de linii."""
    lines, n = [], [0]

    def blk(t):
        if s.get("nnum", True):
            n[0] += 10
            lines.append(f"N{n[0]} {t}")
        else:
            lines.append(t)

    def com(t):
        if s.get("comments", True):
            lines.append("(" + fara_diacritice(t).upper().replace("(", "[").replace(")", "]") + ")")

    z0, zend = s.get("z0", 0.0), s.get("zend", 100.0)
    com(f"DXF MANAGER - FIDIA CENTRU VERTICAL - {s.get('name', 'PROGRAM')}")
    if s.get("piece"):
        com(f"PIESA: {s['piece']}")
    com(f"DATA: {today()}")
    if s.get("origin"):
        com(f"ORIGINE X0 Y0: {s['origin']}")
    com(f"Z0 = SUPRAFATA PIESEI ({nc_num(z0)}); R E " + ("INCREMENTALE (CLFINCR=ON)" if s.get("incr")
                                                        else "ABSOLUTE (CLFINCR=OF)"))
    if any(op.get("kind") in MILL_KIND for op in ops):
        com("FREZARE: TRASEUL CENTRULUI FREZEI, FARA G41/G42; I J " + ("INCREMENTALE - SWCNC1 IC=ON"
                                                                     if s.get("ij_incr") else "ABSOLUTE - SWCNC1 IC=OF"))
    for k, op in enumerate(ops, 1):
        if op.get("kind") in MILL_KIND:
            com(f"OP {k}: {MILL_KIND[op['kind']]} - SCULA T{op['T']} FREZA D{nc_num(op['D'])} {op['tool']} - "
                f"ADANCIME {nc_num(op['depth'])}")
            continue
        th = f" {op['thr']}" if op["cycle"] == "G84" and op.get("thr") else ""
        com(f"OP {k}: {op['cycle']} {FIDIA_CYCLE[op['cycle']][1]}{th} - SCULA T{op['T']} D{nc_num(op['D'])} "
            f"{op['tool']} - {len(op['pts'])} GAURI: {fmt_positions(p[0] for p in op['pts'])}")
    blk("G17 Q1")
    blk("G80")
    blk(f"G00 Z{nc_num(zend)}")
    for k, op in enumerate(ops, 1):
        if op.get("kind") in MILL_KIND:
            fidia_mill_blocks(k, op, s, blk, com)
            continue
        if not op["pts"]:
            continue
        cyc = op["cycle"]
        R, E = fidia_op_coords(op, z0, s.get("incr", False))
        com(f"OP {k}: {cyc} {FIDIA_CYCLE[cyc][1]} - D{nc_num(op['D'])}"
            + (f" {op['thr']}" if cyc == "G84" and op.get("thr") else "")
            + f" {op['tool']} - ADANCIME {nc_num(op['depth'])}")
        # scula + turatia, apoi direct ciclul G8x complet pe prima gaura (ciclul modal face apropierea);
        # la urmatoarele gauri doar coordonatele care se schimba; la sfarsit G80, M09, M05
        blk(f"M06 T{op['T']}")
        rigid = cyc == "G84" and op.get("rigid")
        blk(f"S{op['S']} M19" if rigid else f"S{op['S']} M03")
        if s.get("coolant", True):
            blk("M08")
        pts = op["pts"]
        x1, y1 = pts[0][1], pts[0][2]
        b = f"F{op['F']} {cyc} X{nc_num(x1)} Y{nc_num(y1)} Z{nc_num(op['zs'])} R{nc_num(R)} E{nc_num(E)}"
        if cyc == "G83":
            b += f" D{nc_num(op['peck'])}"
        if rigid:
            b += f" L{nc_num(op['P'], 4)}"
        b += f" H{int(op.get('H', 0))}"
        blk(b)
        px, py = nc_num(x1), nc_num(y1)
        for _nr, x, y in pts[1:]:
            cx, cy = nc_num(x), nc_num(y)
            w = (f"X{cx}" if cx != px else "") + (" " if cx != px and cy != py else "") + (f"Y{cy}" if cy != py else "")
            if w:                                         # gaura in acelasi loc (dublura) nu se mai repeta
                blk(w)
            px, py = cx, cy
        blk("G80")
        blk("M09")
        blk("M05")
    blk("M30")
    return lines



# ======================================================================= frezare: contur si pocket (Fidia)
# Traseul CENTRULUI frezei se calculeaza aici (fara G41 / G42): offset cu raza frezei (+ adaos), mereu in
# SENSUL AVANSULUI (frezare concordanta, axul M03 = orar): freza sta mereu la STANGA materialului, ca la G41 -
# conturul exterior se parcurge in sens orar (CW), conturul interior in sens trigonometric (CCW).
# Colt convex: arc de raza = raza frezei in jurul coltului (piesa ramane cu coltul ascutit, drumul cel mai scurt);
# colt concav: intersectia traseelor (piesa primeste raza cea mai mica posibila = raza frezei).
# Programul respecta manualul Fidia MDO2491 v6.1.0: G17 Q1 in bloc separat (2.1.4.8), G00 doar in blocurile
# rapide (G00MODAL = OF, 2.1.4.1), G01 / G02 X Y I J / G03 X Y I J cu centrul I J absolut (SWCNC1 IC = OF) sau
# incremental fata de inceputul arcului (IC = ON) (2.1.4.3, 2.3.14), intrare elicoidala G23 X Y Z I J P
# (2.1.4.10), cote cu punct zecimal (2.1.1.4), F intreg mm/min.
MILL_KINDS = [("ext", "Contur exterior"), ("int", "Contur interior"), ("pocket", "Pocket (golire cu insule)")]
MILL_KIND = dict(MILL_KINDS)
MILL_VC = [(30, 38, 160), (20, 26, 110), (14, 18, 80), (24, 30, 120), (100, 130, 450), (50, 60, 220)]
MILL_TOL = 0.002                       # toleranta verificarii "freza nu taie in piesa" [mm]
MILL_SHORT = {"ext": "Ctr.ext", "int": "Ctr.int", "pocket": "Pocket"}
MILL_INFO = ("Alegeti operatia, apoi conturul pe desen. Traseul calculat apare pe desen: portocaliu = finisare, "
             "galben = degrosare cu adaos, albastru = golire, verde = intrare / iesire tangenta; sageata = sensul.\n"
             "Programul contine traseul CENTRULUI frezei (fara G41 / G42), in sensul avansului (frezare "
             "concordanta, axul M03), cu G01 / G02 / G03 si intrare elicoidala G23 la pocket, dupa manualul Fidia.")


def _seg_rev(g):
    g2 = dict(g, s=g["e"], e=g["s"])
    if g["k"] == "A":
        g2["ccw"] = not g["ccw"]
    return g2


def chain_reverse(segs):
    return [_seg_rev(g) for g in reversed(segs)]


def circle_segs(c, R):
    """Cerc -> doua semicercuri CCW (lant inchis)."""
    c = (float(c[0]), float(c[1]))
    a, b = (c[0] + R, c[1]), (c[0] - R, c[1])
    return [{"k": "A", "s": a, "e": b, "c": c, "R": R, "ccw": True},
            {"k": "A", "s": b, "e": a, "c": c, "R": R, "ccw": True}]


def seg_dir(g, at_end):
    """Directia de mers (vector unitar) la inceputul / sfarsitul elementului."""
    if g["k"] == "L":
        v = np.subtract(g["e"], g["s"])
    else:
        r = np.subtract(g["e"] if at_end else g["s"], g["c"])
        v = np.array((-r[1], r[0])) if g["ccw"] else np.array((r[1], -r[0]))
    n = float(np.hypot(v[0], v[1]))
    return v / n if n > 0 else np.array((1.0, 0.0))


def seg_len(g):
    if g["k"] == "L":
        return math.dist(g["s"], g["e"])
    return g["R"] * (_arc_theta(g) if math.dist(g["s"], g["e"]) > 1e-12 else 0.0)


def mill_sample(segs, step=0.05):
    """Punctele unui traseu (arcele impartite fin) - pentru verificari si desen."""
    pts = []
    for g in segs:
        if not pts or math.dist(pts[-1], g["s"]) > 1e-12:
            pts.append(tuple(g["s"]))
        if g["k"] == "A":
            th = _arc_theta(g) if math.dist(g["s"], g["e"]) > 1e-12 else 0.0
            n = max(2, min(720, int(math.ceil(th * g["R"] / step)), int(math.ceil(th / math.radians(2)))))
            a = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0])
            sg = 1 if g["ccw"] else -1
            for k in range(1, n):
                t = a + sg * th * k / n
                pts.append((g["c"][0] + g["R"] * math.cos(t), g["c"][1] + g["R"] * math.sin(t)))
        pts.append(tuple(g["e"]))
    return pts


def _mill_geo(g):
    if g["k"] == "L":
        v = np.subtract(g["e"], g["s"])
        return ("l", g["s"], v / max(float(np.hypot(*v)), 1e-300))
    return ("c", g["c"], g["R"])


def _mill_join(items, d):
    """Leaga elementele decalate: colt convex = arc de raza d in jurul varfului, colt concav = intersectie.
    -> (traseu, indicii elementelor care s-au intors / au disparut)."""
    n = len(items)
    cur = [dict(it) for it in items]
    corner = {}
    for i in range(n):
        a, b = cur[i], cur[(i + 1) % n]
        if math.dist(a["e"], b["s"]) < 1e-9:
            b["s"] = a["e"]
            continue
        ta, tb = seg_dir(a, True), seg_dir(b, False)
        cr = float(ta[0] * tb[1] - ta[1] * tb[0])
        dt = float(np.dot(ta, tb))
        V = a["o"]["e"]
        around = abs(math.dist(a["e"], V) - d) < 1e-6 and abs(math.dist(b["s"], V) - d) < 1e-6
        if (cr < -1e-9 or (abs(cr) <= 1e-9 and dt < 0)) and around:
            # colt convex (spre dreapta, freza pe stanga): ocolire pe arc de raza d, sens orar
            corner[i] = {"k": "A", "s": a["e"], "e": b["s"], "c": tuple(map(float, V)), "R": d, "ccw": False}
            continue
        if abs(cr) <= 1e-9 and dt > 0:
            corner[i] = {"k": "L", "s": a["e"], "e": b["s"]}   # aproape tangente: legatura scurta
            continue
        xs = _xsect(_mill_geo(a), _mill_geo(b))
        if not xs:
            return None, {i, (i + 1) % n}
        ref = ((a["e"][0] + b["s"][0]) / 2, (a["e"][1] + b["s"][1]) / 2)
        X = min(xs, key=lambda q: math.dist(q, ref))
        a["e"] = b["s"] = (float(X[0]), float(X[1]))
    bad = set()
    for i, g in enumerate(cur):
        if g["k"] == "L":
            v, vo = np.subtract(g["e"], g["s"]), np.subtract(g["o"]["e"], g["o"]["s"])
            if float(np.hypot(*v)) < 1e-9 or float(np.dot(v, vo)) <= 0:
                bad.add(i)
        else:
            if math.dist(g["s"], g["e"]) < 1e-9:
                if g["t0"] < 2 * math.pi - 1e-6:
                    bad.add(i)
            elif _arc_theta(g) > g["t0"] + 1e-7:
                bad.add(i)
    path = []
    for i, g in enumerate(cur):
        path.append(g)
        if i in corner:
            path.append(corner[i])
    return path, bad


def mill_offset(segs, side, d, obstacles=None):
    """Traseul centrului frezei pentru conturul inchis segs: side 'ext' (freza in afara, sens orar) sau
    'int' (in interior, sens trigonometric); d = raza frezei + adaos.  -> lista de elemente sau mesaj."""
    from shapely.geometry import Polygon, LineString
    if d <= 0:
        return "raza frezei trebuie sa fie > 0"
    if (chain_area(segs) > 0) != (side == "int"):
        segs = chain_reverse(segs)
    items = []
    for g in segs:
        if g["k"] == "L":
            (x1, y1), (x2, y2) = g["s"], g["e"]
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 1e-9:
                continue
            n = (-(y2 - y1) / L * d, (x2 - x1) / L * d)
            items.append({"k": "L", "s": (x1 + n[0], y1 + n[1]), "e": (x2 + n[0], y2 + n[1]), "o": g})
        else:
            R2 = g["R"] - d if g["ccw"] else g["R"] + d
            if R2 <= 1e-7:
                continue            # racordare concava mai mica decat raza frezei: ramane raza frezei
            c, R = g["c"], g["R"]
            f = lambda q, c=c, R=R, R2=R2: (c[0] + (q[0] - c[0]) * R2 / R, c[1] + (q[1] - c[1]) * R2 / R)
            items.append({"k": "A", "s": f(g["s"]), "e": f(g["e"]), "c": tuple(c), "R": R2, "ccw": g["ccw"],
                          "o": g, "t0": _arc_theta(g)})
    path = None
    for _it in range(len(items) + 3):
        if not items:
            return "scula prea mare: conturul dispare (latimea zonei e mai mica decat diametrul frezei)"
        path, bad = _mill_join(items, d)
        if not bad:
            break
        items = [it for i, it in enumerate(items) if i not in bad]
    else:
        return "nu s-a putut calcula traseul (contur prea complicat pentru diametrul ales)"
    if path is None:
        return "nu s-a putut calcula traseul (elemente fara intersectie)"
    pts = mill_sample(path)
    P = Polygon(pts)
    if not P.is_valid or abs(P.area) < 1e-9:
        return ("traseul se autointersecteaza: freza e prea mare pentru unele zone inguste ale conturului "
                "(alegeti o freza mai mica)")
    part = LineString(mill_sample(segs + segs[:1]))
    obs = [part] + list(obstacles or [])
    gap = min(LineString(pts).distance(o) for o in obs)
    if gap < d - MILL_TOL:
        return (f"freza ar taia in piesa (distanta minima {gap:.4f} < {d:.4f}): zone mai inguste decat "
                "diametrul frezei")
    return [{k: v for k, v in g.items() if k in ("k", "s", "e", "c", "R", "ccw")} for g in path]


def mill_start(path):
    """Traseul inchis rotit sa inceapa la mijlocul celei mai lungi linii (sau al celui mai lung arc),
    ca la ciclurile Fidia (apropiere la jumatatea laturii lungi)."""
    lines = [i for i, g in enumerate(path) if g["k"] == "L" and seg_len(g) > 1e-6]
    cand = lines or [i for i, g in enumerate(path) if seg_len(g) > 1e-6]
    if not cand:
        return path
    i = max(cand, key=lambda j: seg_len(path[j]))
    g = path[i]
    if g["k"] == "L":
        m = ((g["s"][0] + g["e"][0]) / 2, (g["s"][1] + g["e"][1]) / 2)
    else:
        a = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0])
        t = a + (1 if g["ccw"] else -1) * _arc_theta(g) / 2
        m = (g["c"][0] + g["R"] * math.cos(t), g["c"][1] + g["R"] * math.sin(t))
    g1, g2 = dict(g, e=m), dict(g, s=m)
    return [g2] + path[i + 1:] + path[:i] + [g1]


def mill_leads(path, rl, d, obstacles):
    """Intrare / iesire pe sfert de cerc tangent (ca DA = 0 la ciclurile Fidia), pe partea libera (stanga).
    Raza se micsoreaza daca nu incape. -> (intrare, iesire) sau (None, None)."""
    from shapely.geometry import LineString
    P = path[0]["s"]
    t = seg_dir(path[0], False)
    nl = np.array((-t[1], t[0]))
    rr = rl
    while rr >= max(0.05, 0.02 * d):
        Cl = np.array(P) + nl * rr
        S, E = tuple(map(float, Cl - t * rr)), tuple(map(float, Cl + t * rr))
        li = {"k": "A", "s": S, "e": tuple(P), "c": tuple(map(float, Cl)), "R": rr, "ccw": True}
        lo = {"k": "A", "s": tuple(P), "e": E, "c": tuple(map(float, Cl)), "R": rr, "ccw": True}
        back = {"k": "L", "s": E, "e": S}                 # la urmatoarea trecere in Z: inapoi la intrare
        ls = LineString(mill_sample([li, lo, back]))
        if all(ls.distance(o) >= d - MILL_TOL for o in obstacles):
            return li, lo
        rr /= 2
    return None, None


def mill_levels(z0, depth, vs):
    """Cotele Z ale trecerilor: adancimea impartita in pasi egali <= vs."""
    if depth <= 0:
        return []
    n = max(1, int(math.ceil(depth / vs - 1e-9))) if vs > 0 else 1
    return [z0 - depth * k / n for k in range(1, n + 1)]


def mill_cut_data(tool, mat, D, z=2, smax=None):
    """Turatia S si avansurile F (contur) / FA (patrundere) orientative pentru frezare."""
    ti = TOOL_TYPES.index(tool) if tool in TOOL_TYPES else 0
    mi = PIECE_MATERIALS.index(mat) if mat in PIECE_MATERIALS else 0
    D = max(float(D), 0.5)
    vc = MILL_VC[mi][ti]
    fz = (0.006 + 0.0035 * D) * FEED_K[mi] * (1.0 if ti == 2 else 0.7)
    fz = min(0.2, max(0.005, round(fz / 0.001) * 0.001))
    S = 1000 * vc / (math.pi * D)
    if smax:
        S = min(S, smax)
    S = int(round(S / 10) * 10) if S > 500 else max(int(round(S)), 1)
    F = max(int(round(S * fz * max(int(z), 1))), 1)
    return dict(S=S, F=F, FA=max(int(round(F * 0.3)), 1), vc=vc, fz=fz,
                text=f"Vc {vc} m/min, fz {fz:g} mm/dinte x {int(z)} dinti")


def exact_contours(ents):
    """Contururile inchise ca lanturi EXACTE (linii + arce): [(entitati, segs, inel_puncte)]."""
    out = []
    for ch, ring in closed_contours(ents):
        segs = None
        if len(ch) == 1 and ch[0].dxftype() == "CIRCLE":
            e = ch[0]
            segs = circle_segs((e.dxf.center.x, e.dxf.center.y), e.dxf.radius)
        else:
            try:
                prims = [P for o in ch for P in ent_prims(o)]
            except Exception:
                prims = []
            for P in prims:
                if P[0] == "A" and P[5] and circle_ring(P[1], P[2]) == ring:
                    segs = circle_segs(P[1][:2], P[2])
            rest = [P for P in prims if not (P[0] == "A" and P[5])]
            if segs is None and rest:
                res = order_segments(rest)
                if res and res[1]:
                    segs = res[0]
        if segs is None:                                   # rezerva: poligonul inelului
            segs = [{"k": "L", "s": ring[k], "e": ring[(k + 1) % len(ring)]} for k in range(len(ring))]
        out.append((ch, segs, ring))
    return out


def pocket_climb(region, D, step, stock, qs=32):
    """Golire (degrosare) cu treceri paralele cu conturul, TOATE in sensul avansului (zona golita pe stanga):
    inelele exterioare CCW, cele din jurul insulelor CW. Nivelurile (si pasul micsorat daca e nevoie) vin
    din pocket_paths. Trecerea spre alt inel: legatura dreapta dus-intors, in zona permisa centrului frezei.
    -> dict(paths, helix, ...) sau mesaj."""
    from shapely.geometry import LineString, Point, Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import nearest_points
    res = pocket_paths(region, D, step, stock, True, qs)
    if isinstance(res, str):
        return res
    C, dists, r = res["C"], res["dists"], D / 2
    rings = []
    for lv, d_ in enumerate(dists):
        Ck = C if d_ == 0 else C.buffer(-d_, quad_segs=qs)
        if Ck.is_empty:
            continue
        Ck = _separate(Ck, POCKET_MIN_GAP / 2, qs, opening=d_ > 0)
        for p in getattr(Ck, "geoms", [Ck]):
            if p.is_empty or p.geom_type != "Polygon":
                continue
            p = orient(p, 1.0)
            for ring in [p.exterior] + list(p.interiors):
                co = list(ring.coords)
                if len(co) >= 4:
                    R_ = _ring_rec(co, lv)
                    if R_["L"] >= 8 * POCKET_MIN_GAP:
                        rings.append(R_)
    if not rings:
        return "nu s-a putut genera traiectoria"
    gaps = [dists[q + 1] - dists[q] for q in range(len(dists) - 1)] or [step]
    gmax = max(gaps)
    n = len(rings)
    adj = [[] for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if abs(rings[i]["lv"] - rings[j]["lv"]) == 1:
                g_ = gaps[min(rings[i]["lv"], rings[j]["lv"])] * 1.08 + 1e-6
                if rings[i]["ls"].distance(rings[j]["ls"]) <= g_:
                    adj[i].append(j)
                    adj[j].append(i)
    Cok = C.buffer(1e-6)
    link_ok = lambda p, q: math.dist(p, q) < 1e-9 or Cok.contains(LineString([p, q]))
    visited = [False] * n

    def visit(i, s0):
        R = rings[i]
        L = R["L"]
        visited[i] = True
        kids = [c for c in adj[i] if not visited[c]]
        for c in kids:
            visited[c] = True
        exc = []
        for c in kids:
            Q = rings[c]
            pA, _pB = nearest_points(R["ls"], Q["ls"])
            ok = None
            for sa in [R["ls"].project(pA)] + [L * t / 32 for t in range(32)]:
                A = _ring_at(R, sa)[0]
                B = nearest_points(Point(A), Q["ls"])[1]
                B = (B.x, B.y)
                if math.dist(A, B) <= gmax * 1.6 + 1e-6 and link_ok(A, B):
                    ok = ((sa - s0) % L, A, B)
                    break
            if ok is None:
                visited[c] = False                    # se incearca din alt inel sau ca drum separat
                continue
            exc.append((ok, c))
        exc.sort(key=lambda t: t[0][0])
        out, u_prev = [], 0.0
        for (u, A, B), c in exc:
            out += _ring_walk(R, s0 + u_prev, u - u_prev, 1)
            out += visit(c, rings[c]["ls"].project(Point(B)))
            out.append(A)                             # inapoi pe aceeasi legatura
            u_prev = u
        out += _ring_walk(R, s0 + u_prev, L - u_prev, 1)
        return out

    root = max(range(n), key=lambda i: (rings[i]["lv"], -rings[i]["L"]))
    # intrare elicoidala in zona cea mai adanca (centrul = punctul cel mai departat de margini)
    helix = None
    try:
        from shapely.ops import polylabel
        zone = Polygon(rings[root]["pts"])
        cen = polylabel(zone, tolerance=max(0.01, 0.01 * D)) if zone.is_valid and zone.area > 1e-9 \
            else zone.representative_point()
        room = C.boundary.distance(cen) if C.contains(cen) else 0.0
        rh = min(0.5 * r, 0.9 * room)
        if rh >= 0.15 * r:
            H = (cen.x + rh, cen.y)
            s0 = rings[root]["ls"].project(Point(H))
            if link_ok(H, _ring_at(rings[root], s0)[0]):
                helix = ((cen.x, cen.y), rh)
    except Exception:
        helix = None
    if helix is None:
        s0 = 0.0
    paths = [visit(root, s0)]
    while not all(visited):                            # inele neconectabile: drumuri separate (retragere)
        i = max((j for j in range(n) if not visited[j]), key=lambda j: rings[j]["lv"])
        paths.append(visit(i, 0.0))

    def clean(p):
        q = [p[0]]
        for x in p[1:]:
            if math.dist(x, q[-1]) > 1e-6:
                q.append(x)
        return q
    paths = [clean([(float(x), float(y)) for x, y in p]) for p in paths]
    # programul mai scurt: punctele aproape coliniare (abatere < 1 micron) se elimina
    paths = [list(LineString(p).simplify(0.001, preserve_topology=False).coords) if len(p) > 2 else p
             for p in paths]
    return {"paths": paths, "helix": helix, "step_used": res.get("step_used", step), "cleared": res["cleared"],
            "levels": len(dists), "C": C}


def _elem_th(g):
    return _arc_theta(g) if math.dist(g["s"], g["e"]) > 1e-12 else 2 * math.pi


def elem_point(g, t):
    """Punctul elementului la fractiunea t (0 = inceput, 1 = sfarsit)."""
    if g["k"] == "L":
        return (g["s"][0] + (g["e"][0] - g["s"][0]) * t, g["s"][1] + (g["e"][1] - g["s"][1]) * t)
    a = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0]) + (1 if g["ccw"] else -1) * _elem_th(g) * t
    return (g["c"][0] + g["R"] * math.cos(a), g["c"][1] + g["R"] * math.sin(a))


def _arc_t(g, phi):
    """Fractiunea t a unghiului phi pe arc (None daca phi nu e pe arc)."""
    a0 = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0])
    th = _elem_th(g)
    u = ((phi - a0) * (1 if g["ccw"] else -1)) % (2 * math.pi)
    return u / th if u <= th + 1e-12 else None


def elem_nearest(g, p):
    """(distanta, t) - punctul elementului cel mai apropiat de p."""
    if g["k"] == "L":
        v = np.subtract(g["e"], g["s"])
        L2 = float(np.dot(v, v))
        t = 0.0 if L2 < 1e-24 else min(1.0, max(0.0, float(np.dot(np.subtract(p, g["s"]), v)) / L2))
        return math.dist(p, elem_point(g, t)), t
    t = _arc_t(g, math.atan2(p[1] - g["c"][1], p[0] - g["c"][0]))
    if t is not None:
        return abs(math.dist(p, g["c"]) - g["R"]), min(1.0, t)
    d0, d1 = math.dist(p, g["s"]), math.dist(p, g["e"])
    return (d0, 0.0) if d0 <= d1 else (d1, 1.0)


def elem_split(g, ts):
    ts = sorted(t for t in ts if 1e-9 < t < 1 - 1e-9)
    pts = [tuple(g["s"])] + [elem_point(g, t) for t in ts] + [tuple(g["e"])]
    return [dict(g, s=pts[i], e=pts[i + 1]) for i in range(len(pts) - 1)]


def path_start_at(path, p):
    """Traseul inchis rotit sa inceapa in punctul lui cel mai apropiat de p (elementul se imparte acolo)."""
    i, (_d, t) = min(((i, elem_nearest(g, p)) for i, g in enumerate(path)), key=lambda it: it[1][0])
    if t < 1e-9:
        return path[i:] + path[:i]
    if t > 1 - 1e-9:
        return path[i + 1:] + path[:i + 1]
    g1, g2 = elem_split(path[i], [t])
    return [g2] + path[i + 1:] + path[:i] + [g1]


def _elem_rect_ts(g, rc):
    """Fractiunile t in care elementul taie marginile dreptunghiului rc = (x1, y1, x2, y2)."""
    x1, y1, x2, y2 = rc
    out = []
    for axis, val, lo, hi in ((0, x1, y1, y2), (0, x2, y1, y2), (1, y1, x1, x2), (1, y2, x1, x2)):
        if g["k"] == "L":
            a, b = g["s"][axis], g["e"][axis]
            if abs(b - a) < 1e-15:
                continue
            ts = [(val - a) / (b - a)]
        else:
            u = (val - g["c"][axis]) / g["R"]
            if abs(u) > 1:
                continue
            u = max(-1.0, min(1.0, u))
            phis = (math.acos(u), -math.acos(u)) if axis == 0 else (math.asin(u), math.pi - math.asin(u))
            ts = [t for t in (_arc_t(g, ph) for ph in phis) if t is not None]
        for t in ts:
            if 0 < t < 1:
                q = elem_point(g, t)[1 - axis]
                if lo - 1e-9 <= q <= hi + 1e-9:
                    out.append(t)
    return out


def split_by_rects(elems, rects):
    """Traseul impartit in bucati in afara / in interiorul dreptunghiurilor: [(in_zona, elemente)]."""
    if not rects:
        return [(False, list(elems))]
    inside = lambda q: any(a + 1e-7 < q[0] < c - 1e-7 and b + 1e-7 < q[1] < d - 1e-7 for a, b, c, d in rects)
    out = []
    for g in elems:
        ts = [t for rc in rects for t in _elem_rect_ts(g, rc)]
        for sub in elem_split(g, ts):
            f = inside(elem_point(sub, 0.5))
            if out and out[-1][0] == f:
                out[-1][1].append(sub)
            else:
                out.append((f, [sub]))
    return out


def split_loop_by_rects(elems, rects):
    """Ca split_by_rects, pentru un traseu INCHIS: bucata din afara zonelor care trece prin inceputul traseului
    ramane intreaga. -> lista de bucati in afara zonelor."""
    parts = split_by_rects(elems, rects)
    outs = [els for inz, els in parts if not inz]
    if len(parts) > 1 and not parts[0][0] and not parts[-1][0] and len(outs) > 1:
        outs = [outs[-1] + outs[0]] + outs[1:-1]
    return outs


def ext_rings(segs, part, d, qs=32):
    """Traseele (inchise) ale centrului la distanta d in jurul piesei, in sensul avansului: exacte (linii + arce)
    cand se poate, altfel din offsetul shapely (exteriorul orar, golurile trigonometric)."""
    from shapely.geometry.polygon import orient
    p = mill_offset(segs, "ext", d, [])
    if isinstance(p, list):
        return [p]
    out = []
    Q = part.buffer(d, quad_segs=qs)
    for poly in getattr(Q, "geoms", [Q]):
        if poly.is_empty or poly.geom_type != "Polygon":
            continue
        poly = orient(poly, -1.0)
        for ring in [poly.exterior] + list(poly.interiors):
            co = [tuple(map(float, c)) for c in ring.coords]
            el = [{"k": "L", "s": co[i], "e": co[i + 1]} for i in range(len(co) - 1) if math.dist(co[i], co[i + 1]) > 1e-9]
            if len(el) >= 3:
                out.append(el)
    return out


def _elem_seg_ts(g, a, b):
    """Fractiunile t in care elementul taie segmentul a-b."""
    out = []
    ax_, ay_ = a
    dx, dy = b[0] - a[0], b[1] - a[1]
    if g["k"] == "L":
        (x1, y1), (x2, y2) = g["s"], g["e"]
        ex, ey = x2 - x1, y2 - y1
        den = ex * dy - ey * dx
        if abs(den) < 1e-15:
            return out
        t = ((ax_ - x1) * dy - (ay_ - y1) * dx) / den
        u = ((ax_ - x1) * ey - (ay_ - y1) * ex) / den
        if 0 < t < 1 and -1e-12 <= u <= 1 + 1e-12:
            out.append(t)
        return out
    cx, cy, R = g["c"][0], g["c"][1], g["R"]
    fx, fy = ax_ - cx, ay_ - cy
    A = dx * dx + dy * dy
    if A < 1e-24:
        return out
    B = 2 * (fx * dx + fy * dy)
    C = fx * fx + fy * fy - R * R
    disc = B * B - 4 * A * C
    if disc < 0:
        return out
    sq = math.sqrt(disc)
    for u in ((-B - sq) / (2 * A), (-B + sq) / (2 * A)):
        if -1e-12 <= u <= 1 + 1e-12:
            t = _arc_t(g, math.atan2(fy + u * dy, fx + u * dx))
            if t is not None and 0 < t < 1:
                out.append(t)
    return out


def clip_path(elems, poly):
    """Bucatile traseului inchis care sunt in interiorul poligonului (in ordinea traseului; bucata care trece
    prin inceputul traseului se lipeste). -> [[elemente]] ; [elems] daca tot traseul e inauntru."""
    from shapely.geometry import Point
    from shapely.prepared import prep
    P = prep(poly)
    edges = []
    for ring in [poly.exterior] + list(poly.interiors):
        co = list(ring.coords)
        edges += [(co[i], co[i + 1]) for i in range(len(co) - 1)]
    subs = []
    for g in elems:
        if g["k"] == "L":
            xs, ys = (g["s"][0], g["e"][0]), (g["s"][1], g["e"][1])
            bb = (min(xs), min(ys), max(xs), max(ys))
        else:
            bb = (g["c"][0] - g["R"], g["c"][1] - g["R"], g["c"][0] + g["R"], g["c"][1] + g["R"])
        ts = []
        for a, b in edges:
            if max(a[0], b[0]) < bb[0] or min(a[0], b[0]) > bb[2] or max(a[1], b[1]) < bb[1] or min(a[1], b[1]) > bb[3]:
                continue
            ts += _elem_seg_ts(g, a, b)
        for sub in elem_split(g, ts):
            subs.append((P.contains(Point(elem_point(sub, 0.5))), sub))
    if all(f for f, _ in subs):
        return [list(elems)]
    pieces, cur = [], None
    for f, sub in subs:
        if f:
            if cur is None:
                cur = []
                pieces.append(cur)
            cur.append(sub)
        else:
            cur = None
    if len(pieces) > 1 and subs[0][0] and subs[-1][0]:
        pieces[0] = pieces.pop() + pieces[0]
    return pieces


MILL_LIFT_COST = 100.0       # o retragere (G00 sus, rapid, coborare) "costa" cat 100 mm de avans la adancime


def _seg_line(A, B):
    return {"k": "L", "s": tuple(A), "e": tuple(B)}


def mill_order(pieces, S, part, mat, boxes, r, check=True, first_from_S=True, stepover=0.0, ways=()):
    """Ordinea trecerilor (bucati de traseu, fiecare cu sens fix = sensul avansului) si legaturile dintre ele, cu
    cat mai putine retrageri: dupa o trecere se continua cu trecerea vecina (aceeasi parte a piesei), o trecere
    interioara doar dupa cele exterioare de langa ea. Legatura la adancime numai prin zona deja golita sau prin aer
    (inapoi pe trecerea facuta, direct sau prin punctul de intrare S), la >= r de piesa si fara zone de restrictie;
    altfel retragere si coborare in S (sau la inceputul trecerii).
    pieces = [dict(el, k)] (k = indicele inelului, 0 = cel mai exterior).
    -> [dict(el, lift, at, legs)] in ordinea de lucru."""
    from shapely.geometry import LineString, Polygon
    n = len(pieces)
    if not n:
        return []
    for p in pieces:
        p["ls"] = LineString(mill_sample(p["el"], 0.3))
        p["sw"] = p["ls"].buffer(r, quad_segs=8)
    ks = sorted({p["k"] for p in pieces if not p.get("last")})
    gap = {}
    for a, b in zip(ks, ks[1:]):
        gap[b] = a
    deps = []
    for p in pieces:
        kp = gap.get(p["k"])
        lim = 2.0 * r + 1e-6
        if p.get("last"):                                # conturul final: dupa toata degrosarea
            deps.append({j for j, q in enumerate(pieces) if not q.get("last")})
        else:
            deps.append({j for j, q in enumerate(pieces) if kp is not None and q["k"] == kp
                         and q["ls"].distance(p["ls"]) <= lim})
    cleared = [Polygon()]

    def leg_ok(A, B, chk=True):
        if math.dist(A, B) < 1e-9:
            return True
        L = LineString([A, B])
        if L.distance(part) < r - MILL_TOL or any(L.intersection(b).length > 1e-6 for b in boxes):
            return False
        if chk and check and mat is not None and L.length > 1.5 * stepover + 1e-6:    # pas lateral: permis
            unc = L.buffer(0.9 * r, quad_segs=8).intersection(mat).difference(cleared[0])
            if unc.area > 0.05 * r:
                return False
        return True

    def route(A, prev, B):
        """Cea mai scurta legatura la adancime A -> B sau None."""
        best = None
        heads = [([], A)]                                # de unde pleaca legatura: din A sau inapoi pe trecerea facuta
        if prev is not None:
            heads.append((chain_reverse(prev["el"]), prev["el"][0]["s"]))
        W = list(ways)                                   # ocolire prin colturile din aer (1 sau 2 colturi)
        mids = [[], [S]] + [[w] for w in W] + [[w, W[(i_ + k) % len(W)]] for i_, w in enumerate(W) for k in (1, -1)]
        cands = []
        for head, P0 in heads:
            for mid in mids:
                pts = [P0] + mid + [B]
                cands.append(head + [_seg_line(pts[j], pts[j + 1]) for j in range(len(pts) - 1)])
        for legs in cands:
            legs = [g for g in legs if seg_len(g) > 1e-9]
            if all(g["k"] == "A" or leg_ok(g["s"], g["e"]) for g in legs):
                c = sum(seg_len(g) for g in legs)
                if best is None or c < best[0]:
                    best = (c, legs)
        return best

    out, done, pos, prev = [], set(), tuple(S), None
    remaining = set(range(n))
    while remaining:
        avail = [i for i in remaining if deps[i] <= done] or list(remaining)
        avail.sort(key=lambda i: (math.dist(pos, pieces[i]["el"][0]["s"]), pieces[i]["k"]))
        best = None
        for i in avail[:6]:
            el_i = pieces[i]["loop"](pos) if pieces[i].get("loop") else pieces[i]["el"]
            B = el_i[0]["s"]
            if prev is None and first_from_S:
                rt = (math.dist(S, B), [_seg_line(S, B)]) if leg_ok(S, B, chk=False) else None
            else:
                rt = route(pos, prev, B)
            if rt is not None:
                cand = (rt[0], pieces[i]["k"], i, False, None, rt[1], el_i)
            else:
                at, legs = (S, [_seg_line(S, B)]) if leg_ok(S, B) and math.dist(S, B) > 1e-9 else (B, [])
                cand = (MILL_LIFT_COST + math.dist(pos, at), pieces[i]["k"], i, True, at, legs, el_i)
            if best is None or cand[:2] < best[:2]:
                best = cand
        _c, _k, i, lift, at, legs, el_i = best
        p = dict(pieces[i], el=el_i)
        out.append({"el": el_i, "lift": lift, "at": at, "legs": [g for g in legs if seg_len(g) > 1e-9]})
        cl = cleared[0].union(p["sw"])
        for g in legs:                                   # intrarea din S taie si ea material
            if g["k"] == "L":
                cl = cl.union(LineString([g["s"], g["e"]]).buffer(r, quad_segs=8))
        cleared[0] = cl
        done.add(i)
        remaining.discard(i)
        pos, prev = p["el"][-1]["e"], p
    return out


def mill_ext(segs, D, blank, stock, step, start, zones, lead):
    """Contur exterior. start = punctul de INTRARE (acolo coboara freza pe fiecare nivel, apoi merge spre contur);
    None = intrarea tangenta automata. Fara semifabricat: o singura traiectorie pe contur. Cu semifabricat (poligon):
    treceri paralele cu conturul, de la margine spre piesa, doar in limitele semifabricatului (freza nu se plimba
    in aer in afara lui), apoi conturul. zones = dreptunghiuri (x1, y1, x2, y2) cu prinderi: acolo scula urca la
    Z retragere. -> dict(seq, passes, S, zones, part, finish_levels) sau mesaj."""
    from shapely.geometry import LineString, Polygon, Point, box
    r = D / 2.0
    part = Polygon(mill_sample(segs)).buffer(0)
    stock = max(stock, 0.0) if blank is not None else 0.0
    zx = [(min(a, c) - r, min(b, d) - r, max(a, c) + r, max(b, d) + r) for a, b, c, d in (zones if blank is not None else ())]
    boxes = [box(*z) for z in zx]
    if start is not None:
        if part.distance(Point(start)) < r + stock - MILL_TOL:
            return (f"punctul de intrare e prea aproape de piesa: freza Ø{ro_num(D)} ar taia in contur "
                    f"(trebuie la cel putin {ro_num(r + stock)} mm de piesa)")
        if any(b.contains(Point(start)) for b in boxes):
            return "punctul de intrare e intr-o zona de restrictie"
    if blank is not None and (blank.is_empty or blank.difference(part).area < 1e-6):
        return "semifabricatul nu are material in afara conturului"
    fin = mill_offset(segs, "ext", r, [])
    if isinstance(fin, str):
        return fin
    fin = path_start_at(fin, start) if start else mill_start(fin)
    wall = LineString(mill_sample(segs + segs[:1]))
    li, lo = mill_leads(fin, r if lead is None else lead, r, [wall])
    warn = []
    if li is not None and boxes and any(LineString(mill_sample([li, lo])).intersects(b) for b in boxes):
        li = lo = None
    if li is not None and start is not None and LineString([start, li["s"]]).distance(part) < r - MILL_TOL:
        li = None                                   # din punctul ales direct pe contur (cel mai scurt drum)
    if li is None and start is None:
        warn.append("intrarea tangenta nu incape: se intra direct pe traseu")
    S = tuple(start) if start is not None else (li["s"] if li else fin[0]["s"])
    rough, ds = [], []
    if blank is not None:
        s_ = min(max(step or r, 0.05 * D), D)
        base = r + stock
        ds = [base] if stock > 1e-9 else []
        cov = base + r
        while blank.difference(part.buffer(cov - 1e-4, quad_segs=64)).area > 1e-6:
            d = (ds[-1] if ds else r) + s_
            ds.append(d)
            cov = d + r
            if len(ds) > 2000:
                return "prea multe treceri (pasul lateral e prea mic fata de semifabricat)"
        # centrul frezei doar unde freza atinge semifabricatul (nu se plimba in aer)
        E = blank.buffer(0.95 * r, join_style=2)
        for k, d in enumerate(reversed(ds)):                  # de la margine spre piesa
            for rg in ext_rings(segs, part, d):
                pcs = clip_path(rg, E)
                if not zx and len(pcs) == 1 and pcs[0] == list(rg):
                    # inel intreg: bucla, incepe cel mai aproape de pozitia sculei
                    rough.append({"el": rg, "k": k, "loop": lambda pos, rg=rg: path_start_at(rg, pos)})
                    continue
                whole = len(pcs) == 1 and pcs[0] == list(rg)
                for pc in pcs:
                    for els in (split_loop_by_rects(pc, zx) if whole else
                                [e for inz, e in split_by_rects(pc, zx) if not inz]):
                        rough.append({"el": els, "k": k})
        # verificare: nu ramane material neacoperit
        cover = part.buffer(0)
        for pc in [p["el"] for p in rough] + [fin]:
            cover = cover.union(LineString(mill_sample(pc, 0.1)).buffer(r))
        left = blank.difference(cover)
        if left.area > 0.2:
            warn.append(f"atentie: raman ~{left.area:.2f} mm² de material neatins (micsorati pasul lateral)")
    full = ([li] if li else []) + fin + ([lo] if lo else [])
    fpcs = [{"el": els, "k": len(ds), "last": True} for els in
            ([full] if not zx else (split_loop_by_rects(full, zx) if not (li or lo) else
                                    [e for inz, e in split_by_rects(full, zx) if not inz]))]
    if not zx:
        rl = r if lead is None else lead

        def loop(pos):
            """Conturul ca bucla: incepe cel mai aproape de pozitia sculei (cu intrare / iesire tangenta)."""
            p = path_start_at(fin, pos)
            a, b = mill_leads(p, rl, r, [wall])
            if a and LineString([pos, a["s"]]).distance(part) < r - MILL_TOL:
                a = None                               # direct din pozitia sculei pe contur
            return ([a] if a else []) + p + ([b] if b else [])
        fpcs[0]["loop"] = loop
    mat = blank.difference(part) if blank is not None else None
    ways = []
    if blank is not None:                                  # colturile zonei de lucru (in aer, langa semifabricat)
        bx1, by1, bx2, by2 = blank.buffer(0.95 * r, join_style=2).bounds
        ways = [(bx1, by1), (bx2, by1), (bx2, by2), (bx1, by2)]
    if blank is None:
        steps, fsteps = mill_order(fpcs, S, part, None, boxes, r, check=False, ways=ways), []
    elif stock <= 1e-9:
        steps, fsteps = mill_order(rough + fpcs, S, part, mat, boxes, r, stepover=s_, ways=ways), []
    else:
        steps = mill_order(rough, S, part, mat, boxes, r, stepover=s_, ways=ways)
        fsteps = mill_order(fpcs, S, part, None, boxes, r, check=False, ways=ways)
    seq = [p["el"] for p in rough]
    return {"passes": [{"side": "ext", "path": fin, "li": li, "lo": lo, "d": r}], "rough": None, "warn": warn,
            "seq": seq, "rings": seq if blank is not None else None, "ring_d": list(reversed(ds)), "zones": zx,
            "part": part, "S": S, "finish_levels": stock <= 1e-9, "steps": steps, "fsteps": fsteps,
            "lifts": sum(1 for st in steps if st["lift"])}


def mill_plan(kind, contours, D, stock=0.0, step=None, lead=None, helix=True, start=None, blank=None,
              zones=()):
    """Toate traseele unei operatii de frezare (fara Z): contours = [(segs, rol)] cu rol 'outer' / 'island'.
    kind: 'ext' / 'int' (un singur contur) sau 'pocket' (exterior + insule).
    Contur exterior: start = punctul de pornire ales (None = mijlocul laturii celei mai lungi); fara semifabricat
    (blank None) o singura traiectorie; cu semifabricat (poligon shapely) adaosul se curata pana la contur, cu
    zonele de restrictie zones = [(x1, y1, x2, y2)].
    -> dict(passes=[{kind, path, li, lo}], rough=..., info) sau mesaj."""
    from shapely.geometry import LineString, Polygon
    r = D / 2.0
    if D <= 0:
        return "diametrul frezei trebuie sa fie > 0"
    lead = r if lead is None else lead
    bounds = [LineString(mill_sample(s + s[:1])) for s, _role in contours]
    out = {"passes": [], "rough": None, "warn": []}

    def contour_pass(segs, side, d, obst):
        p = mill_offset(segs, side, d, obst)
        if isinstance(p, str):
            return p
        p = path_start_at(p, start) if start and side == "ext" else mill_start(p)
        li, lo = mill_leads(p, lead, d, [LineString(mill_sample(segs + segs[:1]))] + list(obst))
        if li is None:
            out["warn"].append("intrarea tangenta nu incape: se intra direct pe traseu")
        return {"side": side, "path": p, "li": li, "lo": lo, "d": d}

    if kind == "ext":
        return mill_ext(contours[0][0], D, blank, stock, step, start, list(zones or ()), lead)
    if kind == "int":
        segs = contours[0][0]
        obst = bounds[1:] if kind == "int" else []        # insulele din interior: freza nu le atinge
        if stock > 1e-9:
            ps = contour_pass(segs, kind, r + stock, obst)
            if isinstance(ps, str):
                return ps
            ps["rough"] = True
            out["passes"].append(ps)
        ps = contour_pass(segs, kind, r, obst)
        if isinstance(ps, str):
            return ps
        out["passes"].append(ps)
        return out
    # pocket: degrosare in sensul avansului (cu adaos) + finisare exacta pe pereti si insule
    outer = [s for s, role in contours if role == "outer"][0]
    isl = [s for s, role in contours if role == "island"]
    region = pocket_region(segs_ring(outer), [segs_ring(s) for s in isl])
    rough = pocket_climb(region, D, step or 0.5 * D, max(stock, 0.0))
    if isinstance(rough, str):
        return rough
    out["rough"] = rough
    for segs, side in [(outer, "int")] + [(s, "ext") for s in isl]:
        others = [b for b, (s2, _r) in zip(bounds, contours) if s2 is not segs]
        ps = contour_pass(segs, side, r, others)
        if isinstance(ps, str):
            return ("finisarea peretelui exterior" if side == "int" else "finisarea unei insule") + ": " + ps
        out["passes"].append(ps)
    return out


def _nc_arc(g, o, ij_incr):
    """Bloc G02 / G03 X Y I J (I J absolute sau incrementale fata de inceputul arcului)."""
    cx, cy = (g["c"][0] - g["s"][0], g["c"][1] - g["s"][1]) if ij_incr else (g["c"][0] - o[0], g["c"][1] - o[1])
    return (f"{'G03' if g['ccw'] else 'G02'} X{nc_num(g['e'][0] - o[0])} Y{nc_num(g['e'][1] - o[1])} "
            f"I{nc_num(cx)} J{nc_num(cy)}")


def nc_path(elems, o, ij_incr, F=None):
    """Elementele traseului -> blocuri G01 / G02 / G03 (arcele de peste 180° se impart in doua)."""
    out = []
    first = True
    for g in elems:
        fs = f" F{F}" if first and F else ""
        if g["k"] == "L":
            if math.dist(g["s"], g["e"]) < 5e-4:
                continue
            out.append(f"G01 X{nc_num(g['e'][0] - o[0])} Y{nc_num(g['e'][1] - o[1])}{fs}")
            first = False
            continue
        th = _arc_theta(g) if math.dist(g["s"], g["e"]) > 1e-9 else 2 * math.pi
        if g["R"] * th < 5e-4:
            continue
        if th * g["R"] < 0.002 or g["R"] < 0.0015:     # arc minuscul: linie
            out.append(f"G01 X{nc_num(g['e'][0] - o[0])} Y{nc_num(g['e'][1] - o[1])}{fs}")
            first = False
            continue
        parts = [g]
        if th > math.pi + 1e-9:                         # cerc intreg / arc mare: doua blocuri
            a = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0]) + (1 if g["ccw"] else -1) * th / 2
            m = (g["c"][0] + g["R"] * math.cos(a), g["c"][1] + g["R"] * math.sin(a))
            parts = [dict(g, e=m), dict(g, s=m)]
        for q in parts:
            out.append(_nc_arc(q, o, ij_incr) + fs)
            fs, first = "", False
    return out


def nc_points(pts, o, F=None, prev=None):
    """Polilinie (degrosare pocket) -> blocuri G01 (punctele identice dupa rotunjire se sar);
    prev = pozitia curenta a sculei (nu se mai scrie)."""
    out = []
    last = (nc_num(prev[0] - o[0]), nc_num(prev[1] - o[1])) if prev else None
    for k, (x, y) in enumerate(pts):
        X, Y = nc_num(x - o[0]), nc_num(y - o[1])
        if (X, Y) == last:
            continue
        out.append(f"G01 X{X} Y{Y}" + (f" F{F}" if F and not out else ""))
        last = (X, Y)
    return out


def _mill_ext_blocks(op, s, blk, com, levels):
    """Contur exterior: pe fiecare nivel freza coboara in punctul de intrare S, apoi trecerile in ordinea din plan
    (aceeasi parte cat mai mult, legaturi la adancime prin zona golita); retragere G00 la Z retragere doar unde
    planul o cere (zone de restrictie / nicio legatura sigura)."""
    from shapely.geometry import LineString, box
    plan, o, ij = op["plan"], op["o"], s.get("ij_incr", False)
    z0, ra, zs = s.get("z0", 0.0), op["ra"], op["zs"]
    zr = op.get("zr", zs)
    F, FA, r = op["F"], op["FA"], op["D"] / 2.0
    X = lambda p: f"X{nc_num(p[0] - o[0])} Y{nc_num(p[1] - o[1])}"
    zones, part, S = plan["zones"], plan["part"], plan["S"]
    boxes = [box(*z) for z in zones]
    st = {"pos": None, "z": None, "deep": False, "first": True}

    def safe(A, B):
        if math.dist(A, B) < 1e-9:
            return True
        L = LineString([A, B])
        return L.distance(part) >= r - MILL_TOL and not any(L.intersection(b).length > 1e-6 for b in boxes)

    def lift():
        if st["deep"]:
            blk(f"G00 Z{nc_num(zr)}")
            st["deep"] = False

    def plunge(P, zl, zp):
        lift()
        blk(f"G00 {X(P)}")
        if st["first"]:
            blk(f"G00 Z{nc_num(zs)}")
            st["first"] = False
        blk(f"G00 Z{nc_num(zp + ra)}")
        blk(f"G01 Z{nc_num(zl)} F{FA}")
        st.update(pos=tuple(P), z=zl, deep=True)

    x1, y1, x2, y2 = part.bounds
    m = r + 1.0
    corners = [(x1 - m, y1 - m), (x2 + m, y1 - m), (x2 + m, y2 + m), (x1 - m, y2 + m)]

    def back_to_S():
        """Drumul la adancime (nivelul abia terminat e golit) pana in S: direct sau pe langa piesa prin 1-2
        colturi ale dreptunghiului din jurul ei. -> lista de puncte sau None."""
        A = st["pos"]
        cands = [[S]] + [[c, S] for c in corners] + [[corners[i], corners[(i + k) % 4], S]
                                                     for i in range(4) for k in (1, 3)]
        best = None
        for pts in cands:
            chain = [A] + pts
            if all(safe(chain[j], chain[j + 1]) for j in range(len(chain) - 1)):
                L = sum(math.dist(chain[j], chain[j + 1]) for j in range(len(chain) - 1))
                if best is None or L < best[0]:
                    best = (L, pts)
        return best[1] if best else None

    def enter(zl, zp):
        """Inceputul nivelului: freza in S la adancimea zl (coborare in S); fara retragere daca se poate."""
        way = back_to_S() if st["deep"] else None
        if way is not None:
            first = True
            for P in way:
                if math.dist(st["pos"], P) > 5e-4:
                    blk(f"G01 {X(P)}" + (f" F{F}" if first else ""))
                    first = False
                st["pos"] = tuple(P)
            blk(f"G01 Z{nc_num(zl)} F{FA}")
            st.update(pos=tuple(S), z=zl)
        else:
            plunge(S, zl, zp)

    def steps(lst, zl, zp):
        for k, stp in enumerate(lst):
            if stp["lift"] or (k == 0 and not stp["legs"] and math.dist(st["pos"], stp["el"][0]["s"]) > 5e-4):
                plunge(stp["at"] if stp["at"] is not None else stp["el"][0]["s"], zl, zp)
            for b in nc_path(stp["legs"] + stp["el"], o, ij, F):
                blk(b)
            st["pos"] = stp["el"][-1]["e"]

    if plan.get("seq"):
        com(f"INTRARE (COBORARE) IN X{nc_num(S[0] - o[0])} Y{nc_num(S[1] - o[1])}; {len(plan['seq'])} TRECERI "
            f"DE DEGROSARE, {plan.get('lifts', 0)} RETRAGERI PE NIVEL")
    else:
        com(f"INTRARE (COBORARE) IN X{nc_num(S[0] - o[0])} Y{nc_num(S[1] - o[1])}")
    if zones:
        com(f"{len(zones)} ZONE DE RESTRICTIE: PESTE ELE SCULA TRECE LA Z{nc_num(zr)}")
    for q, zl in enumerate(levels):
        zp = z0 if q == 0 else levels[q - 1]
        com(f"NIVEL {q + 1}: Z{nc_num(zl)}")
        enter(zl, zp)
        steps(plan["steps"], zl, zp)
    if plan.get("fsteps"):
        lift()
        com("FINISARE CONTUR")
        for q, zl in enumerate(levels):
            zp = z0 if q == 0 else levels[q - 1]
            enter(zl, zp)
            steps(plan["fsteps"], zl, zp)
    lift()
    blk(f"G00 Z{nc_num(zs)}")


def fidia_mill_blocks(k, op, s, blk, com):
    """Blocurile unei operatii de frezare (contur exterior / interior, pocket) pentru Fidia."""
    o, ij = op["o"], s.get("ij_incr", False)
    z0, ra, zs = s.get("z0", 0.0), op["ra"], op["zs"]
    F, FA = op["F"], op["FA"]
    levels = mill_levels(z0, op["depth"], op["vs"])
    plan = op["plan"]
    X = lambda p: f"X{nc_num(p[0] - o[0])} Y{nc_num(p[1] - o[1])}"
    zsafe = z0 + ra
    com(f"OP {k}: {MILL_KIND[op['kind']].upper()} - FREZA D{nc_num(op['D'])} {op['tool']} Z{op['z']} - ADANCIME "
        f"{nc_num(op['depth'])} IN {len(levels)} TRECERI - SENSUL AVANSULUI, FARA COMPENSARE (TRASEUL CENTRULUI)")
    blk(f"M06 T{op['T']}")
    blk(f"S{op['S']} M03")
    if s.get("coolant", True):
        blk("M08")

    def leads(ps):
        return ([ps["li"]] if ps["li"] else []), ([ps["lo"]] if ps["lo"] else [])

    def entry(ps):
        return ps["li"]["s"] if ps["li"] else ps["path"][0]["s"]

    if op["kind"] == "ext" and "S" in plan:
        _mill_ext_blocks(op, s, blk, com, levels)
    elif op["kind"] in ("ext", "int"):
        for ps in plan["passes"]:
            if ps.get("rough"):
                com(f"DEGROSARE CU ADAOS {nc_num(ps['d'] - op['D'] / 2)}")
            elif len(plan["passes"]) > 1:
                com("FINISARE")
            li, lo = leads(ps)
            S = entry(ps)
            blk(f"G00 {X(S)}")
            blk(f"G00 Z{nc_num(zs)}")
            blk(f"G00 Z{nc_num(zsafe)}")
            for q, zl in enumerate(levels):
                blk(f"G01 Z{nc_num(zl)} F{FA}")
                for b in nc_path(li + ps["path"] + lo, o, ij, F):
                    blk(b)
                if q < len(levels) - 1 and lo:
                    blk(f"G01 {X(S)}")                 # pe partea libera, inapoi la intrare
            blk(f"G00 Z{nc_num(zs)}")
    else:
        rough = plan["rough"]
        zp = z0
        for q, zl in enumerate(levels):
            com(f"NIVEL {q + 1}: Z{nc_num(zl)} - DEGROSARE")
            for pi, pts in enumerate(rough["paths"]):
                if pi == 0 and rough["helix"]:
                    (cx, cy), rh = rough["helix"]
                    H = (cx + rh, cy)
                    blk(f"G00 {X(H)}")
                    if q == 0:
                        blk(f"G00 Z{nc_num(zs)}")
                    blk(f"G00 Z{nc_num(zp + ra)}")
                    dz = zp + ra - zl
                    pitch = min(2 * math.pi * rh * math.tan(math.radians(op.get("ramp", 3.0))), op["vs"])
                    turns = max(1, int(math.ceil(dz / max(pitch, 1e-3) - 1e-9)))
                    I, J = (cx - H[0], cy - H[1]) if ij else (cx - o[0], cy - o[1])
                    blk(f"G23 {X(H)} Z{nc_num(zl)} I{nc_num(I)} J{nc_num(J)} P{nc_num(360 * turns)} F{FA}")
                    circ = circle_segs((cx, cy), rh)          # o rotatie la fund: fundul plan
                    for b in nc_path(circ, o, ij, F):
                        blk(b)
                    for b in nc_points([H] + pts, o, prev=H):
                        blk(b)
                else:
                    if q == 0 and pi == 0:                 # intai X Y sus, apoi coborarea
                        blk(f"G00 {X(pts[0])}")
                        blk(f"G00 Z{nc_num(zs)}")
                        blk(f"G00 Z{nc_num(zsafe)}")
                    else:
                        blk(f"G00 Z{nc_num(zsafe)}")
                        blk(f"G00 {X(pts[0])}")
                        blk(f"G00 Z{nc_num(zp + ra)}")
                    blk(f"G01 Z{nc_num(zl)} F{FA}")
                    first = nc_points(pts, o, F)
                    for b in first:
                        blk(b)
            com(f"NIVEL {q + 1}: FINISARE PERETI" + (" SI INSULE" if len(plan["passes"]) > 1 else ""))
            for ps in plan["passes"]:
                li, lo = leads(ps)
                S = entry(ps)
                blk(f"G00 Z{nc_num(zsafe)}")
                blk(f"G00 {X(S)}")
                # rapid pana langa nivel doar daca intrarea e in zona golita (raza intrarii > adaosul ramas)
                if ps["li"] and ps["li"]["R"] >= op.get("stock_r", 0.003) + 0.01:
                    blk(f"G00 Z{nc_num(zl + ra)}")
                blk(f"G01 Z{nc_num(zl)} F{FA}")
                for b in nc_path(li + ps["path"] + lo, o, ij, F):
                    blk(b)
            blk(f"G00 Z{nc_num(zsafe)}")
            zp = zl
        blk(f"G00 Z{nc_num(zs)}")
    blk("M09")
    blk("M05")


# ======================================================================= elemente de constructie + profil
CONS_LAYER = "CONSTRUCTIE"


def ensure_cons_layer(doc):
    if CONS_LAYER not in doc.layers:
        lt = "CENTER" if "CENTER" in doc.linetypes else "CONTINUOUS"
        doc.layers.add(CONS_LAYER, color=8, linetype=lt)


def is_cons_entity(e):
    """Element de constructie: linie infinita (XLINE) sau geometrie pe stratul CONSTRUCTIE."""
    t = e.dxftype()
    return t in INF_TYPES or (t in ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE")
                              and e.dxf.get("layer", "0").upper() == CONS_LAYER)


INF_TYPES = ("XLINE", "RAY")          # linie infinita / semi-infinita (dupa Trim pe o linie infinita)


def xline_pd(e):
    p, d = e.dxf.start, e.dxf.unit_vector
    L = math.hypot(d.x, d.y) or 1.0
    return (p.x, p.y), (d.x / L, d.y / L)


def xline_dist(e, q):
    (px, py), (dx, dy) = xline_pd(e)
    if e.dxftype() == "RAY" and (q[0] - px) * dx + (q[1] - py) * dy < 0:
        return math.hypot(q[0] - px, q[1] - py)            # in spatele punctului de start
    return abs((q[0] - px) * dy - (q[1] - py) * dx)


def inf_prim(e, box):
    """XLINE / RAY taiata la dreptunghiul box -> ("L", a, b) sau None (RAY: a = punctul de start)."""
    p, d = xline_pd(e)
    P = clip_xline(p, d, box)
    if P is None or e.dxftype() != "RAY":
        return P
    t0 = (P[1][0] - p[0]) * d[0] + (P[1][1] - p[1]) * d[1]
    t1 = (P[2][0] - p[0]) * d[0] + (P[2][1] - p[1]) * d[1]
    if t1 <= 0:
        return None
    return ("L", p if t0 < 0 else P[1], P[2])


def clip_xline(p, d, box):
    """Linia infinita prin p cu directia d, taiata la dreptunghiul box (x0, y0, x1, y1) -> ("L", a, b) sau None."""
    x0, y0, x1, y1 = box
    t0, t1 = -1e300, 1e300
    for pc, dc, lo, hi in ((p[0], d[0], x0, x1), (p[1], d[1], y0, y1)):
        if abs(dc) < 1e-15:
            if not lo <= pc <= hi:
                return None
            continue
        a, b = (lo - pc) / dc, (hi - pc) / dc
        t0, t1 = max(t0, min(a, b)), min(t1, max(a, b))
    if t1 - t0 < 1e-9:
        return None
    return ("L", (p[0] + d[0] * t0, p[1] + d[1] * t0), (p[0] + d[0] * t1, p[1] + d[1] * t1))


def cons_box(doc, extra=()):
    """Dreptunghi mare in jurul desenului (pentru liniile infinite)."""
    ext = bbox.extents([e for e in doc.modelspace() if e.dxftype() not in INF_TYPES])
    xs = [p[0] for p in extra]
    ys = [p[1] for p in extra]
    for e in doc.modelspace():
        if e.dxftype() in INF_TYPES:
            p = e.dxf.start
            xs.append(p.x)
            ys.append(p.y)
    if ext.has_data:
        xs += [ext.extmin.x, ext.extmax.x]
        ys += [ext.extmin.y, ext.extmax.y]
    if not xs:
        xs, ys = [0.0], [0.0]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    s = max(max(xs) - min(xs), max(ys) - min(ys), 10.0) * 10 + 1000.0
    return cx - s, cy - s, cx + s, cy + s


def cons_prims(doc, box):
    """Primitivele elementelor de constructie (liniile infinite taiate la box)."""
    out = []
    for e in doc.modelspace():
        if not is_cons_entity(e):
            continue
        try:
            if e.dxftype() in INF_TYPES:
                P = inf_prim(e, box)
                if P:
                    out.append(P)
            else:
                out += ent_prims(e)
        except Exception:
            continue
    return out


def split_prims(prims, tol=1e-9):
    """Fiecare primitiva taiata in punctele de intersectie cu celelalte -> muchii (L / A)."""
    pts = [[] for _ in prims]
    for i in range(len(prims)):
        for j in range(i + 1, len(prims)):
            try:
                X = inter_prims(prims[i], prims[j])
            except Exception:
                X = []
            for q in X:
                pts[i].append(q)
                pts[j].append(q)
    edges = []
    for P, X in zip(prims, pts):
        if P[0] == "L":
            a, b = P[1], P[2]
            L2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
            if L2 < tol:
                continue
            ts = sorted({0.0, 1.0} | {round(((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / L2, 12)
                                      for q in X})
            ts = [t for t in ts if -1e-12 <= t <= 1 + 1e-12]
            for t0, t1 in zip(ts, ts[1:]):
                if (t1 - t0) * math.sqrt(L2) > 1e-7:
                    edges.append(("L", (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0),
                                  (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)))
        else:
            c, r = P[1], P[2]
            angs = sorted({round(math.degrees(math.atan2(q[1] - c[1], q[0] - c[0])) % 360, 10) for q in X})
            if P[5]:
                if not angs:
                    edges.append(P)
                    continue
                if len(angs) == 1:
                    edges.append(("A", c, r, angs[0], angs[0] + 360.0, False))
                    continue
                for a1, a2 in zip(angs, angs[1:] + [angs[0] + 360.0]):
                    edges.append(("A", c, r, a1 % 360, a2 % 360 if a2 % 360 != a1 % 360 else a2, False))
            else:
                a1, sp = P[3] % 360, _span(P)
                rel = sorted({0.0, sp} | {(a - a1) % 360 for a in angs if 1e-9 < (a - a1) % 360 < sp - 1e-9})
                for u0, u1 in zip(rel, rel[1:]):
                    if (u1 - u0) > 1e-7:
                        edges.append(("A", c, r, (a1 + u0) % 360, (a1 + u1) % 360, False))
    return edges


def _prim_mid(P):
    if P[0] == "L":
        return (P[1][0] + P[2][0]) / 2, (P[1][1] + P[2][1]) / 2
    return _pt_at(P, P[3] + _span(P) / 2)


def region_profile(doc, pt):
    """Zona inchisa de elementele de constructie in care se afla pt -> lista de inele, fiecare inel =
    ("CIRCLE", c, r) sau ("POLY", [(x, y, bulge), ...]). Primul inel este conturul exterior.
    Ridica ValueError cu explicatia daca punctul nu e intr-o zona inchisa."""
    from shapely.geometry import LineString, Point
    from shapely.ops import unary_union, polygonize
    box = cons_box(doc, [pt])
    prims = cons_prims(doc, box)
    if not prims:
        raise ValueError("nu exista elemente de constructie (butonul Constructie)")
    edges = split_prims(prims)
    canon = {}                                           # capete identice pentru muchiile care se intalnesc

    def cp(q):
        k = (round(q[0], 6), round(q[1], 6))
        return canon.setdefault(k, (float(q[0]), float(q[1])))
    lines = []
    for E in edges:
        if E[0] == "L":
            lines.append(LineString([cp(E[1]), cp(E[2])]))
        else:
            n = max(9, int(_span(E) / 2)) | 1                 # numar impar: mijlocul arcului e varf
            xs, ys = prim_xy(E, n)
            pts = list(zip(xs, ys))
            full = E[5] or abs(_span(E) - 360) < 1e-9
            pts[0] = cp(_pt_at(E, E[3]))
            pts[-1] = pts[0] if full else cp(_pt_at(E, E[3] + _span(E)))
            lines.append(LineString(pts))
    faces = [f for f in polygonize(unary_union(lines)) if f.area > 1e-12]
    P = Point(pt)
    cand = [f for f in faces if f.contains(P)]
    if not cand:
        raise ValueError("punctul nu este intr-o zona inchisa de elementele de constructie")
    face = min(cand, key=lambda f: f.area)
    fb = face.bounds
    if fb[0] <= box[0] + 1e-6 or fb[1] <= box[1] + 1e-6 or fb[2] >= box[2] - 1e-6 or fb[3] >= box[3] - 1e-6:
        raise ValueError("zona nu este inchisa (se intinde pana la liniile infinite fara capat)")
    diag = math.hypot(fb[2] - fb[0], fb[3] - fb[1])
    tol = 1e-7 * max(1.0, diag)
    rings = [face.exterior] + list(face.interiors)
    per = [[] for _ in rings]
    for E in edges:
        m = Point(_prim_mid(E))
        d = [rg.distance(m) for rg in rings]
        k = min(range(len(rings)), key=lambda i: d[i])
        if d[k] <= tol:
            per[k].append(E)
    out = []
    for es in per:
        if len(es) == 1 and es[0][0] == "A" and (es[0][5] or abs(_span(es[0]) - 360) < 1e-6):
            out.append(("CIRCLE", es[0][1], es[0][2]))
            continue
        res = order_segments([E if E[0] == "L" else ("A", E[1], E[2], E[3] % 360, E[4] % 360, False) for E in es])
        if not res or not res[1]:
            raise ValueError("conturul zonei nu se poate inchide (elemente suprapuse sau tangente)")
        segs, _ = res
        out.append(("POLY", [(round(g["s"][0], 10) + 0.0, round(g["s"][1], 10) + 0.0, _seg_bulge(g)) for g in segs]))
    return out


def regular_polygon(n, dia, inner=False, cx=0.0, cy=0.0, rot=0.0):
    """Varfurile poligonului regulat cu n laturi. dia = diametrul cercului exterior (varfurile pe cerc) sau,
    cu inner=True, al cercului interior (laturile tangente la cerc). rot = 0 -> latura de jos orizontala."""
    if n < 3 or n != int(n):
        raise ValueError("numarul de laturi trebuie intreg, minim 3")
    if dia <= 0:
        raise ValueError("diametrul trebuie > 0")
    n = int(n)
    R = dia / 2 / (math.cos(math.pi / n) if inner else 1.0)
    a0 = -90.0 - 180.0 / n + rot
    return [(round(cx + R * math.cos(math.radians(a0 + 360.0 * k / n)), 10) + 0.0,
             round(cy + R * math.sin(math.radians(a0 + 360.0 * k / n)), 10) + 0.0) for k in range(n)]


def polygon_data(n, dia, inner=False):
    n = int(n)
    c = math.cos(math.pi / n)
    R = dia / 2 / (c if inner else 1.0)
    r = R * c
    a = 2 * R * math.sin(math.pi / n)
    return dict(R=R, r=r, a=a, P=n * a, A=n * a * r / 2, ang=180.0 * (n - 2) / n,
                flats=(2 * r if n % 2 == 0 else R + r), corners=(2 * R if n % 2 == 0 else None))


KEY_APPID = "DXFMGR_ALEZAJ"


def key_tag(doc, e, uid, role, std=None):
    """Leaga conturul alezajului (role "P") si cotele lui ("D", "B", "T") prin acelasi id."""
    if KEY_APPID not in doc.appids:
        doc.appids.new(KEY_APPID)
    x = [(1000, "ALEZAJ"), (1000, uid), (1000, role)]
    if std is not None:
        x.append((1070, 1 if std else 0))
    e.set_xdata(KEY_APPID, x)


def key_info(e):
    """(uid, rol, std) pentru un element al unui alezaj cu pana, altfel None."""
    try:
        if e.has_xdata(KEY_APPID):
            v = [t.value for t in e.get_xdata(KEY_APPID)]
            if len(v) >= 3 and v[0] == "ALEZAJ":
                return v[1], v[2], (bool(v[3]) if len(v) > 3 else False)
    except Exception:
        pass
    return None


def key_geom(pl):
    """Parametrii alezajului citit din conturul lui (merge si dupa mutare / rotire / oglindire):
    dict(d, b, depth, cx, cy, ang) sau None daca nu mai are forma (4 varfuri, un arc)."""
    from ezdxf.math import bulge_to_arc
    try:
        V = [tuple(p) for p in pl.get_points("xyb")]
    except Exception:
        return None
    if pl.dxftype() != "LWPOLYLINE" or len(V) != 4 or not pl.closed or abs(V[2][2]) < 1e-12 \
            or any(abs(V[i][2]) > 1e-12 for i in (0, 1, 3)):
        return None
    c, _a1, _a2, r = bulge_to_arc(V[2][:2], V[3][:2], V[2][2])
    M_ = ((V[0][0] + V[1][0]) / 2, (V[0][1] + V[1][1]) / 2)
    N_ = ((V[2][0] + V[3][0]) / 2, (V[2][1] + V[3][1]) / 2)
    L = math.hypot(N_[0] - c.x, N_[1] - c.y)
    if L < 1e-12:
        return None
    u = ((N_[0] - c.x) / L, (N_[1] - c.y) / L)
    depth = (M_[0] - c.x) * u[0] + (M_[1] - c.y) * u[1] - r
    rd = lambda v: round(float(v), 10) + 0.0
    return dict(d=rd(2 * r), b=rd(math.dist(V[0][:2], V[1][:2])), depth=rd(depth), cx=rd(c.x), cy=rd(c.y),
                ang=rd(math.degrees(math.atan2(u[1], u[0]))))


def fmt_num(v, dec):
    return f"{v:.{dec}f}".replace(".", ",")


def scale_label(r):
    if r < 1:
        return f"{1 / r:g}:1"
    return f"1:{r:g}"


def make_sheet(doc, rec, fmt="A4", bw=True):
    """Construieste o plansa (matplotlib Figure) cu desenul la scara si cartus."""
    W, H = PAPER[fmt]
    fig = Figure(figsize=(W / 25.4, H / 25.4))
    fa = fig.add_axes([0, 0, 1, 1])
    fa.set_xlim(0, W)
    fa.set_ylim(0, H)
    fa.axis("off")

    ml, m = 20, 10                     # margine stanga (indosariere) / restul
    fa.add_patch(Rectangle((ml, m), W - ml - m, H - 2 * m, fill=False, lw=1.0))

    tbw, tbh = 180, 36
    tx0, ty0 = W - m - tbw, m

    # zona desenului: deasupra cartusului
    dx0, dy0, dx1, dy1 = ml + 4, ty0 + tbh + 4, W - m - 4, H - m - 4
    aw, ah = dx1 - dx0, dy1 - dy0
    ax = fig.add_axes([dx0 / W, dy0 / H, aw / W, ah / H])

    msp = doc.modelspace()
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE,
                        color_policy=ColorPolicy.BLACK if bw else ColorPolicy.COLOR)
    Frontend(RenderContext(doc), MatplotlibBackend(ax, adjust_figure=False),
             config=cfg).draw_layout(msp, finalize=True)

    scale_txt = "-"
    ext = bbox.extents(msp)
    if ext.has_data:
        ufac = UNIT_MM.get(doc.units, 1.0)
        ew, eh = ext.size.x * ufac, ext.size.y * ufac
        need = max(ew / aw, eh / ah, 1e-9) * 1.04
        r = next((s for s in STD_SCALES if s >= need), None)
        if r is None:
            r = need
            scale_txt = "fara scara"
        else:
            scale_txt = scale_label(r)
        cx, cy = ext.center.x, ext.center.y
        hw, hh = aw * r / ufac / 2, ah * r / ufac / 2
        ax.set_aspect("auto")
        ax.set_xlim(cx - hw, cx + hw)
        ax.set_ylim(cy - hh, cy + hh)
    ax.axis("off")

    # ---- cartus
    rh = tbh / 4
    fa.add_patch(Rectangle((tx0, ty0), tbw, tbh, fill=False, lw=1.0))
    for i in range(1, 4):
        fa.plot([tx0, tx0 + tbw], [ty0 + i * rh] * 2, color="k", lw=0.5)
    split = tx0 + 130
    fa.plot([split, split], [ty0, ty0 + 3 * rh], color="k", lw=0.5)

    def cell(x, y, label, value, fs=8.5, bold=False, width=None):
        value = fara_diacritice(value)
        fa.text(x + 1.5, y + rh - 1.0, label, fontsize=5.5, va="top", color="0.35")
        if width:
            value = textwrap.shorten(str(value), width=width, placeholder="…")
        fa.text(x + 1.5, y + rh * 0.36, value, fontsize=fs, va="center",
                fontweight="bold" if bold else "normal")

    y3, y2, y1, y0 = ty0 + 3 * rh, ty0 + 2 * rh, ty0 + rh, ty0
    cell(tx0, y3, "Denumire", rec["denumire"], fs=11, bold=True, width=60)
    cell(tx0, y2, "Cod", rec["cod"], fs=10, bold=True, width=45)
    cell(split, y2, "Scara", scale_txt)
    cell(tx0, y1, "Destinatie", rec["destinatie"] or "-", width=55)
    cell(split, y1, "Format", fmt)
    cell(tx0, y0, "Descriere", (rec["descriere"] or "-").replace("\n", " "), fs=7, width=85)
    cell(split, y0, "Data", today())
    return fig


def sheet_to_pdf(doc, rec, path, fmt="A4", bw=True):
    fig = make_sheet(doc, rec, fmt, bw)
    fig.savefig(path, format="pdf")


def merge_pdfs(paths, out):
    try:
        import pymupdf
    except ImportError:
        import fitz as pymupdf
    res = pymupdf.open()
    for p in paths:
        with pymupdf.open(p) as d:
            res.insert_pdf(d)
    res.save(out)
    res.close()


# ============================================================ nota de comanda
def _register_fonts():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "RO" in pdfmetrics.getRegisteredFontNames():
        return "RO", "RO-B"
    fdir = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    for reg, bold in (("arial.ttf", "arialbd.ttf"), ("calibri.ttf", "calibrib.ttf"),
                      ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")):
        if os.path.exists(os.path.join(fdir, reg)):
            pdfmetrics.registerFont(TTFont("RO", os.path.join(fdir, reg)))
            bp = os.path.join(fdir, bold)
            pdfmetrics.registerFont(TTFont("RO-B", bp if os.path.exists(bp) else os.path.join(fdir, reg)))
            return "RO", "RO-B"
    return "Helvetica", "Helvetica-Bold"


def order_pdf(path, info, items):
    """info: dict(numar, data, beneficiar, furnizor, termen, observatii, anexe)
       items: list of dict(cod, denumire, destinatie, descriere, cantitate, um)"""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer

    f, fb = _register_fonts()
    st = ParagraphStyle("n", fontName=f, fontSize=10, leading=13)
    st_small = ParagraphStyle("s", parent=st, fontSize=8.5, leading=10.5)
    st_b = ParagraphStyle("b", parent=st, fontName=fb)
    st_title = ParagraphStyle("t", parent=st, fontName=fb, fontSize=16, leading=20, alignment=1)
    st_center = ParagraphStyle("c", parent=st, alignment=1)

    def P(t, s=st):
        t = fara_diacritice(t).replace("&", "&amp;").replace("<", "&lt;").replace("\n", "<br/>")
        return Paragraph(t, s)

    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm,
                            title=f"Nota de comanda nr. {info['numar']}")
    story = []
    hdr = Table([[P(info.get("beneficiar") or "", st_b),
                  P(f"Nr. {info['numar']} / {info['data']}", ParagraphStyle("r", parent=st, alignment=2))]],
                colWidths=[110 * mm, 67 * mm])
    hdr.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [hdr, Spacer(1, 10 * mm), P("NOTA DE COMANDA", st_title),
              P(f"nr. {info['numar']} din {info['data']}", st_center), Spacer(1, 8 * mm)]

    meta = [[P("Catre (furnizor / executant):", st_b), P(info.get("furnizor") or "")],
            [P("Termen de livrare:", st_b), P(info.get("termen") or "")]]
    t = Table(meta, colWidths=[55 * mm, 122 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story += [t, Spacer(1, 4 * mm),
              P("Va rugam sa ne livrati / executati urmatoarele repere, conform desenelor anexate:"),
              Spacer(1, 3 * mm)]

    rows = [[P(h, st_b) for h in ("Nr.", "Cod desen", "Denumire", "Destinatie", "Descriere", "Cant.", "UM")]]
    for i, it in enumerate(items, 1):
        rows.append([P(i, st_small), P(it["cod"], st_small), P(it["denumire"], st_small),
                     P(it["destinatie"], st_small), P(it["descriere"], st_small),
                     P(it["cantitate"], st_small), P(it["um"], st_small)])
    cw = [11, 28, 38, 30, 45, 14, 11]
    tbl = Table(rows, colWidths=[c * mm for c in cw], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E6E6E6")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (5, 1), (5, -1), "RIGHT"),
    ]))
    story += [tbl, Spacer(1, 6 * mm)]
    if info.get("observatii"):
        story += [P("Observatii:", st_b), P(info["observatii"]), Spacer(1, 4 * mm)]
    if info.get("anexe"):
        story += [P(f"Anexe: {info['anexe']}"), Spacer(1, 4 * mm)]
    story.append(Spacer(1, 14 * mm))
    sig = Table([[P("Intocmit,", st_center), P("Aprobat,", st_center)],
                 [P(info.get("intocmit") or "", st_center), P("", st_center)],
                 [P("Semnatura ......................", st_center),
                  P("Semnatura ......................", st_center)]],
                colWidths=[88 * mm, 88 * mm])
    story.append(sig)
    doc.build(story)


# ============================================================ verificare / curatare DXF importat
DXF_CHECKS = [   # cheie, titlu, se repara, bifat implicit, de ce e o problema, ce face curatarea
    ("blocks", "Blocuri (INSERT)", True, True,
     "Geometria din blocuri nu se poate edita, cota sau exporta ca profil.",
     "Blocurile se descompun in elementele lor (si blocurile din blocuri)."),
    ("flat", "Elemente 3D: Z diferit de 0 sau extrudare inversata", True, True,
     "Elementele au cota Z sau sunt desenate 'cu fata in jos' (extrudare -Z): arcele apar oglindite in unele "
     "programe si la masina, iar capetele nu se mai leaga.",
     "Elementele se aduc in planul XY (Z = 0, extrudare +Z); forma vazuta de sus ramane aceeasi."),
    ("tilted", "Elemente in plan inclinat", False, False,
     "Elementul nu este in planul XY; nu se poate aduce in XY fara sa i se schimbe forma.",
     ""),
    ("zero", "Elemente de lungime zero", True, True,
     "Linii cu capetele in acelasi punct, cercuri / arce de raza 0, polilinii fara lungime: incurca unirea "
     "contururilor si programele CNC.",
     "Se sterg."),
    ("dup", "Elemente duplicate (unul peste altul)", True, True,
     "Acelasi element desenat de doua ori (sau o linie peste latura unei polilinii): freza / laserul trece de "
     "doua ori, contururile nu se inchid corect.",
     "Se sterge dublura (polilinia ramane)."),
    ("overlap", "Linii / arce suprapuse partial", True, True,
     "Linii coliniare (sau arce cu acelasi centru si raza) care se acopera partial.",
     "Elementele suprapuse se reunesc intr-unul singur."),
    ("pvert", "Varfuri dublate in polilinii", True, True,
     "Polilinia are doua varfuri consecutive in acelasi punct (latura de lungime zero).",
     "Varfurile dublate se elimina."),
    ("noise", "Zgomot numeric in coordonate", True, True,
     "Coordonate de tipul 49,9999999 in loc de 50 (erori de rotunjire ale programului care a scris fisierul).",
     "Valorile aflate la mai putin de 0,0000005 mm de o valoare cu 2 zecimale se rotunjesc (49,9999999 -> 50)."),
    ("gaps", "Goluri mici intre capete", True, True,
     "Contururi care par inchise, dar intre doua capete ramane un gol foarte mic: nu se pot face offset, "
     "pocket, frezare de contur sau export de profil inchis.",
     "Capetele se unesc (capatul liniei / poliliniei se muta in celalalt capat; intre doua arce se pune o "
     "linie scurta)."),
    ("open", "Capete libere (contururi deschise)", False, False,
     "Capete care nu se leaga de nimic (golul e mai mare decat golul maxim ales). Contururile deschise nu se "
     "pot freza ca piesa inchisa.",
     ""),
    ("short", "Elemente foarte scurte (sub 0,01 mm)", False, False,
     "Bucati de linie / arc aproape de zero: de obicei resturi de la conversii.",
     ""),
    ("spline", "Curbe SPLINE / ELIPSA", True, False,
     "Multe masini (si cicluri CNC) nu accepta spline sau elipse.",
     "Se transforma in polilinie din segmente scurte (abatere maxima 0,001 mm)."),
    ("other", "Elemente neacceptate (hasura, solid, imagine, 3D ...)", True, False,
     "Nu sunt geometrie de profil; la export si la masina deranjeaza.",
     "Se sterg."),
    ("layers", "Elemente pe straturi oprite / inghetate", False, False,
     "Nu se vad pe ecran, dar exista in fisier si ajung la masina.",
     ""),
    ("units", "Unitati de masura diferite de mm", False, False,
     "Fisierul declara alte unitati decat mm (de ex. inch): dimensiunile pot fi de 25,4 ori mai mici.",
     ""),
]
DXF_CHECK = {k[0]: k for k in DXF_CHECKS}
DXF_GAP = 0.01            # golul maxim implicit intre capete care se unesc [mm]
DXF_SHORT = 0.01          # elementele mai scurte sunt raportate [mm]
_DXF_TOL = 1e-6           # lungime zero [mm]
_DXF_OK_TYPES = set(GEOM_TYPES) | {"DIMENSION", "TEXT", "MTEXT", "POINT", "INSERT", "XLINE", "RAY", "LEADER",
                                   "MLEADER", "ATTDEF", "ATTRIB", "VIEWPORT"}
_UNITS = {1: "inch", 2: "picior", 3: "mila", 5: "cm", 6: "m", 7: "km", 8: "microinch", 9: "mil", 10: "yard",
          11: "angstrom", 12: "nanometru", 13: "micron", 14: "dm"}


def create_item(doc, P, a):
    """Primitiva ('L'/'A'), ('POLY', tip, puncte xyb, inchis) sau ('XL'/'RAY', punct, directie)
    -> entitate noua in modelspace-ul desenului doc."""
    msp = doc.modelspace()
    if P[0] == "XL":
        return msp.add_xline(P[1], P[2], dxfattribs=a)
    if P[0] == "RAY":
        return msp.add_ray(P[1], P[2], dxfattribs=a)
    if P[0] == "POLY":
        _, typ, pts, closed = P
        if typ == "LWPOLYLINE" and doc.dxfversion > "AC1009":
            return msp.add_lwpolyline(pts, format="xyb", close=closed, dxfattribs=a)
        return msp.add_polyline2d(pts, format="xyb", close=closed, dxfattribs=a)
    return add_prim(msp, P, a)


_PC = {}   # cache primitive pentru verificare: id(entitate) -> (entitate, primitive)


def _fast_prims(e):
    """Ca ent_prims, dar rapid la LWPOLYLINE (direct din varfuri) si memorat pe durata unei verificari."""
    c = _PC.get(id(e))
    if c is not None and c[0] is e:
        return c[1]
    if e.dxftype() == "LWPOLYLINE":
        from ezdxf.math import bulge_to_arc
        v = np.asarray(e.lwpoints.values, dtype=float).reshape(-1, 5)
        pts = [(x, y, b) for x, y, b in v[:, (0, 1, 4)].tolist()]
        n = len(pts)
        out = []
        for i in range(n if e.closed else n - 1):
            x1, y1, b = pts[i]
            x2, y2, _ = pts[(i + 1) % n]
            if abs(b) < 1e-12:
                out.append(("L", (x1, y1), (x2, y2)))
            elif math.hypot(x2 - x1, y2 - y1) > 1e-12:
                cc, a1, a2, r = bulge_to_arc((x1, y1), (x2, y2), b)
                out.append(("A", (cc[0], cc[1]), r, math.degrees(a1) % 360, math.degrees(a2) % 360, False))
            else:
                out.append(("L", (x1, y1), (x2, y2)))
    else:
        out = ent_prims(e)
    _PC[id(e)] = (e, out)
    return out


def _prim_len(P):
    if P[0] == "L":
        return math.dist(P[1], P[2])
    return P[2] * math.radians(_span(P))


def _ext_kind(e):
    """'ok' (extrudare +Z), 'flip' (-Z) sau 'tilt' (plan inclinat)."""
    ex = e.dxf.get("extrusion", (0, 0, 1))
    if abs(ex[0]) > 1e-9 or abs(ex[1]) > 1e-9:
        return "tilt"
    return "flip" if ex[2] < 0 else "ok"


def wcs_prims(e):
    """Primitivele entitatii in coordonatele lumii (XY), tinand cont de extrudare si de Z.
    None daca elementul e intr-un plan inclinat."""
    t = e.dxftype()
    if t == "LINE":
        s, n = e.dxf.start, e.dxf.end
        return [("L", (s.x, s.y), (n.x, n.y))]
    if t in ("ARC", "CIRCLE"):
        k = _ext_kind(e)
        if k == "tilt":
            return None
        c = e.ocs().to_wcs(e.dxf.center)
        r = e.dxf.radius
        if t == "CIRCLE":
            return [("A", (c.x, c.y), r, 0.0, 360.0, True)]
        a1, a2 = e.dxf.start_angle % 360, e.dxf.end_angle % 360
        if k == "flip":
            a1, a2 = (180 - a2) % 360, (180 - a1) % 360
        return [("A", (c.x, c.y), r, a1, a2, False)]
    if t == "LWPOLYLINE" or (t == "POLYLINE" and e.is_2d_polyline):
        if _ext_kind(e) == "tilt":
            return None
        out = []
        for v in e.virtual_entities():
            p = wcs_prims(v)
            if p is None:
                return None
            out += p
        return out
    if t == "POLYLINE" and e.is_3d_polyline:
        zs = {round(v.dxf.location.z, 6) for v in e.vertices}
        if len(zs) > 1:
            return None
        pts = [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]
        if e.is_closed and len(pts) > 2:
            pts.append(pts[0])
        return [("L", pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    return ent_prims(e)


def _flat_state(e):
    """'ok', 'flat' (se poate aduce in XY) sau 'tilt' (plan inclinat)."""
    t = e.dxftype()
    try:
        if t == "LINE":
            return "flat" if abs(e.dxf.start.z) > 1e-9 or abs(e.dxf.end.z) > 1e-9 else "ok"
        if t in ("ARC", "CIRCLE"):
            k = _ext_kind(e)
            if k == "tilt":
                return "tilt"
            return "flat" if k == "flip" or abs(e.dxf.center.z) > 1e-9 else "ok"
        if t == "LWPOLYLINE":
            k = _ext_kind(e)
            if k == "tilt":
                return "tilt"
            return "flat" if k == "flip" or abs(e.dxf.get("elevation", 0.0)) > 1e-9 else "ok"
        if t == "POLYLINE":
            if e.is_3d_polyline:
                zs = [v.dxf.location.z for v in e.vertices]
                if max(zs, default=0) - min(zs, default=0) > 1e-9:
                    return "tilt"
                return "flat"
            if not e.is_2d_polyline:
                return "ok"
            k = _ext_kind(e)
            if k == "tilt":
                return "tilt"
            return "flat" if k == "flip" or abs(e.dxf.get("elevation", (0, 0, 0))[2]) > 1e-9 else "ok"
    except Exception:
        pass
    return "ok"


def _items_for(e, prims, typ=None):
    """Elemente noi (pentru create_item) cu primitivele date si atributele lui e."""
    at = ent_attribs(e)
    t = typ or e.dxftype()
    if t in ("LWPOLYLINE", "POLYLINE"):
        return chain_items(prims_to_chains(prims), t, at)
    return [(P, at) for P in prims]


def _pkey(P, nd=4):
    k = 10.0 ** nd
    q = lambda v: int(math.floor(float(v) * k + 0.5))
    if P[0] == "L":
        a, b = (q(P[1][0]), q(P[1][1])), (q(P[2][0]), q(P[2][1]))
        return ("L",) + tuple(sorted((a, b)))
    if P[5]:
        return ("C", q(P[1][0]), q(P[1][1]), q(P[2]))
    return ("A", q(P[1][0]), q(P[1][1]), q(P[2]), int(math.floor(P[3] % 360 * 1000 + 0.5)),
            int(math.floor(P[4] % 360 * 1000 + 0.5)))


def _noisy(v):
    """Valoare aflata foarte aproape (dar nu exact) de o valoare cu 2 zecimale: 49,9999999 / 50,0000002."""
    d = abs(v - round(v, 2))
    return 1e-9 < d <= 5e-7


def _ent_values(e):
    t = e.dxftype()
    vals = []
    for p in ent_points(e):
        vals += [p[0], p[1]]
    if t in ("ARC", "CIRCLE"):
        vals.append(e.dxf.radius)
    return vals


def _end_list(ents):
    """Capetele elementelor deschise: [(punct, entitate, 's' / 'e')]."""
    out = []
    for e in ents:
        t = e.dxftype()
        try:
            if t == "LINE":
                out += [((e.dxf.start.x, e.dxf.start.y), e, "s"), ((e.dxf.end.x, e.dxf.end.y), e, "e")]
            elif t == "ARC":
                P = _fast_prims(e)[0]
                out += [(_pt_at(P, P[3]), e, "s"), (_pt_at(P, P[4]), e, "e")]
            elif t in ("LWPOLYLINE", "POLYLINE") and not e.is_closed:
                pts = ([(x, y) for x, y in e.get_points("xy")] if t == "LWPOLYLINE"
                       else [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices])
                if len(pts) >= 2 and math.dist(pts[0], pts[-1]) > 1e-4:
                    out += [(pts[0], e, "s"), (pts[-1], e, "e")]
        except Exception:
            pass
    return out


def _free_ends(ents, gap):
    """(perechi de capete libere apropiate <= gap, capete libere ramase)."""
    ends = _end_list(ents)
    from collections import defaultdict
    grid = defaultdict(list)
    cell = max(gap, 1e-3)
    for i, (p, _, _) in enumerate(ends):
        grid[(int(math.floor(p[0] / cell)), int(math.floor(p[1] / cell)))].append(i)

    def near(i, d):
        p = ends[i][0]
        gx, gy = int(math.floor(p[0] / cell)), int(math.floor(p[1] / cell))
        k = int(math.ceil(d / cell))
        for dx in range(-k, k + 1):
            for dy in range(-k, k + 1):
                for j in grid.get((gx + dx, gy + dy), ()):
                    if j != i and math.dist(p, ends[j][0]) <= d:
                        yield j
    # capete legate (alt capat in acelasi punct) sau care ating un element (ex. T)
    free = [i for i in range(len(ends)) if not any(True for _ in near(i, 1e-4))]
    fset = set(free)
    pairs, used = [], set()
    cand = []
    for i in free:
        for j in near(i, gap):
            if j in fset and i < j:
                cand.append((math.dist(ends[i][0], ends[j][0]), i, j))
    for d, i, j in sorted(cand):
        if i in used or j in used:
            continue
        used |= {i, j}
        pairs.append((ends[i], ends[j]))
    rest = [ends[i] for i in free if i not in used]
    return pairs, rest


def _overlap_groups(ents):
    """Grupuri de linii / arce (entitati LINE / ARC) care se suprapun partial."""
    lines = [e for e in ents if e.dxftype() == "LINE"]
    arcs = [e for e in ents if e.dxftype() == "ARC"]
    parent = {id(e): e for e in lines + arcs}
    link = {id(e): id(e) for e in lines + arcs}

    def find(a):
        while link[a] != a:
            link[a] = link[link[a]]
            a = link[a]
        return a

    def union(a, b):
        link[find(id(a))] = find(id(b))
    from collections import defaultdict
    buck = defaultdict(list)
    for e in lines:
        a, b = (e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)
        L = math.dist(a, b)
        if L <= _DXF_TOL:
            continue
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180
        if ang > 180 - 1e-7:
            ang = 0.0
        u = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
        off = -a[0] * u[1] + a[1] * u[0]
        t0, t1 = sorted((a[0] * u[0] + a[1] * u[1], b[0] * u[0] + b[1] * u[1]))
        buck[(round(ang, 5), round(off, 4))].append((t0, t1, e))
    for items in buck.values():
        items.sort(key=lambda r: r[0])
        for i, (a0, a1, e) in enumerate(items):
            for b0, b1, f in items[i + 1:]:
                if b0 >= a1 - 1e-6:
                    break
                if min(a1, b1) - max(a0, b0) > 1e-6:
                    union(e, f)
    abuck = defaultdict(list)
    for e in arcs:
        P = _fast_prims(e)[0]
        abuck[(_key(P[1], 4), round(P[2], 4))].append((P, e))
    for items in abuck.values():
        for i, (P, e) in enumerate(items):
            for Q, f in items[i + 1:]:
                def inside(X, Y):
                    sp = _span(X)
                    eps = min(1e-3, sp / 4)
                    return any(on_arc(Y, a) and eps < (a - Y[3]) % 360 < _span(Y) - eps
                               for a in (X[3] + eps, X[3] + sp / 2, X[4] - eps))
                if inside(P, Q) or inside(Q, P):
                    union(e, f)
    groups = defaultdict(list)
    for k in link:
        groups[find(k)].append(parent[k])
    return [g for g in groups.values() if len(g) > 1]


def _dup_ents(ents):
    """Entitatile care dubleaza alte entitati (aceeasi geometrie)."""
    keys = []
    for e in ents:
        try:
            ks = [_pkey(P) for P in _fast_prims(e) if _prim_len(P) > _DXF_TOL]
        except Exception:
            ks = []
        keys.append(ks)
    owner = {}
    for i, ks in enumerate(keys):
        for k in ks:
            owner.setdefault(k, []).append(i)
    multi_seen = {}
    dups = []
    for i, (e, ks) in enumerate(zip(ents, keys)):
        if not ks:
            continue
        if len(ks) == 1:
            others = [j for j in owner[ks[0]] if j != i]
            if any(len(keys[j]) > 1 or j < i for j in others):
                dups.append(e)
        else:
            fk = frozenset(ks)
            if fk in multi_seen:
                dups.append(e)
            else:
                multi_seen[fk] = i
    return dups


def dxf_check(doc, gap=DXF_GAP):
    """Problemele desenului: {cheie: dict(n, ents, pts, info)} doar pentru problemele gasite."""
    _PC.clear()
    msp = doc.modelspace()
    allents = list(msp)
    prof = [e for e in allents if e.dxftype() in GEOM_TYPES and is_profile_entity(e)]
    res = {}

    def put(k, ents=(), pts=(), info=""):
        ents, pts = list(ents), list(pts)
        if ents or pts or info:
            res[k] = dict(n=len(ents) or len(pts) or 1, ents=ents, pts=pts, info=info)
    put("blocks", [e for e in allents if e.dxftype() == "INSERT"])
    st = [(e, _flat_state(e)) for e in prof]
    put("flat", [e for e, s in st if s == "flat"])
    put("tilted", [e for e, s in st if s == "tilt"])
    ok2d = [e for e, s in st if s == "ok"]
    zero, short, pv = [], [], []
    for e in ok2d:
        t = e.dxftype()
        if t in ("SPLINE", "ELLIPSE"):
            continue
        try:
            pr = _fast_prims(e)
        except Exception:
            continue
        lens = [_prim_len(P) for P in pr]
        if not pr or max(lens) <= _DXF_TOL or (t in ("ARC", "CIRCLE") and e.dxf.radius <= _DXF_TOL):
            zero.append(e)
            continue
        if t in ("LWPOLYLINE", "POLYLINE") and min(lens) <= _DXF_TOL:
            pv.append(e)
        if any(_DXF_TOL < L < DXF_SHORT for L in lens):
            short.append(e)
    put("zero", zero)
    zs = set(map(id, zero))
    good = [e for e in ok2d if id(e) not in zs]
    put("pvert", pv)
    dups = _dup_ents(good)
    put("dup", dups)
    ds = set(map(id, dups))
    good = [e for e in good if id(e) not in ds]
    ov = _overlap_groups(good)
    put("overlap", [e for g in ov for e in g])
    put("noise", [e for e in good if any(_noisy(v) for v in _ent_values(e))])
    pairs, rest = _free_ends(good, gap)
    put("gaps", {id(x[1]): x[1] for pr in pairs for x in pr}.values(),
        [((a[0][0] + b[0][0]) / 2, (a[0][1] + b[0][1]) / 2) for a, b in pairs])
    if "gaps" in res:
        res["gaps"]["n"] = len(pairs)
        res["gaps"]["info"] = f"{len(pairs)} goluri <= {fmt_num(gap, 3)} mm"
    put("open", {id(x[1]): x[1] for x in rest}.values(), [x[0] for x in rest])
    if "open" in res:
        res["open"]["n"] = len(rest)
        res["open"]["info"] = f"{len(rest)} capete libere"
    put("short", short)
    put("spline", [e for e in prof if e.dxftype() in ("SPLINE", "ELLIPSE")])
    put("other", [e for e in allents if e.dxftype() not in _DXF_OK_TYPES])
    off = set()
    for lay in doc.layers:
        try:
            if lay.is_off() or lay.is_frozen():
                off.add(lay.dxf.name.upper())
        except Exception:
            pass
    put("layers", [e for e in allents if e.dxf.get("layer", "0").upper() in off])
    u = doc.header.get("$INSUNITS", 0)
    if u not in (0, 4):
        put("units", info=f"$INSUNITS = {u} ({_UNITS.get(u, 'necunoscut')})")
    for k, v in res.items():
        if not v["info"]:
            v["info"] = f"{v['n']} elemente" if v["ents"] else ""
    return res


class _DxfEdit:
    """Inregistreaza schimbarile curatarii ca o singura operatie anulabila (Ctrl+Z)."""

    def __init__(self, doc):
        self.doc, self.msp = doc, doc.modelspace()
        self.removed, self.added = [], []

    def drop(self, e):
        self.msp.unlink_entity(e)
        if any(a is e for a in self.added):
            self.added = [a for a in self.added if a is not e]
            e.destroy()
        else:
            self.removed.append(e)

    def new(self, e):
        self.added.append(e)
        return e

    def replace(self, e, items):
        out = [self.new(create_item(self.doc, P, a)) for P, a in items]
        self.drop(e)
        return out

    def copy(self, e):
        c = e.copy()
        self.msp.add_entity(c)
        self.new(c)
        self.drop(e)
        return c


def _explode(E, e, depth=0):
    n = 0
    for v in e.virtual_entities():
        if v.dxftype() in ("ATTDEF",):
            continue
        E.msp.add_entity(v)
        E.new(v)
        n += 1
        if v.dxftype() == "INSERT" and depth < 20:
            n += _explode(E, v, depth + 1) - 1
    E.drop(e)
    return n


def _dxf_move_end(E, e, which, X, done):
    """Muta capatul 's' / 'e' al liniei sau poliliniei e in X (lucreaza pe o copie, o singura data)."""
    c = done.get(id(e))
    if c is None:
        c = E.copy(e)
        done[id(e)] = c
    t = c.dxftype()
    if t == "LINE":
        if which == "s":
            c.dxf.start = (X[0], X[1], 0.0)
        else:
            c.dxf.end = (X[0], X[1], 0.0)
    elif t == "LWPOLYLINE":
        pts = list(c.get_points("xyseb"))
        i = 0 if which == "s" else len(pts) - 1
        pts[i] = (X[0], X[1], *pts[i][2:])
        c.set_points(pts, format="xyseb")
    elif t == "POLYLINE":
        vs = list(c.vertices)
        v = vs[0] if which == "s" else vs[-1]
        v.dxf.location = (X[0], X[1], v.dxf.location.z)
    return c


def _close_poly(E, e, done):
    """Polilinie deschisa cu capetele apropiate -> inchisa (ultimul varf dispare)."""
    c = done.get(id(e))
    if c is None:
        c = E.copy(e)
        done[id(e)] = c
    if c.dxftype() == "LWPOLYLINE":
        pts = list(c.get_points("xyseb"))[:-1]
        c.set_points(pts, format="xyseb")
        c.closed = True
    else:
        c.delete_vertices(len(c) - 1, 1)
        c.close(True)
    return c


def dxf_clean(doc, keys, gap=DXF_GAP):
    """Repara problemele alese (chei din DXF_CHECKS). -> (removed, added, raport [(cheie, text)])."""
    E = _DxfEdit(doc)
    rep = []
    keys = set(keys)

    def cur(k):
        return dxf_check(doc, gap).get(k)
    if "blocks" in keys:
        n0, nn = 0, 0
        for _ in range(5):
            ins = [e for e in E.msp if e.dxftype() == "INSERT"]
            if not ins:
                break
            for e in ins:
                nn += _explode(E, e)
                n0 += 1
        if n0:
            rep.append(("blocks", f"{n0} blocuri descompuse ({nn} elemente)"))
    if "flat" in keys and cur("flat"):
        n = 0
        for e in cur("flat")["ents"]:
            pr = wcs_prims(e)
            if pr is None:
                continue
            typ = "LWPOLYLINE" if e.dxftype() == "POLYLINE" and e.is_3d_polyline else None
            if typ is None and e.dxftype() == "LWPOLYLINE":
                typ = "LWPOLYLINE"
            E.replace(e, _items_for(e, [P for P in pr if _prim_len(P) > _DXF_TOL] or pr, typ))
            n += 1
        rep.append(("flat", f"{n} elemente aduse in planul XY"))
    if "zero" in keys and cur("zero"):
        z = cur("zero")["ents"]
        for e in z:
            E.drop(e)
        rep.append(("zero", f"{len(z)} elemente de lungime zero sterse"))
    if "pvert" in keys and cur("pvert"):
        z = cur("pvert")["ents"]
        for e in z:
            pr = [P for P in ent_prims(e) if _prim_len(P) > _DXF_TOL]
            E.replace(e, _items_for(e, pr))
        rep.append(("pvert", f"{len(z)} polilinii fara varfuri dublate"))
    if "dup" in keys and cur("dup"):
        z = cur("dup")["ents"]
        for e in z:
            E.drop(e)
        rep.append(("dup", f"{len(z)} dubluri sterse"))
    if "overlap" in keys:
        prof = [e for e in E.msp if e.dxftype() in ("LINE", "ARC") and is_profile_entity(e)]
        groups = _overlap_groups(prof)
        nb = 0
        for g in groups:
            prims = [P for e in g for P in ent_prims(e)]
            new, _rm = clean_overlaps(prims)
            at = ent_attribs(g[0])
            for P in new:
                E.new(create_item(doc, P, at))
            for e in g:
                E.drop(e)
            nb += len(g) - len(new)
        if groups:
            rep.append(("overlap", f"{sum(len(g) for g in groups)} elemente suprapuse reunite ({nb} eliminate)"))
    if "noise" in keys and cur("noise"):
        z = cur("noise")["ents"]
        snap = lambda v: round(v, 2) + 0.0 if _noisy(v) else v
        for e in z:
            c = E.copy(e)
            map_entity(c, lambda p: (snap(p[0]), snap(p[1])))
            if c.dxftype() in ("ARC", "CIRCLE"):
                c.dxf.radius = snap(c.dxf.radius)
        rep.append(("noise", f"{len(z)} elemente cu coordonatele rotunjite"))
    if "spline" in keys and cur("spline"):
        from ezdxf import path as ezpath
        z = cur("spline")["ents"]
        for e in z:
            pts = [(v.x, v.y) for v in ezpath.make_path(e).flattening(0.001)]
            closed = len(pts) > 2 and math.dist(pts[0], pts[-1]) <= 1e-6
            if closed:
                pts = pts[:-1]
            E.new(create_item(doc, ("POLY", "LWPOLYLINE", [(x, y, 0.0) for x, y in pts], closed), ent_attribs(e)))
            E.drop(e)
        rep.append(("spline", f"{len(z)} curbe transformate in polilinii"))
    if "other" in keys and cur("other"):
        z = cur("other")["ents"]
        for e in z:
            E.drop(e)
        rep.append(("other", f"{len(z)} elemente neacceptate sterse"))
    if "gaps" in keys:
        prof = [e for e in E.msp if e.dxftype() in GEOM_TYPES and is_profile_entity(e) and _flat_state(e) == "ok"]
        pairs, _rest = _free_ends(prof, gap)
        done, n = {}, 0
        for (pa, ea, wa), (pb, eb, wb) in pairs:
            if ea is eb and ea.dxftype() in ("LWPOLYLINE", "POLYLINE"):
                _close_poly(E, ea, done)
            elif ea.dxftype() != "ARC":
                _dxf_move_end(E, ea, wa, pb, done)
            elif eb.dxftype() != "ARC":
                _dxf_move_end(E, eb, wb, pa, done)
            else:
                E.new(create_item(doc, ("L", pa, pb), ent_attribs(ea)))
            n += 1
        if n:
            rep.append(("gaps", f"{n} goluri inchise"))
    return E.removed, E.added, rep


# ============================================================ import PLD (Kovoprog / AGIEVision, electroeroziune cu fir)
# Formatul .pld (KWD 4.0x) este o serializare binara; fiecare obiect incepe cu 02 '[' + clasa (numerotata diferit
# in fiecare fisier). Conturul = antet (02 '[' X>=0x80 09) + inregistrarea de start + segmente; fiecare segment
# este 02 '[' T 0a urmat de punctul de capat (02 '[' P 08 00000080 0000 0100 [00] x y). Arcele au centrul dupa punct
# si sensul intr-una din formele: raza cu semn (+ = trigonometric) + indicator de arc mare, indicator 01/00
# (01 = trigonometric) sau unghi de deschidere cu semn. Centrele definite in alta parte se cauta in tot fisierul.
PLD_AUX_LAYER = "AUXILIAR"
PLD_EXAMPLE = "exemplu_kovoprog.pld"      # langa program (tutorial)
_PLD_PH = b"\x08\x00\x00\x00\x80\x00\x00\x01\x00"
_PLD_REC = re.compile(rb"\x02\[(.)\x0a\x02\[(.)" + re.escape(_PLD_PH), re.S)
_PLD_HDR = re.compile(b"\\x02\\[[\\x80-\\xff]\\x09")
_PLD_AUX = re.compile(rb"\x02\[(.)\x08(.{4})\x00\x00\x01\x00\x00", re.S)


def _pld_dbl(d, o):
    """Numarul real (double, little-endian) din d la pozitia o."""
    return struct.unpack_from("<d", d, o)[0]


def _pld_ok(v):
    """Numar plauzibil de coordonata (fara NaN, fara valori absurde sau denormalizate)."""
    return v == v and (v == 0.0 or 1e-30 < abs(v) < 1e6)


def _pld_point(d, o):
    """Punctul de dupa antet (cu sau fara octetul 00 de umplutura) -> ((x, y), pozitia de dupa) sau None."""
    if o + 17 > len(d):
        return None
    for k in ((o + 1, o) if d[o] == 0 else (o,)):
        x, y = _pld_dbl(d, k), _pld_dbl(d, k + 8)
        if _pld_ok(x) and _pld_ok(y):
            return (x, y), k + 16
    return None


def _pld_centers(d, a, b, S, E):
    """Perechile (x, y) din d[a:b] egal departate de S si E: centre posibile ale arcului S -> E."""
    out, L = [], math.dist(S, E)
    for k in range(a, b - 15):
        x, y = _pld_dbl(d, k), _pld_dbl(d, k + 8)
        if not (_pld_ok(x) and _pld_ok(y)):
            continue
        r1, r2 = math.hypot(x - S[0], y - S[1]), math.hypot(x - E[0], y - E[1])
        if r1 > 1e-6 and r2 > 1e-6 and abs(r1 - r2) < 1e-6 * max(1.0, r1) and r1 >= L / 2 - 1e-6:
            out.append((k, (x, y), r1))
    return out


def _pld_global_center(d, S, E):
    """Centrul unui cerc definit in alta parte a fisierului: (x, y, r) cu r = distanta la S si la E."""
    L = math.dist(S, E)
    for k in range(0, len(d) - 23):
        x, y, r = _pld_dbl(d, k), _pld_dbl(d, k + 8), _pld_dbl(d, k + 16)
        if not (_pld_ok(x) and _pld_ok(y) and _pld_ok(r)) or r <= 0 or r < L / 2 - 1e-6:
            continue
        if (abs(math.hypot(x - S[0], y - S[1]) - r) < 1e-6 * max(1, r)
                and abs(math.hypot(x - E[0], y - E[1]) - r) < 1e-6 * max(1, r)):
            return [(k, (x, y), r)]
    return []


def _pld_arc_dir(d, k, end, r):
    """Sensul arcului din octetii de dupa centrul aflat la k -> (trigonometric, arc_mare) sau (None, None)."""
    rest = d[k + 16:end]
    if len(rest) >= 11 and rest[10] == 0x5d and rest[9] == 0 and rest[8] in (0, 1):
        rr = _pld_dbl(d, k + 16)                       # raza cu semn + indicator de arc mare
        if abs(abs(rr) - r) < 1e-4 * max(1, r):
            return rr > 0, rest[8] == 1
    if len(rest) >= 3 and rest[0] in (0, 1) and rest[1] == 0 and rest[2] in (0x5d, 1):
        return rest[0] == 1, None                      # indicator 01 = trigonometric, 00 = orar
    if len(rest) >= 9 and rest[8] == 0x5d:
        sw = _pld_dbl(d, k + 16)                       # unghi de deschidere cu semn
        if _pld_ok(sw) and 0 < abs(sw) <= 2 * math.pi + 1e-9:
            return sw > 0, None
    return None, None


def _pld_arc_tan(Q, C, ccw):
    """Directia tangentei (vector unitar) la arcul cu centrul C, in punctul Q, in sensul de parcurgere."""
    vx, vy = Q[0] - C[0], Q[1] - C[1]
    n = math.hypot(vx, vy) or 1.0
    return (-vy / n, vx / n) if ccw else (vy / n, -vx / n)


def _pld_seg_tan(s, at_start):
    """Directia de mers a segmentului s la inceput (at_start) sau la sfarsit."""
    if s[0] == "L":
        (x0, y0), (x1, y1) = s[1], s[2]
        n = math.hypot(x1 - x0, y1 - y0) or 1.0
        return (x1 - x0) / n, (y1 - y0) / n
    if s[4] is not None:
        return _pld_arc_tan(s[1] if at_start else s[2], s[3], s[4])
    return None


def _pld_angle(a, b):
    """Unghiul (radiani) dintre doi vectori unitari."""
    return math.acos(max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1])))


def _pld_guess_dir(segs, i):
    """Sensul unui arc fara indicator: tangent la vecini (daca e clar), altfel arcul mai mic de 180 grade."""
    s = segs[i]
    S, E, C = s[1], s[2], s[3]
    score = {}
    for ccw in (True, False):
        v = []
        for nb, at_start in ((segs[i - 1] if i > 0 else None, True), (segs[i + 1] if i + 1 < len(segs) else None, False)):
            tn = _pld_seg_tan(nb, not at_start) if nb is not None else None
            if tn is not None:
                v.append(_pld_angle(_pld_arc_tan(S if at_start else E, C, ccw), tn))
        score[ccw] = min(v) if v else 9.0
    best = min(score, key=score.get)
    if score[best] < math.radians(1) and abs(score[True] - score[False]) > math.radians(5):
        return best
    return (S[0] - C[0]) * (E[1] - C[1]) - (S[1] - C[1]) * (E[0] - C[0]) > 0


def pld_parse(data):
    """Contururile unui fisier .pld: lista de dict(start, segs); segment = ["L", S, E] sau
    ["A", S, E, centru, trigonometric]."""
    d = data
    recs = []
    for m in _PLD_REC.finditer(d):
        pt = _pld_point(d, m.end())
        if pt:
            recs.append((m.start(), m.group(1)[0], pt[0], pt[1]))
    if not recs:
        return []
    cnt = Counter(r[1] for r in recs if _PLD_HDR.search(d[max(0, r[0] - 40):r[0]]))
    start_cls = cnt.most_common(1)[0][0] if cnt else None
    conts, raw, cur, cont = [], [], None, None
    for i, (pos, t, P, o) in enumerate(recs):
        end = recs[i + 1][0] if i + 1 < len(recs) else len(d)
        if t == start_cls:
            cont = {"start": P, "segs": []}
            conts.append(cont)
            cur = P
        elif cont is not None:
            raw.append((cont, t, cur, P, o, end))
            cur = P
    # clasa = arc daca la cel putin jumatate din inregistrarile ei se gaseste un centru
    vote, cache, chamfer = defaultdict(lambda: [0, 0]), {}, set()
    for idx, (cont, t, S, E, o, end) in enumerate(raw):
        if math.dist(S, E) < 1e-9:
            continue
        # tesitura: dupa "] 01 id id" urmeaza direct coltul (un punct) -> linie, nu arc
        if (d[o:o + 1] == b"\x5d" and o + 7 + len(_PLD_PH) <= len(d) and d[o + 1] == 1
                and d[o + 4:o + 6] == b"\x02[" and d[o + 7:o + 7 + len(_PLD_PH)] == _PLD_PH):
            chamfer.add(idx)
            continue
        cache[idx] = _pld_centers(d, o, min(end, o + 140), S, E)
        vote[t][0 if cache[idx] else 1] += 1
    arc_cls = {t for t, (a, l) in vote.items() if a > 0 and a >= l}
    for idx, (cont, t, S, E, o, end) in enumerate(raw):
        full = math.dist(S, E) < 1e-9
        if t not in arc_cls or idx in chamfer:
            if not full:
                cont["segs"].append(["L", S, E])
            continue
        cs = cache.get(idx) or (_pld_centers(d, o, min(end, o + 140), S, E) if not full else [])
        if not cs and not full:
            cs = _pld_global_center(d, S, E)
        if not cs:
            continue
        pick = None
        for k, C, r in cs:
            ccw, _big = _pld_arc_dir(d, k, end, r)
            if ccw is not None:
                pick = (C, ccw)
                break
        if pick is None:
            good = [c for c in cs if abs(math.hypot(*c[1]) - 1) > 1e-9] or cs   # nu un vector unitate (directie)
            pick = (good[0][1], None)
        cont["segs"].append(["A", S, E, pick[0], pick[1]])
    for c in conts:
        for i, s in enumerate(c["segs"]):
            if s[0] == "A" and s[4] is None:
                s[4] = _pld_guess_dir(c["segs"], i)
    return conts


def pld_aux(data):
    """Elementele auxiliare (cercuri si arce care nu fac parte din contururi): ("C", centru, r) sau
    ("A", centru, r, unghi de start, deschidere) - unghiuri in radiani."""
    d, out = data, []
    for m in _PLD_AUX.finditer(d):
        if m.group(2) in (b"\xff\xff\xff\xff", b"\x00\x00\x00\x80"):
            continue
        o = m.end()
        if o + 24 > len(d):
            continue
        x, y, r = _pld_dbl(d, o), _pld_dbl(d, o + 8), _pld_dbl(d, o + 16)
        if not (_pld_ok(x) and _pld_ok(y) and _pld_ok(r)) or r <= 0:
            continue
        q = o + 24
        if d[q:q + 2] != b"\x02[" or d[q + 3:q + 3 + len(_PLD_PH)] != _PLD_PH:
            continue
        pt = _pld_point(d, q + 3 + len(_PLD_PH))
        if not pt or math.dist(pt[0], (x, y)) > 1e-9 or pt[1] >= len(d) or d[pt[1]] != 0x5d:
            continue
        k = pt[1] + 1
        if k < len(d) and d[k] == 0x5d:
            out.append(("C", (x, y), r))
        elif k + 16 <= len(d):
            a0, sw = _pld_dbl(d, k), _pld_dbl(d, k + 8)
            if _pld_ok(a0) and _pld_ok(sw) and 0 < abs(sw) <= 2 * math.pi + 1e-9:
                out.append(("A", (x, y), r, a0, sw))
    return out


def _pld_clean(v):
    """Valoarea v, cu zgomotul numeric sub 1e-9 rotunjit la 0."""
    return 0.0 if abs(v) < 1e-9 else v


def pld_doc(path):
    """Citeste un fisier .pld si intoarce (document DXF nou, info). Contururile pe stratul 0, elementele auxiliare
    pe stratul AUXILIAR. info = dict(contururi, linii, arce, auxiliare, intreruperi)."""
    with open(path, "rb") as fh:
        data = fh.read()
    conts, aux = pld_parse(data), pld_aux(data)
    doc = ezdxf.new("R2000", setup=True)
    doc.units = 4
    msp = doc.modelspace()
    info = dict(contururi=0, linii=0, arce=0, auxiliare=len(aux), intreruperi=0)
    for c in conts:
        if c["segs"]:
            info["contururi"] += 1
        prev = c["start"]
        for s in c["segs"]:
            if math.dist(prev, s[1]) > 1e-6:
                info["intreruperi"] += 1
            prev = s[2]
            S = (_pld_clean(s[1][0]), _pld_clean(s[1][1]))
            E = (_pld_clean(s[2][0]), _pld_clean(s[2][1]))
            if s[0] == "L":
                msp.add_line(S, E)
                info["linii"] += 1
                continue
            C = (_pld_clean(s[3][0]), _pld_clean(s[3][1]))
            r = math.dist(C, E)
            if math.dist(S, E) < 1e-9:
                msp.add_circle(C, r)
            else:
                a1 = math.degrees(math.atan2(S[1] - C[1], S[0] - C[0]))
                a2 = math.degrees(math.atan2(E[1] - C[1], E[0] - C[0]))
                msp.add_arc(C, r, *((a1, a2) if s[4] else (a2, a1)))
            info["arce"] += 1
    if aux:
        if PLD_AUX_LAYER not in doc.layers:
            doc.layers.add(PLD_AUX_LAYER, color=8, linetype="DASHED" if "DASHED" in doc.linetypes else "CONTINUOUS")
        at = {"layer": PLD_AUX_LAYER}
        for a in aux:
            C = (_pld_clean(a[1][0]), _pld_clean(a[1][1]))
            if a[0] == "C":
                msp.add_circle(C, a[2], dxfattribs=at)
            else:
                t0, t1 = math.degrees(a[3]), math.degrees(a[3] + a[4])
                msp.add_arc(C, a[2], *((t0, t1) if a[4] > 0 else (t1, t0)), dxfattribs=at)
    return doc, info


def pld_out_name(path):
    """Numele DXF-ului convertit: alaturi de .pld, acelasi nume; daca exista deja un .dxf -> nume_pld.dxf."""
    base = os.path.splitext(path)[0]
    for cand in (base + ".dxf", base + "_pld.dxf"):
        if not os.path.exists(cand):
            return cand
    return None


def pld_convert_folder(folder, progress=None):
    """Converteste toate fisierele .pld din folder (si subfoldere) in DXF alaturi de ele. DXF-urile existente nu se
    ating. progress(i, n, cale) se apeleaza dupa fiecare fisier. Intoarce dict(ok, sarite, goale, intreruperi,
    erori: [(cale, text)], cu_intreruperi: [cale], fara_geometrie: [cale])."""
    files = []
    for root, _dirs, names in os.walk(folder):
        files += [os.path.join(root, n) for n in names if n.lower().endswith(".pld")]
    files.sort()
    rep = dict(ok=0, sarite=0, goale=0, erori=[], cu_intreruperi=[], fara_geometrie=[], total=len(files))
    for i, p in enumerate(files):
        try:
            out = pld_out_name(p)
            if out is None:
                rep["sarite"] += 1
            else:
                doc, info = pld_doc(p)
                if not len(doc.modelspace()):
                    rep["goale"] += 1
                    rep["fara_geometrie"].append(p)
                else:
                    doc.saveas(out)
                    rep["ok"] += 1
                    if info["intreruperi"]:
                        rep["cu_intreruperi"].append(p)
        except Exception as ex:
            rep["erori"].append((p, str(ex)))
        if progress:
            progress(i + 1, len(files), p)
    return rep


# ============================================================ dialoguri
class RecordDialog(tk.Toplevel):
    def __init__(self, master, db, title, rec=None, exclude_id=None):
        super().__init__(master)
        self.db, self.exclude_id, self.result = db, exclude_id, None
        self.title(title)
        self.transient(master)
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)
        self.vars = {}
        for i, (f, lbl) in enumerate(FIELDS[:3]):
            ttk.Label(frm, text=lbl + ":").grid(row=i, column=0, sticky="w", pady=3)
            v = tk.StringVar(value=(rec[f] if rec else "") or "")
            if f == "destinatie":
                w = ttk.Combobox(frm, textvariable=v, width=48, values=db.distinct("destinatie"))
            else:
                w = ttk.Entry(frm, textvariable=v, width=50)
            w.grid(row=i, column=1, sticky="we", pady=3)
            self.vars[f] = v
            if i == 0:
                w.focus_set()
        ttk.Label(frm, text="Descriere:").grid(row=3, column=0, sticky="nw", pady=3)
        self.txt = tk.Text(frm, width=50, height=6, wrap="word", font=("Segoe UI", 9))
        self.txt.grid(row=3, column=1, sticky="we", pady=3)
        if rec:
            self.txt.insert("1.0", rec["descriere"] or "")
        b = ttk.Frame(frm)
        b.grid(row=4, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(b, text="Salveaza", command=self.ok).pack(side="left", padx=4)
        ttk.Button(b, text="Renunta", command=self.destroy).pack(side="left")
        self.bind("<Escape>", lambda e: self.destroy())
        self.grab_set()
        self.wait_window()

    def ok(self):
        d = {f: fara_diacritice(v.get().strip()) for f, v in self.vars.items()}
        d["descriere"] = fara_diacritice(self.txt.get("1.0", "end").strip())
        if not d["cod"] or not d["denumire"]:
            messagebox.showwarning("Date lipsa", "Codul si denumirea sunt obligatorii.", parent=self)
            return
        if self.db.cod_exists(d["cod"], self.exclude_id):
            messagebox.showwarning("Cod existent", f"Codul „{d['cod']}” exista deja in baza.", parent=self)
            return
        self.result = d
        self.destroy()


class ExportDialog(tk.Toplevel):
    """Alegere format + alb-negru pentru export PDF."""
    def __init__(self, master, n):
        super().__init__(master)
        self.result = None
        self.title("Export PDF")
        self.transient(master)
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=12)
        frm.pack()
        ttk.Label(frm, text=f"Se exporta {n} desen(e).").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(frm, text="Format:").grid(row=1, column=0, sticky="w", pady=6)
        self.fmt = tk.StringVar(value="A4")
        ttk.Combobox(frm, textvariable=self.fmt, values=list(PAPER), width=6, state="readonly").grid(
            row=1, column=1, sticky="w")
        self.bw = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm, text="Alb-negru", variable=self.bw).grid(row=2, column=0, columnspan=2, sticky="w")
        self.merge = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm, text="Si un PDF comun cu toate desenele", variable=self.merge).grid(
            row=3, column=0, columnspan=2, sticky="w")
        b = ttk.Frame(frm)
        b.grid(row=4, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(b, text="Exporta", command=self.ok).pack(side="left", padx=4)
        ttk.Button(b, text="Renunta", command=self.destroy).pack(side="left")
        self.grab_set()
        self.wait_window()

    def ok(self):
        self.result = dict(fmt=self.fmt.get(), bw=self.bw.get(), merge=self.merge.get())
        self.destroy()


class OrderDialog(tk.Toplevel):
    def __init__(self, master, db, recs):
        super().__init__(master)
        self.db, self.recs, self.result = db, recs, None
        self.title("Nota de comanda")
        self.transient(master)
        self.geometry("760x620")
        frm = ttk.Frame(self, padding=10)
        frm.pack(fill="both", expand=True)

        self.v = {}
        fields = [("numar", "Nr. comanda", db.setting("nr_comanda_urmator", "1")),
                  ("data", "Data", today()),
                  ("beneficiar", "Beneficiar (firma noastra)", db.setting("beneficiar", "")),
                  ("furnizor", "Furnizor / executant", db.setting("ultim_furnizor", "")),
                  ("termen", "Termen de livrare", ""),
                  ("intocmit", "Intocmit (nume)", db.setting("intocmit", ""))]
        for i, (k, lbl, val) in enumerate(fields):
            ttk.Label(frm, text=lbl + ":").grid(row=i, column=0, sticky="w", pady=2)
            var = tk.StringVar(value=val)
            ttk.Entry(frm, textvariable=var, width=60).grid(row=i, column=1, columnspan=3, sticky="we", pady=2)
            self.v[k] = var
        r = len(fields)
        ttk.Label(frm, text="Observatii:").grid(row=r, column=0, sticky="nw", pady=2)
        self.obs = tk.Text(frm, height=3, width=60, wrap="word", font=("Segoe UI", 9))
        self.obs.grid(row=r, column=1, columnspan=3, sticky="we", pady=2)

        r += 1
        opt = ttk.Frame(frm)
        opt.grid(row=r, column=0, columnspan=4, sticky="w", pady=6)
        self.attach = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt, text="Ataseaza desenele (PDF comun: nota + desene)",
                        variable=self.attach).pack(side="left")
        ttk.Label(opt, text="   Format:").pack(side="left")
        self.fmt = tk.StringVar(value="A4")
        ttk.Combobox(opt, textvariable=self.fmt, values=list(PAPER), width=5, state="readonly").pack(side="left")
        self.bw = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt, text="Alb-negru", variable=self.bw).pack(side="left", padx=6)

        r += 1
        ttk.Label(frm, text="Pozitii (cantitate si UM se pot modifica):").grid(
            row=r, column=0, columnspan=4, sticky="w", pady=(6, 2))
        r += 1
        box = ttk.Frame(frm, relief="sunken", borderwidth=1)
        box.grid(row=r, column=0, columnspan=4, sticky="nsew")
        frm.rowconfigure(r, weight=1)
        frm.columnconfigure(1, weight=1)
        cv = tk.Canvas(box, highlightthickness=0)
        sb = ttk.Scrollbar(box, orient="vertical", command=cv.yview)
        inner = ttk.Frame(cv)
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.create_window((0, 0), window=inner, anchor="nw")
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        for j, h in enumerate(("Cod", "Denumire", "Destinatie", "Cant.", "UM")):
            ttk.Label(inner, text=h, font=("Segoe UI", 9, "bold")).grid(row=0, column=j, sticky="w", padx=4)
        self.rows = []
        for i, rec in enumerate(recs, 1):
            ttk.Label(inner, text=rec["cod"]).grid(row=i, column=0, sticky="w", padx=4)
            ttk.Label(inner, text=textwrap.shorten(rec["denumire"], 40)).grid(row=i, column=1, sticky="w", padx=4)
            ttk.Label(inner, text=textwrap.shorten(rec["destinatie"] or "", 25)).grid(row=i, column=2, sticky="w", padx=4)
            q = tk.StringVar(value="1")
            ttk.Spinbox(inner, from_=1, to=100000, textvariable=q, width=7).grid(row=i, column=3, padx=4, pady=1)
            um = tk.StringVar(value="buc")
            ttk.Entry(inner, textvariable=um, width=6).grid(row=i, column=4, padx=4)
            self.rows.append((rec, q, um))

        b = ttk.Frame(frm)
        b.grid(row=r + 1, column=0, columnspan=4, sticky="e", pady=(10, 0))
        ttk.Button(b, text="Genereaza", command=self.ok).pack(side="left", padx=4)
        ttk.Button(b, text="Renunta", command=self.destroy).pack(side="left")
        self.grab_set()
        self.wait_window()

    def ok(self):
        info = {k: v.get().strip() for k, v in self.v.items()}
        info["observatii"] = self.obs.get("1.0", "end").strip()
        if not info["numar"]:
            messagebox.showwarning("Date lipsa", "Completati numarul comenzii.", parent=self)
            return
        items = []
        for rec, q, um in self.rows:
            items.append(dict(id=rec["id"], cod=rec["cod"], denumire=rec["denumire"],
                              destinatie=rec["destinatie"] or "", descriere=rec["descriere"] or "",
                              cantitate=q.get().strip(), um=um.get().strip()))
        self.result = dict(info=info, items=items, attach=self.attach.get(),
                           fmt=self.fmt.get(), bw=self.bw.get())
        self.destroy()


class HoleDialog(tk.Toplevel):
    """Tabel cu centrele gaurilor si diametrele lor; inserare in desen si export Excel."""
    ORIGINS = HOLE_ORIGINS

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Tabel gauri")
        self.transient(app)
        self.geometry("620x600")
        self.picked = None
        frm = ttk.Frame(self, padding=8)
        frm.pack(fill="both", expand=True)

        r1 = ttk.Frame(frm)
        r1.pack(fill="x")
        ttk.Label(r1, text="Origine:").pack(side="left")
        self.origin = tk.StringVar(value=self.ORIGINS[0])
        cb = ttk.Combobox(r1, textvariable=self.origin, values=self.ORIGINS, state="readonly", width=26)
        cb.pack(side="left", padx=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self.on_origin())
        ttk.Button(r1, text="Alege punct pe desen…", command=self.pick_origin).pack(side="left")

        r2 = ttk.Frame(frm)
        r2.pack(fill="x", pady=4)
        self.group = tk.BooleanVar(value=False)
        ttk.Checkbutton(r2, text="Grupeaza dupa diametru", variable=self.group,
                        command=self.refresh).pack(side="left")
        ttk.Label(r2, text="   Zecimale:").pack(side="left")
        self.dec = tk.IntVar(value=6)
        sp = ttk.Spinbox(r2, from_=0, to=8, width=3, textvariable=self.dec, state="readonly",
                         command=self.on_format)
        sp.pack(side="left", padx=2)
        Tooltip(sp, "Numarul de zecimale pentru X, Y si Ø burghiu (0 ... 8).\n"
                    "Daca tabelul e deja in desen, se actualizeaza imediat.")
        ttk.Label(r2, text="   Marime text:").pack(side="left")
        try:
            h0 = float(app.txt_h.get().replace(",", "."))
        except (ValueError, AttributeError):
            h0 = 3.5
        self.h = tk.StringVar(value=fmt_num(h0, 2).rstrip("0").rstrip(","))
        he = ttk.Entry(r2, textvariable=self.h, width=6)
        he.pack(side="left", padx=2)
        he.bind("<Return>", lambda e: self.on_format())
        he.bind("<FocusOut>", lambda e: self.on_format(quiet=True))
        bm = ttk.Button(r2, text="A−", width=3, command=lambda: self.scale_table(1 / 1.25))
        bm.pack(side="left")
        bp = ttk.Button(r2, text="A+", width=3, command=lambda: self.scale_table(1.25))
        bp.pack(side="left", padx=2)
        Tooltip(bm, "Micsoreaza tabelul (textul si celulele) de 1,25 ori")
        Tooltip(bp, "Mareste tabelul (textul si celulele) de 1,25 ori")
        self.ovr = {}       # {(x, y) rotunjit la 4 zecimale: {"d": text, "f": text}} - valori scrise de mana
        self._ed = None

        tf = ttk.Frame(frm)
        tf.pack(fill="both", expand=True)
        cols = (("nr", "Nr.", 46), ("x", "X", 124), ("y", "Y", 124), ("d", "Ø burghiu", 100), ("f", "Filet", 80))
        self.tree = ttk.Treeview(tf, columns=[c[0] for c in cols], show="headings")
        for c, t, w in cols:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="e" if c != "nr" else "center")
        ys = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=ys.set)
        self.tree.pack(side="left", fill="both", expand=True)
        ys.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.highlight())
        self.tree.bind("<Double-1>", self.on_tree_double)
        self.tree.bind("<Button-3>", self.on_tree_menu)

        r3 = ttk.Frame(frm)
        r3.pack(fill="x", pady=(4, 0))
        self.edit_btn = ttk.Button(r3, text="✎ Editeaza Ø burghiu / Filet", command=self.edit_selected)
        self.edit_btn.pack(side="left")
        self.auto_btn = ttk.Button(r3, text="Valori automate", command=self.reset_selected)
        self.auto_btn.pack(side="left", padx=4)
        ttk.Label(r3, text="(dublu click / click dreapta pe celula)", foreground="#666").pack(side="left")
        Tooltip(self.edit_btn, "Schimba textul din rubrica Ø burghiu sau Filet pentru gaurile selectate.\n"
                               "Se schimba doar textul din tabel; cercurile din desen raman la fel.")
        Tooltip(self.auto_btn, "Gaurile selectate revin la valorile citite din desen.")

        self.summary = ttk.Label(frm, text="", wraplength=520, justify="left")
        self.summary.pack(fill="x", pady=4)
        b = ttk.Frame(frm)
        b.pack(fill="x")
        ttk.Button(b, text="Numeroteaza + tabel in desen", command=self.insert_in_drawing).pack(side="left")
        ttk.Button(b, text="Export Excel…", command=self.export_excel).pack(side="left", padx=4)
        ttk.Button(b, text="Inchide", command=self.close).pack(side="right")
        b2 = ttk.Frame(frm)
        b2.pack(fill="x", pady=(4, 0))
        self.regen_btn = ttk.Button(b2, text="↻ Regenereaza tabelul din desen", command=self.regenerate)
        self.regen_btn.pack(side="left")
        self.del_btn = ttk.Button(b2, text="🗑 Sterge tabelul din desen", command=self.delete_table)
        self.del_btn.pack(side="left", padx=4)
        Tooltip(self.regen_btn, "Dupa ce ati adaugat / sters / mutat gauri: tabelul si numerele se refac\n"
                                "cu aceleasi setari (origine, zecimale, grupare) si in acelasi loc.")
        Tooltip(self.del_btn, "Sterge tabelul de gauri, numerele de langa gauri si marcajul originii. Ctrl+Z = anuleaza.")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._hl = None
        self.load_settings()
        self.refresh()

    # ---- origine
    def on_origin(self):
        if self.origin.get() == self.ORIGINS[3] and self.picked is None:
            self.pick_origin()
        else:
            self.refresh()

    def pick_origin(self):
        self.app.set_status("Click pe desen pentru originea tabelului de gauri (agatare activa)")
        self.app.pick_origin_cb = self.set_picked
        self.app.focus_set()

    def set_picked(self, x, y):
        self.picked = (x, y)
        self.origin.set(self.ORIGINS[3])
        self.refresh()
        self.lift()

    def origin_point(self):
        return hole_origin(self.app.doc, self.ORIGINS.index(self.origin.get()), self.picked)

    def origin_text(self):
        ox, oy = self.origin_point()
        return f"{self.origin.get()} (X={fmt_num(ox, 3)}, Y={fmt_num(oy, 3)} in coordonatele desenului)"

    # ---- tabel
    def refresh(self):
        if self.app.doc is None:
            self.rows = []
            return
        ox, oy = self.origin_point()
        self.rows = hole_rows(self.app.doc, ox, oy, self.group.get())
        thr = hole_threads(self.app.doc)                # gaura nefiletata = rubrica Filet goala
        self.thr = {i: thr.get((round(x, 4), round(y, 4)), "") for i, x, y, *_ in self.rows}
        dec = int(self.dec.get())
        sel = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        for i, x, y, d, X, Y in self.rows:
            self.tree.insert("", "end", iid=str(i), values=(i, fmt_num(X, dec), fmt_num(Y, dec),
                                                            self.cell(i, "d"), self.cell(i, "f")))
        keep = [s for s in sel if self.tree.exists(s)]
        if keep:
            self.tree.selection_set(keep)
        cnt = {}
        for *_, d, _X, _Y in self.rows:
            k = fmt_num(d, dec)
            cnt[k] = cnt.get(k, 0) + 1
        has = bool(self.table_ents())
        for b_ in (getattr(self, "regen_btn", None), getattr(self, "del_btn", None)):
            if b_ is not None:
                b_.state(["!disabled"] if has else ["disabled"])
        nth = sum(1 for i in self.thr if self.cell(i, "f"))
        self.summary.configure(text=f"{len(self.rows)} gauri" + (f" ({nth} filetate)" if nth else "") + ".  " +
                               ",  ".join(f"Ø{k} × {v}" for k, v in sorted(cnt.items(), key=lambda kv: -float(kv[0].replace(',', '.'))))
                               + f"\nOrigine: {self.origin_text()}")

    # ---- marime, zecimale, valori scrise de mana
    def text_h(self):
        try:
            h = float(self.h.get().replace(",", "."))
        except ValueError:
            return None
        return h if 0.01 <= h <= 10000 else None

    def _key(self, i):
        r = next((r for r in self.rows if r[0] == i), None)
        return None if r is None else (round(r[1], 4), round(r[2], 4))

    def cell(self, i, col):
        """Textul din rubrica Ø burghiu ('d') sau Filet ('f') al gaurii i: scris de mana sau automat."""
        o = self.ovr.get(self._key(i), {})
        if col in o:
            return o[col]
        if col == "f":
            return self.thr.get(i, "")
        r = next(r for r in self.rows if r[0] == i)
        return fmt_num(r[3], int(self.dec.get()))

    def set_cell(self, ids, col, text):
        """Scrie textul in rubrica col a gaurilor ids; textul automat sterge valoarea scrisa de mana."""
        text = fara_diacritice(text.strip())
        for i in ids:
            k = self._key(i)
            if k is None:
                continue
            o = self.ovr.setdefault(k, {})
            o.pop(col, None)
            if text != self.cell(i, col):
                o[col] = text
            if not o:
                self.ovr.pop(k, None)
        self.refresh()
        self.apply_to_table()

    def reset_selected(self):
        ids = [int(s) for s in self.tree.selection()]
        if not ids:
            self.app.set_status("Tabel gauri: selectati intai randurile (gaurile) din lista")
            return
        for i in ids:
            self.ovr.pop(self._key(i), None)
        self.refresh()
        self.apply_to_table()

    def edit_selected(self, col=None):
        ids = [int(s) for s in self.tree.selection()]
        if not ids:
            messagebox.showinfo("Tabel gauri", "Selectati intai randurile (gaurile) din lista.\n"
                                               "Ctrl / Shift + click = mai multe.", parent=self)
            return
        dlg = tk.Toplevel(self)
        dlg.title("Editeaza tabel gauri")
        dlg.transient(self)
        f = ttk.Frame(dlg, padding=10)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text=f"Gaurile: {', '.join(map(str, ids[:20]))}" + (" ..." if len(ids) > 20 else "")
                  ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        vs = {}
        first = None
        for r, (c, lbl) in enumerate((("d", "Ø burghiu:"), ("f", "Filet:")), 1):
            vals = {self.cell(i, c) for i in ids}
            vs[c] = tk.StringVar(value=vals.pop() if len(vals) == 1 else "")
            ttk.Label(f, text=lbl).grid(row=r, column=0, sticky="w")
            en = ttk.Entry(f, textvariable=vs[c], width=22)
            en.grid(row=r, column=1, sticky="w", padx=4, pady=2)
            if first is None or c == col:
                first = en
        mixed = {c: len({self.cell(i, c) for i in ids}) > 1 for c in vs}
        ttk.Label(f, text="Rubrica lasata goala la valori diferite = neschimbata.\nFilet gol = fara filet in tabel.",
                  foreground="#666").grid(row=3, column=0, columnspan=2, sticky="w", pady=4)

        def ok(_e=None):
            for c in ("d", "f"):
                if mixed[c] and not vs[c].get().strip():
                    continue
                self.set_cell(ids, c, vs[c].get())
            dlg.destroy()
        b = ttk.Frame(f)
        b.grid(row=4, column=0, columnspan=2, sticky="e")
        ttk.Button(b, text="OK", command=ok).pack(side="left")
        ttk.Button(b, text="Renunta", command=dlg.destroy).pack(side="left", padx=4)
        dlg.bind("<Return>", ok)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self.edit_win = dlg
        first.focus_set()
        first.select_range(0, "end")

    def on_tree_double(self, ev):
        iid = self.tree.identify_row(ev.y)
        if not iid:
            return
        col = {"#4": "d", "#5": "f"}.get(self.tree.identify_column(ev.x))
        if col is None:
            return
        if iid not in self.tree.selection():
            self.tree.selection_set(iid)
        self.edit_selected(col)
        return "break"

    def on_tree_menu(self, ev):
        iid = self.tree.identify_row(ev.y)
        if iid and iid not in self.tree.selection():
            self.tree.selection_set(iid)
        col = {"#4": "d", "#5": "f"}.get(self.tree.identify_column(ev.x))
        m = tk.Menu(self, tearoff=0)
        m.add_command(label="Editeaza Ø burghiu…", command=lambda: self.edit_selected("d"))
        m.add_command(label="Editeaza Filet…", command=lambda: self.edit_selected("f"))
        m.add_command(label="Sterge filetul din tabel", command=lambda: self.set_cell(
            [int(s) for s in self.tree.selection()], "f", ""))
        m.add_separator()
        m.add_command(label="Valori automate", command=self.reset_selected)
        m.tk_popup(ev.x_root, ev.y_root)

    def on_format(self, quiet=False):
        """Zecimalele / marimea textului s-au schimbat: lista si tabelul din desen (daca exista)."""
        if self.text_h() is None:
            if not quiet:
                messagebox.showerror("Tabel gauri", "Marimea textului trebuie sa fie un numar pozitiv.", parent=self)
            return
        key = (int(self.dec.get()), self.text_h())
        if quiet and key == getattr(self, "_fmt_last", key):
            return
        self._fmt_last = key
        self.refresh()
        self.apply_to_table()

    def scale_table(self, f):
        h = (self.text_h() or 3.5) * f
        self.h.set(f"{h:.3f}".rstrip("0").rstrip(".").replace(".", ","))
        self.on_format()

    def apply_to_table(self):
        """Refac tabelul din desen pe loc cu setarile din fereastra (Ctrl+Z = anuleaza)."""
        old = self.table_ents()
        if not old or not self.rows:
            return
        self._fmt_last = (int(self.dec.get()), self.text_h())
        self.insert_in_drawing(at=self.table_pos(old), replace=old)

    def highlight(self):
        ax = self.app.ax
        if self._hl is not None:
            try:
                self._hl.remove()
            except Exception:
                pass
            self._hl = None
        sel = [int(s) for s in self.tree.selection()]
        pts = [(r[1], r[2]) for r in self.rows if r[0] in sel]
        if pts:
            (self._hl,) = ax.plot([p[0] for p in pts], [p[1] for p in pts], "o", ms=16, mfc="none",
                                  mec="#ff6600", mew=2, zorder=1e6)
        self.app.canvas.draw_idle()

    def close(self):
        if self._hl is not None:
            try:
                self._hl.remove()
            except Exception:
                pass
            self.app.canvas.draw_idle()
        self.app.pick_origin_cb = None
        self.app.hole_dialog = None
        self.destroy()

    # ---- tabelul existent: gasire, setari, regenerare, stergere
    def table_ents(self):
        """Tot ce a pus tabelul de gauri in desen (stratul TABEL_GAURI): tabelul, numerele, marcajul originii."""
        if self.app.doc is None:
            return []
        return [e for e in self.app.doc.modelspace() if e.dxf.get("layer", "0").upper() == "TABEL_GAURI"]

    def _title(self, ents=None):
        return next((e for e in (ents if ents is not None else self.table_ents())
                     if e.dxftype() == "TEXT" and e.dxf.text == "TABEL GAURI"), None)

    def table_pos(self, ents):
        """Coltul stanga-sus al cadrului tabelului (si dupa ce a fost mutat)."""
        t = self._title(ents)
        if t is None:
            return None
        grp = [e for e in table_group(self.app.doc.modelspace(), t) if e.dxftype() == "LINE"]
        if not grp:
            return None
        xs = [p.x for e in grp for p in (e.dxf.start, e.dxf.end)]
        ys = [p.y for e in grp for p in (e.dxf.start, e.dxf.end)]
        return min(xs), max(ys)

    def load_settings(self):
        """Setarile cu care a fost facut tabelul din desen (origine, punct, zecimale, grupare)."""
        t = self._title()
        try:
            if t is None or not t.has_xdata(HOLE_APPID):
                return False
            v = [x.value for x in t.get_xdata(HOLE_APPID)]
            if len(v) < 6 or v[0] != "SETARI":
                return False
            self.origin.set(self.ORIGINS[int(v[1])])
            self.picked = (float(v[2]), float(v[3])) if int(v[1]) == 3 else self.picked
            self.dec.set(int(v[4]))
            self.group.set(bool(v[5]))
            if len(v) > 6 and not isinstance(v[6], str):       # v4.32: marimea textului
                self.h.set(f"{float(v[6]):.3f}".rstrip("0").rstrip(".").replace(".", ","))
            self.ovr = {}
            for s in v[6:]:                                     # "OVR|d|x|y|text" = valoare scrisa de mana
                if isinstance(s, str) and s.startswith("OVR|"):
                    _, c, xs, ys, t = s.split("|", 4)
                    self.ovr.setdefault((round(float(xs), 4), round(float(ys), 4)), {})[c] = t
            self._fmt_last = (int(self.dec.get()), self.text_h())
            return True
        except Exception:
            return False

    def regenerate(self):
        old = self.table_ents()
        if not old:
            messagebox.showinfo("Tabel gauri", "In desen nu exista un tabel de gauri. Folositi "
                                               "Numeroteaza + tabel in desen.", parent=self)
            return
        same = self.load_settings()
        pos = self.table_pos(old)
        self.refresh()
        self.insert_in_drawing(at=pos, replace=old)
        self.app.set_status(f"Tabel gauri regenerat: {len(self.rows)} gauri, "
                            + ("aceleasi setari" if same else "setarile din fereastra")
                            + (" si acelasi loc" if pos else "") + ".  Ctrl+Z = anuleaza")

    def delete_table(self):
        old = self.table_ents()
        if not old:
            messagebox.showinfo("Tabel gauri", "In desen nu exista un tabel de gauri.", parent=self)
            return
        app = self.app
        msp = app.doc.modelspace()
        for e in old:
            msp.unlink_entity(e)
        app.added_dims.append(("replace", old, []))
        app.modified = True
        app.collect_geometry()
        app.render(keep_view=True)
        app.update_info()
        self.refresh()
        app.set_status("Tabelul de gauri, numerele si marcajul originii au fost sterse.  Ctrl+Z = anuleaza")

    # ---- inserare in DXF
    def insert_in_drawing(self, at=None, replace=None):
        app = self.app
        if not self.rows:
            messagebox.showinfo("Tabel gauri", "Nu am gasit gauri rotunde in desen.", parent=self)
            return
        if replace is None and self.table_ents():
            if not messagebox.askyesno("Tabel gauri", "Desenul are deja un tabel de gauri. Il inlocuiesc "
                                                      "(acelasi loc)?\nNu = mai pune unul.", parent=self):
                replace = []
            else:
                replace = self.table_ents()
                at = self.table_pos(replace)
        from ezdxf.enums import TextEntityAlignment as TA
        doc, msp = app.doc, app.doc.modelspace()
        if "TABEL_GAURI" not in doc.layers:
            doc.layers.add("TABEL_GAURI", color=7)
        h = self.text_h() or 3.5
        dec = int(self.dec.get())
        pos_, at = at, {"layer": "TABEL_GAURI"}
        for e in (replace or []):                       # tabelul vechi iese inainte de calculul locului
            msp.unlink_entity(e)
        ext = bbox.extents(msp)
        ents = []

        def txt(s, x, y, align, hh=h):
            t = msp.add_text(dxf_ro(s), height=hh, dxfattribs=at)
            t.set_placement((x, y), align=align)
            ents.append(t)

        def line(p1, p2):
            ents.append(msp.add_line(p1, p2, dxfattribs=at))

        # numere langa gauri
        for i, x, y, d, _X, _Y in self.rows:
            o = d / 2 * 0.7071 + h * 0.15
            txt(str(i), x + o, y + o, TA.BOTTOM_LEFT, h * 0.8)
        # marcaj origine
        ox, oy = self.origin_point()
        line((ox - 2 * h, oy), (ox + 2 * h, oy))
        line((ox, oy - 2 * h), (ox, oy + 2 * h))
        txt("X0,Y0", ox + h * 0.4, oy - h * 0.4, TA.TOP_LEFT, h * 0.7)
        # tabel in dreapta piesei
        n_before = len(ents)
        cells = [(str(i), fmt_num(X, dec), fmt_num(Y, dec), self.cell(i, "d"), self.cell(i, "f"))
                 for i, _x, _y, d, X, Y in self.rows]
        cw = [5 * h, (6 + dec) * h, (6 + dec) * h, max(9, 4 + dec) * h, 8 * h]
        for j in (3, 4):                    # textele scrise de mana pot fi mai lungi: celula se lateste
            longest = max((len(c[j]) for c in cells), default=0)
            cw[j] = max(cw[j], (longest * 0.8 + 2) * h)
        rh = 2 * h
        x0, ytop = pos_ if pos_ else (ext.extmax.x + 8 * h, ext.extmax.y)
        W = sum(cw)
        nrows = len(self.rows) + 2          # titlu + cap de tabel
        ybot = ytop - nrows * rh
        for k in range(nrows + 1):
            y = ytop - k * rh
            line((x0, y), (x0 + W, y))
        line((x0, ytop), (x0, ybot))
        line((x0 + W, ytop), (x0 + W, ybot))
        xc = x0
        for w in cw[:-1]:
            xc += w
            line((xc, ytop - rh), (xc, ybot))
        txt("TABEL GAURI", x0 + W / 2, ytop - rh / 2, TA.MIDDLE_CENTER)
        if HOLE_APPID not in doc.appids:
            doc.appids.new(HOLE_APPID)
        ppx, ppy = self.picked if self.picked else (0.0, 0.0)
        ents[-1].set_xdata(HOLE_APPID, [(1000, "SETARI"), (1070, self.ORIGINS.index(self.origin.get())),
                                        (1040, ppx), (1040, ppy), (1070, dec), (1070, 1 if self.group.get() else 0),
                                        (1040, h)]
                            + [(1000, f"OVR|{c}|{k[0]!r}|{k[1]!r}|{t}"[:250])
                               for k, o in self.ovr.items() for c, t in o.items()])
        xs = [x0 + sum(cw[:j]) + cw[j] / 2 for j in range(len(cw))]
        for j, s in enumerate(("Nr.", "X", "Y", "%%c burghiu", "Filet")):     # %%c = Ø in DXF
            txt(s, xs[j], ytop - 1.5 * rh, TA.MIDDLE_CENTER)
        for k, row in enumerate(cells):
            y = ytop - (k + 2.5) * rh
            for j, s in enumerate(row):
                if s:
                    txt(s, xs[j], y, TA.MIDDLE_CENTER, h * 0.9)
        tag_table(doc, ents[n_before:])
        if replace:
            app.added_dims.append(("replace", list(replace), ents))
        else:
            app.added_dims.append(ents)      # se poate anula cu „Anuleaza cota”
        app.modified = True
        app.collect_geometry()
        app.render(keep_view=bool(replace))
        app.update_info()
        if self._hl is not None:
            self._hl = None
        self.refresh()
        if app.mode.get():
            app.mode.set("")
            app.on_mode()
        app.set_status(f"Tabel cu {len(self.rows)} gauri inserat (stratul TABEL_GAURI). Il puteti muta oriunde: "
                       "click pe el si trageti (sau click, apoi click unde sa ajunga). Ctrl+Z il anuleaza.")

    # ---- Excel
    def export_excel(self):
        if not self.rows:
            messagebox.showinfo("Tabel gauri", "Nu am gasit gauri rotunde in desen.", parent=self)
            return
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        app = self.app
        if app.current_id:
            r = app.db.get(app.current_id)
            name, title = r["cod"], f"{r['cod']} – {r['denumire']}"
        else:
            name = os.path.splitext(os.path.basename(app.doc_path or "desen"))[0]
            title = os.path.basename(app.doc_path or "desen")
        p = filedialog.asksaveasfilename(parent=self, title="Export Excel", initialdir=OUT,
                                         initialfile=f"{safe_name(name)}_gauri.xlsx",
                                         defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")])
        if not p:
            return
        dec = int(self.dec.get())
        nf = "0" if dec == 0 else "0." + "0" * dec
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Gauri"
        bold = Font(bold=True)
        thin = Side(style="thin")
        border = Border(left=thin, right=thin, top=thin, bottom=thin)
        fill = PatternFill("solid", fgColor="DDDDDD")
        ws["A1"] = "Tabel gauri"
        ws["A1"].font = Font(bold=True, size=14)
        ws["A2"], ws["B2"] = "Desen:", fara_diacritice(title)
        ws["A3"], ws["B3"] = "Origine:", self.origin_text()
        ws["A4"], ws["B4"] = "Data:", today()
        cnc = lambda X, Y: f"X{round(X, 3) + 0.0:.3f} Y{round(Y, 3) + 0.0:.3f}"   # format CNC, fara -0.000
        hdr = ["Nr.", "X", "Y", "Ø", "Raza", "Cicluri gaurire (CNC)"]
        ws.append([])
        ws.append(hdr)
        hr = ws.max_row
        for c in range(1, 7):
            cell = ws.cell(hr, c)
            cell.font, cell.fill, cell.border = bold, fill, border
            cell.alignment = Alignment(horizontal="center")
        for i, _x, _y, d, X, Y in self.rows:
            ws.append([i, round(X, 6), round(Y, 6), round(d, 6), round(d / 2, 6), cnc(X, Y)])
            rr = ws.max_row
            for c in range(1, 7):
                ws.cell(rr, c).border = border
                if 1 < c < 6:
                    ws.cell(rr, c).number_format = nf
            ws.cell(rr, 6).font = Font(name="Consolas")
        ws.freeze_panes = ws.cell(hr + 1, 1)
        for col, w in zip("ABCDEF", (10, 14, 14, 12, 12, 28)):
            ws.column_dimensions[col].width = w
        # foaie separata doar cu liniile CNC, grupate pe diametre (de copiat direct in program)
        cs = wb.create_sheet("CNC")
        cs["A1"] = f"Coordonate centre gauri – origine: {fara_diacritice(self.origin_text())}"
        cs["A1"].font = bold
        row = 3
        for dval in sorted({round(r[3], 6) for r in self.rows}, reverse=True):
            cs.cell(row, 1, f"(GAURI D{dval:.3f})").font = Font(name="Consolas", bold=True)
            row += 1
            for i, _x, _y, d, X, Y in self.rows:
                if abs(round(d, 6) - dval) < 1e-9:
                    cs.cell(row, 1, cnc(X, Y)).font = Font(name="Consolas")
                    row += 1
            row += 1
        cs.column_dimensions["A"].width = 40
        # sumar pe diametre
        s = wb.create_sheet("Sumar")
        s.append(["Ø", "Bucati"])
        for c in (1, 2):
            s.cell(1, c).font, s.cell(1, c).fill, s.cell(1, c).border = bold, fill, border
        cnt = {}
        for *_, d, _X, _Y in self.rows:
            k = round(d, dec)
            cnt[k] = cnt.get(k, 0) + 1
        for d, n in sorted(cnt.items(), reverse=True):
            s.append([d, n])
            s.cell(s.max_row, 1).number_format = nf
            for c in (1, 2):
                s.cell(s.max_row, c).border = border
        s.append(["Total", len(self.rows)])
        s.cell(s.max_row, 1).font = s.cell(s.max_row, 2).font = bold
        s.column_dimensions["A"].width = 12
        s.column_dimensions["B"].width = 10
        try:
            wb.save(p)
        except PermissionError:
            messagebox.showerror("Export Excel", f"Nu pot scrie fisierul (e deschis in Excel?):\n{p}", parent=self)
            return
        app.set_status(f"Excel salvat: {p}")
        open_path(p)


class DrillDialog(tk.Toplevel):
    """Postprocesor Fidia - Gaurire G8x: 1) pozitiile bifate din tabelul de gauri, 2) ciclul (cu explicatii),
    3) tipul sculei (HSS / HSS-Co / Carbura) si 4) parametrii; operatia se adauga in programul din tab-ul
    Postprocesor."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Gaurire - cicluri fixe Fidia G8x")
        self.transient(app)
        self.geometry("1080x720")
        self.minsize(940, 620)
        self._hl, self._busy = None, False
        post = app.post_tab
        hd = app.hole_dialog
        st = hole_table_settings(app.doc) or {}
        if hd is not None:                      # aceeasi numerotare ca in fereastra Tabel gauri deschisa
            self.origin_idx, self.picked, self.group = HOLE_ORIGINS.index(hd.origin.get()), hd.picked, hd.group.get()
        else:                                   # ... sau ca in tabelul pus in desen
            self.origin_idx, self.picked, self.group = st.get("origin", 0), st.get("picked"), st.get("group", False)
        if self.origin_idx == 3 and not self.picked:
            self.origin_idx = 0
        frm = ttk.Frame(self, padding=8)
        frm.pack(fill="both", expand=True)
        frm.columnconfigure(0, weight=1)
        frm.columnconfigure(1, weight=1)
        frm.rowconfigure(0, weight=1)

        # ---- 1. pozitii
        f1 = ttk.LabelFrame(frm, text="1. Pozitiile de gaurit (numerele din tabelul de gauri)", padding=6)
        f1.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        tf = ttk.Frame(f1)
        tf.pack(fill="both", expand=True)
        cols = (("chk", "✔", 34), ("nr", "Nr.", 44), ("x", "X", 90), ("y", "Y", 90), ("d", "Ø", 64),
                ("f", "Filet", 64), ("op", "In op.", 60))
        self.tree = ttk.Treeview(tf, columns=[c[0] for c in cols], show="headings", selectmode="none")
        for c, t, w in cols:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="center" if c in ("chk", "nr", "op") else "e", stretch=c in ("x", "y"))
        ys = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=ys.set)
        self.tree.pack(side="left", fill="both", expand=True)
        ys.pack(side="right", fill="y")
        self.tree.tag_configure("on", background="#dff0d8")
        self.tree.bind("<Button-1>", self.on_click)
        r = ttk.Frame(f1)
        r.pack(fill="x", pady=(6, 0))
        ttk.Label(r, text="Pozitii:").pack(side="left")
        self.pos = tk.StringVar()
        e = ttk.Entry(r, textvariable=self.pos, width=20)
        e.pack(side="left", padx=4)
        Tooltip(e, "Pozitiile bifate, de ex. 1-4, 7, 9 (se pot si tasta)")
        self.pos.trace_add("write", lambda *a: self.from_text())
        for t_, c_ in (("Toate", self.check_all), ("Niciuna", self.check_none), ("Inverseaza", self.check_invert)):
            ttk.Button(r, text=t_, command=c_, width=10).pack(side="left", padx=1)
        r2 = ttk.Frame(f1)
        r2.pack(fill="x", pady=(4, 0))
        ttk.Label(r2, text="Bifeaza dupa Ø:").pack(side="left")
        self.by_d = tk.StringVar()
        self.by_d_cb = ttk.Combobox(r2, textvariable=self.by_d, state="readonly", width=16)
        self.by_d_cb.pack(side="left", padx=4)
        self.by_d_cb.bind("<<ComboboxSelected>>", lambda ev: self.check_diameter())
        self.nearest = tk.BooleanVar(value=False)
        c = ttk.Checkbutton(r2, text="Drum scurt", variable=self.nearest)
        c.pack(side="left", padx=(10, 0))
        Tooltip(c, "Bifat: gaurile se fac in ordinea celui mai scurt drum (cel mai apropiat vecin).\n"
                   "Nebifat: in ordinea numerelor din tabel.")
        self.orig_lbl = ttk.Label(f1, text="", foreground="#555", wraplength=470, justify="left")
        self.orig_lbl.pack(fill="x", pady=(4, 0))

        # ---- 2. ciclu
        right = ttk.Frame(frm)
        right.grid(row=0, column=1, sticky="nsew")
        f2 = ttk.LabelFrame(right, text="2. Ciclul (modal; G80 il anuleaza la sfarsit)", padding=6)
        f2.pack(fill="x")
        self.cycle = tk.StringVar(value="G82")
        cl = ttk.Frame(f2)
        cl.pack(fill="x")
        for k, (code, name, expl) in enumerate(FIDIA_CYCLES):
            b = ttk.Radiobutton(cl, text=f"{code}   {name}", value=code, variable=self.cycle)
            b.grid(row=k // 2, column=k % 2, sticky="w", padx=(0, 14), pady=1)
            Tooltip(b, expl)
        self.expl = tk.Label(f2, text="", justify="left", anchor="nw", wraplength=500, background="#f6f8fb",
                             relief="groove", padx=8, pady=5, font=("Segoe UI", 9), height=7)
        self.expl.pack(fill="x", pady=(6, 0))

        # ---- 3. scula
        f3 = ttk.LabelFrame(right, text="3. Scula", padding=6)
        f3.pack(fill="x", pady=(6, 0))
        self.tool = tk.StringVar(value=TOOL_TYPES[1])
        r = ttk.Frame(f3)
        r.pack(fill="x")
        ttk.Label(r, text="Tip:").pack(side="left")
        for t_ in TOOL_TYPES:
            ttk.Radiobutton(r, text=t_, value=t_, variable=self.tool).pack(side="left", padx=6)
        self.v = {k: tk.StringVar(value=val) for k, val in
                  (("T", "1"), ("D", ""), ("thr", ""), ("zs", post.v["zs"].get()), ("r", "2"), ("depth", "10"),
                   ("H", "0"), ("peck", ""), ("S", ""), ("F", ""))}
        self.mat = tk.StringVar(value=post.mat.get())
        g = ttk.Frame(f3)
        g.pack(fill="x", pady=(4, 0))
        ttk.Label(g, text="Material piesa:").grid(row=0, column=0, sticky="w")
        ttk.Combobox(g, textvariable=self.mat, values=PIECE_MATERIALS, state="readonly", width=22).grid(
            row=0, column=1, columnspan=3, sticky="w", padx=4)
        ttk.Label(g, text="Scula nr. T:").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(g, textvariable=self.v["T"], width=7).grid(row=1, column=1, sticky="w", padx=4)
        ttk.Label(g, text="Ø scula:").grid(row=1, column=2, sticky="e")
        ttk.Entry(g, textvariable=self.v["D"], width=8).grid(row=1, column=3, sticky="w", padx=4)
        ttk.Label(g, text="Filet:").grid(row=1, column=4, sticky="e")
        self.thr_e = ttk.Entry(g, textvariable=self.v["thr"], width=10)
        self.thr_e.grid(row=1, column=5, sticky="w", padx=4)
        Tooltip(self.thr_e, "Doar la G84: M10 (pas gros) sau M10x1,25 (pas fin). Pasul da avansul F = S x pas.")

        # ---- 4. parametri
        f4 = ttk.LabelFrame(right, text="4. Parametri (mm; Z0 = suprafata piesei din tab-ul Postprocesor)", padding=6)
        f4.pack(fill="x", pady=(6, 0))
        g = ttk.Frame(f4)
        g.pack(fill="x")
        self.ents = {}
        for k, (key, lbl, tip) in enumerate((
                ("zs", "Z ciclu (pornire / retragere):", "Cota Z din blocul ciclului: aici vine rapid sculeta "
                                                          "deasupra fiecarei gauri si tot aici se retrage intre "
                                                          "gauri. Trebuie sa fie peste prinderi."),
                ("r", "R - apropiere deasupra piesei:", "Pana la Z0 + R scula coboara rapid; de aici incepe avansul."),
                ("depth", "Adancime (de la Z0):", "Adancimea gaurii (partea cilindrica). Fundul E = Z0 - adancime "
                                                  "(- varful burghiului daca e bifat)."),
                ("H", "H - pauza la fund [s]:", "Pauza in secunde la fundul gaurii (numar intreg). La G83: 0 = "
                                                "iesire la R dupa fiecare pas, >0 = pauza de rupere a spanului."),
                ("peck", "D - ciupire (G83):", "Adancimea fiecarui pas la gaurirea adanca G83."),
                ("S", "S - turatie [rot/min]:", "Calculata din viteza de aschiere a sculei; se poate schimba."),
                ("F", "F - avans [mm/min]:", "Calculat din avansul pe rotatie; la G84 F = S x pas."))):
            row, col = k % 4, (k // 4) * 2
            ttk.Label(g, text=lbl).grid(row=row, column=col, sticky="w", pady=2, padx=(0 if col == 0 else 14, 0))
            en = ttk.Entry(g, textvariable=self.v[key], width=9)
            en.grid(row=row, column=col + 1, sticky="w", padx=4)
            Tooltip(en, tip)
            self.ents[key] = en
        self.tip = tk.BooleanVar(value=True)
        self.tip_c = ttk.Checkbutton(g, text="+ varful burghiului (0,3 x Ø)", variable=self.tip)
        self.tip_c.grid(row=3, column=2, columnspan=2, sticky="w", padx=(14, 0))
        Tooltip(self.tip_c, "Burghiu 118°: adauga 0,3 x Ø la adancime, ca partea cilindrica sa aiba toata adancimea.")
        self.rigid = tk.BooleanVar(value=True)
        self.rigid_c = ttk.Checkbutton(f4, text="Tarodare rigida (ax cu traductor): M19 inainte si L = pasul in bloc",
                                       variable=self.rigid)
        self.rigid_c.pack(anchor="w", pady=(4, 0))
        r = ttk.Frame(f4)
        r.pack(fill="x", pady=(4, 0))
        ttk.Button(r, text="↻ Recalculeaza S, F", command=self.recalc).pack(side="left")
        self.cinfo = ttk.Label(r, text="", foreground="#1f4e79")
        self.cinfo.pack(side="left", padx=8)

        b = ttk.Frame(frm)
        b.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Button(b, text="➕ Adauga operatia in program", command=self.apply, style="ToolBold.TButton").pack(side="left")
        self.msg = ttk.Label(b, text="", foreground="#2a7a2a")
        self.msg.pack(side="left", padx=10)
        ttk.Button(b, text="Inchide", command=self.close).pack(side="right")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())

        self.checked = set()
        self.load_rows()
        self.cycle.trace_add("write", lambda *a: self.on_cycle())
        for var in (self.tool, self.mat, self.v["D"], self.v["thr"]):
            var.trace_add("write", lambda *a: self.recalc(quiet=True))
        self.on_cycle()

    # ---- pozitii
    def load_rows(self):
        doc = self.app.doc
        ox, oy = hole_origin(doc, self.origin_idx, self.picked)
        self.rows = hole_rows(doc, ox, oy, self.group)
        thr = hole_threads(doc)
        self.thr = {i: thr.get((round(x, 4), round(y, 4)), "") for i, x, y, *_ in self.rows}
        self.origin_text = f"{HOLE_ORIGINS[self.origin_idx]} (X={fmt_num(ox, 3)}, Y={fmt_num(oy, 3)})"
        self.orig_lbl.configure(text=f"{len(self.rows)} gauri. Coordonate fata de: {self.origin_text} - aceeasi "
                                     "origine si numerotare ca in Tabel gauri. Click pe un rand = bifat / debifat.")
        ds = sorted({round(r[3], 4) for r in self.rows}, reverse=True)
        self.by_d_cb.configure(values=[f"Ø{fmt_num(d, 3)} ({sum(1 for r in self.rows if round(r[3], 4) == d)} buc)"
                                       for d in ds])
        self._ds = ds
        self.checked &= {r[0] for r in self.rows}
        self.fill_tree()

    def in_ops(self, nr):
        return ",".join(str(k) for k, op in enumerate(self.app.post_ops, 1)
                        if op.get("doc_id") == id(self.app.doc) and nr in {p[0] for p in op.get("pts", ())})

    def fill_tree(self):
        self.tree.delete(*self.tree.get_children())
        for i, x, y, d, X, Y in self.rows:
            on = i in self.checked
            self.tree.insert("", "end", iid=str(i), tags=("on",) if on else (),
                             values=("☑" if on else "☐", i, fmt_num(X, 3), fmt_num(Y, 3), fmt_num(d, 3),
                                     self.thr.get(i, ""), self.in_ops(i)))

    def on_click(self, ev):
        iid = self.tree.identify_row(ev.y)
        if not iid or self.tree.identify_region(ev.x, ev.y) == "heading":
            return
        self.set_checked(self.checked ^ {int(iid)})
        return "break"

    def set_checked(self, nums):
        self._busy = True
        self.pos.set(fmt_positions(nums))
        self._busy = False
        self.checked = set(nums)
        self.after_checks()

    def from_text(self):
        if self._busy:
            return
        try:
            nums = parse_positions(self.pos.get())
        except ValueError:
            return
        self.checked = nums & {r[0] for r in self.rows}
        self.after_checks()

    def after_checks(self):
        for i, *_ in self.rows:
            on = i in self.checked
            self.tree.set(str(i), "chk", "☑" if on else "☐")
            self.tree.item(str(i), tags=("on",) if on else ())
        self.highlight()
        self.auto_tool()

    def check_all(self):
        self.set_checked({r[0] for r in self.rows})

    def check_none(self):
        self.set_checked(set())

    def check_invert(self):
        self.set_checked({r[0] for r in self.rows} - self.checked)

    def check_diameter(self):
        k = self.by_d_cb.current()
        if k >= 0:
            d = self._ds[k]
            self.set_checked({r[0] for r in self.rows if round(r[3], 4) == d})

    def highlight(self):
        if self._hl is not None:
            try:
                self._hl.remove()
            except Exception:
                pass
            self._hl = None
        pts = [(r[1], r[2]) for r in self.rows if r[0] in self.checked]
        if pts:
            (self._hl,) = self.app.ax.plot([p[0] for p in pts], [p[1] for p in pts], "o", ms=16, mfc="none",
                                           mec="#ff6600", mew=2, zorder=1e6)
        self.app.canvas.draw_idle()

    def sel_rows(self):
        return [r for r in self.rows if r[0] in self.checked]

    # ---- ciclu / scula
    def on_cycle(self):
        cyc = self.cycle.get()
        self.expl.configure(text=FIDIA_CYCLE[cyc][2])
        self.thr_e.state(["!disabled"] if cyc == "G84" else ["disabled"])
        self.rigid_c.state(["!disabled"] if cyc == "G84" else ["disabled"])
        self.tip_c.state(["!disabled"] if cyc in ("G82", "G83") else ["disabled"])
        self.ents["peck"].state(["!disabled"] if cyc == "G83" else ["disabled"])
        r = self.v["r"].get().strip()
        if cyc == "G84" and r == "2":
            self.v["r"].set("5")
        elif cyc != "G84" and r == "5":
            self.v["r"].set("2")
        self.auto_tool()
        if cyc == "G83" and not self.v["peck"].get().strip():
            try:
                self.v["peck"].set(ro_num(max(1.0, round(calc(self.v["D"].get()), 1)), 1))
            except Exception:
                pass
        self.recalc(quiet=True)

    def auto_tool(self):
        """Ø sculei (si filetul la G84) dupa gaurile bifate."""
        rows = self.sel_rows()
        if not rows:
            return
        ds = {round(r[3], 4) for r in rows}
        if self.cycle.get() == "G84":
            ths = {self.thr.get(r[0], "") for r in rows}
            if len(ths) == 1 and "" not in ths:
                name = ths.pop()
            elif len(ds) == 1:
                name = thread_name(*thread_for_hole(next(iter(ds))))
            else:
                return
            try:
                d, _P = thread_parse(name)
            except ValueError:
                return
            self.v["thr"].set(name)
            self.v["D"].set(ro_num(d))
        elif len(ds) == 1:
            self.v["D"].set(ro_num(next(iter(ds))))

    def recalc(self, quiet=False):
        cyc = self.cycle.get()
        try:
            D = calc(self.v["D"].get())
            P = thread_parse(self.v["thr"].get())[1] if cyc == "G84" else None
            smax = calc(self.app.post_tab.v["smax"].get())
        except Exception:
            self.cinfo.configure(text="")
            if not quiet:
                messagebox.showerror("Gaurire", "Completati Ø sculei" + (" si filetul (M10)" if cyc == "G84" else "")
                                     + ".", parent=self)
            return
        if D <= 0:
            return
        c = cut_data(cyc, self.tool.get(), self.mat.get(), D, P, smax)
        self.v["S"].set(str(c["S"]))
        self.v["F"].set(str(c["F"]))
        self.cinfo.configure(text=f"{c['text']}  ->  S{c['S']}  F{c['F']}")

    # ---- operatia
    def make_op(self):
        cyc = self.cycle.get()
        rows = self.sel_rows()
        if not rows:
            raise ValueError("Bifati cel putin o pozitie din tabel.")

        def num(key, name, pos=True, zero_ok=False):
            try:
                x = calc(self.v[key].get())
            except Exception:
                raise ValueError(f"{name}: valoare gresita „{self.v[key].get()}”")
            if pos and (x < 0 or (x == 0 and not zero_ok)):
                raise ValueError(f"{name} trebuie sa fie mai mare ca 0.")
            return x

        try:
            T = int(self.v["T"].get().strip())
            assert T >= 0
        except Exception:
            raise ValueError("Numarul sculei T trebuie sa fie un numar intreg (ex. 1).")
        D = num("D", "Ø scula")
        zs = num("zs", "Z ciclu", pos=False)
        r = num("r", "R", zero_ok=True)
        depth = num("depth", "Adancimea")
        try:
            H = int(self.v["H"].get().strip() or "0")
        except ValueError:
            raise ValueError("Pauza H se scrie in secunde intregi (ex. 0, 2).")
        if H < 0 and cyc != "G86":
            raise ValueError("Pauza H negativa se poate doar la G86.")
        S = int(round(num("S", "Turatia S")))
        F = int(round(num("F", "Avansul F")))
        thr, P, peck = "", None, 0.0
        if cyc == "G84":
            try:
                d_, P = thread_parse(self.v["thr"].get())
            except ValueError as ex:
                raise ValueError(f"Filet: {ex}")
            thr = thread_name(d_, P)
            S = tap_speed(S, P)
            F = int(round(S * P))
        if cyc == "G83":
            peck = num("peck", "Ciupirea D")
        z0 = self.app.post_tab.z0()
        if zs <= z0 + r:
            raise ValueError(f"Z ciclu ({fmt_num(zs, 3)}) trebuie sa fie deasupra planului R = Z0 + R "
                             f"({fmt_num(z0 + r, 3)}).")
        pts = [(i, X, Y) for i, _x, _y, _d, X, Y in rows]
        if self.nearest.get():
            pts = order_nearest(pts)
        return dict(cycle=cyc, tool=self.tool.get(), mat=self.mat.get(), T=T, D=D, thr=thr, P=P, pts=pts, zs=zs,
                    r=r, depth=depth, tip=self.tip.get() and cyc in ("G82", "G83"), H=H, peck=peck, S=S, F=F,
                    rigid=self.rigid.get() and cyc == "G84", origin=self.origin_text, doc_id=id(self.app.doc),
                    piece=self.app.post_tab.piece(),
                    hole_d=sorted({round(rr[3], 4) for rr in rows}))

    def apply(self):
        try:
            op = self.make_op()
        except ValueError as ex:
            messagebox.showerror("Gaurire", str(ex), parent=self)
            return None
        if len(op["hole_d"]) > 1 and not messagebox.askyesno(
                "Gaurire", "Gaurile bifate au diametre diferite: "
                + ", ".join("Ø" + ro_num(d) for d in op["hole_d"])
                + f".\nToate se fac cu aceeasi scula Ø{ro_num(op['D'])}. Continuati?", parent=self):
            return None
        app = self.app
        app.post_ops.append(op)
        app.post_tab.refresh()
        self.fill_tree()
        k = len(app.post_ops)
        txt = (f"Operatia {k} adaugata: {op['cycle']} {FIDIA_CYCLE[op['cycle']][1]}, T{op['T']} "
               f"Ø{ro_num(op['D'])} {op['tool']}, {len(op['pts'])} gauri.")
        self.msg.configure(text=txt)
        app.set_status(txt + " Programul e in tab-ul Postprocesor (stanga).")
        return op

    def close(self):
        if self._hl is not None:
            try:
                self._hl.remove()
            except Exception:
                pass
            self.app.canvas.draw_idle()
        self.app.drill_dialog = None
        self.destroy()


class MillDialog(tk.Toplevel):
    """Postprocesor Fidia - Frezare: contur exterior / interior si pocket cu insule. Traseul CENTRULUI frezei
    se calculeaza aici (fara G41 / G42), mereu in sensul avansului (frezare concordanta, M03), cu razele cele
    mai mici posibile pentru freza; operatia se adauga in programul din tab-ul Postprocesor."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Frezare contur / pocket - Fidia (traseul centrului, fara compensare)")
        self.transient(app)
        self.geometry("1240x720")
        self.minsize(1100, 640)
        self.sel = None                   # (contur, insule) ales pe desen
        self.plan = None                  # traseele calculate pentru parametrii curenti
        self._art = []
        post = app.post_tab
        st = hole_table_settings(app.doc) or {}
        hd = app.hole_dialog
        if hd is not None:
            self.picked = hd.picked
            oi = HOLE_ORIGINS.index(hd.origin.get())
        else:
            self.picked, oi = st.get("picked"), st.get("origin", 0)
        if oi == 3 and not self.picked:
            oi = 0
        frm = ttk.Frame(self, padding=8)
        frm.pack(fill="both", expand=True)
        body = ttk.Frame(frm)
        body.pack(fill="both", expand=True)
        left, right = ttk.Frame(body), ttk.Frame(body)
        left.pack(side="left", fill="y")
        right.pack(side="left", fill="both", expand=True, padx=(8, 0))

        f1 = ttk.LabelFrame(left, text="1. Operatia si conturul", padding=6)
        f1.pack(fill="x")
        self.kind = tk.StringVar(value="ext")
        r = ttk.Frame(f1)
        r.pack(fill="x")
        for k, t in MILL_KINDS:
            ttk.Radiobutton(r, text=t, value=k, variable=self.kind).pack(side="left", padx=(0, 12))
        r = ttk.Frame(f1)
        r.pack(fill="x", pady=(4, 0))
        b = ttk.Button(r, text="🖱 Alege conturul pe desen", command=self.pick, style="ToolBold.TButton")
        b.pack(side="left")
        Tooltip(b, "Click pe o linie / un arc / un cerc al conturului inchis.\nLa pocket si la conturul interior "
                   "contururile inchise din interior (primul nivel) sunt insule: freza le ocoleste.")
        self.sel_lbl = ttk.Label(r, text="Niciun contur ales.", foreground="#555")
        self.sel_lbl.pack(side="left", padx=8)
        r = ttk.Frame(f1)
        r.pack(fill="x", pady=(4, 0))
        ttk.Label(r, text="Origine X0 Y0:").pack(side="left")
        self.origin = tk.StringVar(value=HOLE_ORIGINS[oi])
        cb = ttk.Combobox(r, textvariable=self.origin, values=HOLE_ORIGINS, state="readonly", width=26)
        cb.pack(side="left", padx=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self.on_origin())
        b = ttk.Button(r, text="🖱 Alege pe desen", command=self.pick_origin)
        b.pack(side="left", padx=(2, 0))
        Tooltip(b, "Click pe desen = originea X0 Y0 a programului (agatare activa: colturi, capete, centre).\n"
                   "Originea apare pe desen cu o cruce rosie.")
        self.orig_lbl = ttk.Label(r, text="", foreground="#555")
        self.orig_lbl.pack(side="left", padx=6)

        f3 = ttk.LabelFrame(left, text="2. Freza", padding=6)
        f3.pack(fill="x", pady=(6, 0))
        self.tool = tk.StringVar(value=TOOL_TYPES[2])
        self.mat = tk.StringVar(value=post.mat.get())
        self.v = {k: tk.StringVar(value=val) for k, val in
                  (("T", "1"), ("D", "10"), ("z", "3"), ("depth", "5"), ("vs", "2"), ("stock", "0,2"),
                   ("hs", "50"), ("lead", ""), ("ramp", "3"), ("zs", post.v["zs"].get()), ("ra", "2"), ("zr", post.v["zs"].get()),
                   ("S", ""), ("F", ""), ("FA", ""))}
        g = ttk.Frame(f3)
        g.pack(fill="x")
        ttk.Label(g, text="Tip:").grid(row=0, column=0, sticky="w")
        rr = ttk.Frame(g)
        rr.grid(row=0, column=1, columnspan=5, sticky="w")
        for t_ in TOOL_TYPES:
            ttk.Radiobutton(rr, text=t_, value=t_, variable=self.tool).pack(side="left", padx=4)
        ttk.Label(g, text="Material piesa:").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Combobox(g, textvariable=self.mat, values=PIECE_MATERIALS, state="readonly", width=22).grid(
            row=1, column=1, columnspan=3, sticky="w", padx=4)
        for c, (key, lbl, tip) in enumerate((("T", "Scula nr. T:", "Numarul sculei din magazie (M06 T..)."),
                                             ("D", "Ø freza:", "Diametrul frezei cilindro-frontale. Traseul tine "
                                                               "cont de el (raza frezei), fara G41 / G42."),
                                             ("z", "Dinti:", "Numarul de dinti (pentru avans)."))):
            ttk.Label(g, text=lbl).grid(row=2, column=2 * c, sticky="w" if c == 0 else "e", pady=2)
            en = ttk.Entry(g, textvariable=self.v[key], width=8)
            en.grid(row=2, column=2 * c + 1, sticky="w", padx=4)
            Tooltip(en, tip)

        f4 = ttk.LabelFrame(left, text="3. Parametri (mm; Z0 = suprafata piesei din tab-ul Postprocesor)", padding=6)
        f4.pack(fill="x", pady=(6, 0))
        g = ttk.Frame(f4)
        g.pack(fill="x")
        self.ents = {}
        for k, (key, lbl, tip) in enumerate((
                ("depth", "Adancime (de la Z0):", "Adancimea frezarii. Fundul = Z0 - adancime."),
                ("vs", "Pas in Z (max):", "Adancimea maxima a unei treceri; adancimea se imparte in pasi egali."),
                ("stock", "Adaos finisare:", "Contur interior / exterior cu semifabricat: degrosarea lasa adaosul, "
                                              "apoi finisarea pe contur.\nContur exterior fara semifabricat: ignorat "
                                              "(o singura traiectorie).\n"
                                              "Pocket: golirea lasa adaosul pe pereti si insule, finisarea il ia.\n"
                                              "0 = o singura trecere (contur)."),
                ("hs", "Pas lateral [% Ø]:", "Pocket si contur exterior cu semifabricat: distanta intre treceri, in % din diametrul "
                                             "frezei (se micsoreaza automat ca sa nu ramana material)."),
                ("lead", "Raza intrare:", "Intrare / iesire tangenta pe sfert de cerc, pe partea libera "
                                          "(ca la ciclurile Fidia). Gol = raza frezei. Se micsoreaza daca nu incape."),
                ("ramp", "Unghi elice [°]:", "Pocket: coborarea in material pe elice G23 cu acest unghi "
                                             "(0 = coborare verticala cu avansul FA)."),
                ("zs", "Z siguranta:", "Cota Z la care se fac deplasarile rapide intre operatii (peste prinderi)."),
                ("ra", "R apropiere:", "Pana la Z0 + R (sau R deasupra nivelului golit) scula coboara rapid."),
                ("S", "S [rot/min]:", "Calculata din viteza de aschiere; se poate schimba."),
                ("F", "F contur [mm/min]:", "Avansul de frezare (din avansul pe dinte)."),
                ("FA", "FA patrundere:", "Avansul in Z (coborare / elice), implicit 30% din F."))):
            row, col = k % 6, (k // 6) * 2
            ttk.Label(g, text=lbl).grid(row=row, column=col, sticky="w", pady=2, padx=(0 if col == 0 else 18, 0))
            en = ttk.Entry(g, textvariable=self.v[key], width=9)
            en.grid(row=row, column=col + 1, sticky="w", padx=4)
            Tooltip(en, tip)
            self.ents[key] = en
        r = ttk.Frame(f4)
        r.pack(fill="x", pady=(4, 0))
        ttk.Button(r, text="↻ Recalculeaza S, F", command=self.recalc).pack(side="left")
        self.cinfo = ttk.Label(r, text="", foreground="#1f4e79")
        self.cinfo.pack(side="left", padx=8)

        self.build_ext(right)
        f5 = ttk.LabelFrame(right, text="5. Traseul", padding=6)
        f5.pack(fill="both", expand=True, pady=(6, 0))
        r = ttk.Frame(f5)
        r.pack(fill="x")
        ttk.Button(r, text="▶ Calculeaza si arata traseul", command=self.compute).pack(side="left")
        self.info = tk.Label(f5, text=MILL_INFO, justify="left", anchor="nw", wraplength=560, background="#f6f8fb",
                             relief="groove", padx=8, pady=5, font=("Segoe UI", 9))
        self.info.pack(fill="both", expand=True, pady=(6, 0))

        b = ttk.Frame(frm)
        b.pack(fill="x", pady=(8, 0))
        ttk.Button(b, text="➕ Adauga operatia in program", command=self.apply, style="ToolBold.TButton").pack(side="left")
        self.msg = ttk.Label(b, text="", foreground="#2a7a2a")
        self.msg.pack(side="left", padx=10)
        ttk.Button(b, text="Inchide", command=self.close).pack(side="right")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        for var in (self.tool, self.mat, self.v["D"], self.v["z"]):
            var.trace_add("write", lambda *a: self.recalc(quiet=True))
        for key in ("D", "stock", "hs", "lead", "ramp"):
            self.v[key].trace_add("write", lambda *a: self.invalidate())
        self.kind.trace_add("write", lambda *a: self.on_kind())
        self.on_origin(ask=False)
        self.recalc(quiet=True)
        self.on_kind()

    # ---- origine
    def on_origin(self, ask=True):
        idx = HOLE_ORIGINS.index(self.origin.get())
        if idx == 3 and (ask or self.picked is None):
            self.pick_origin()
            if self.picked is None:
                return
        self.o = hole_origin(self.app.doc, idx, self.picked)
        self.orig_lbl.configure(text=f"(X={fmt_num(self.o[0], 3)}, Y={fmt_num(self.o[1], 3)})")
        self.draw_origin()

    def pick_origin(self):
        self.app.set_status("Frezare: click pe desen pentru originea X0 Y0 (agatare activa)")
        self.app.pick_origin_cb = self.set_picked
        self.app.focus_set()

    def set_picked(self, x, y):
        self.picked = (x, y)
        self.origin.set(HOLE_ORIGINS[3])
        self.on_origin(ask=False)
        self.app.set_status(f"Frezare: originea X0 Y0 = X{fmt_num(x, 3)} Y{fmt_num(y, 3)} (desen)")
        self.lift()

    def draw_origin(self):
        """Crucea rosie X0 Y0 pe desen (cat timp fereastra e deschisa)."""
        for a in getattr(self, "_orig_art", []):
            try:
                a.remove()
            except Exception:
                pass
        ax = self.app.ax
        x, y = self.o
        self._orig_art = ax.plot([x], [y], "+", color="#d00000", ms=18, mew=2, zorder=1e6 + 3)
        self._orig_art += ax.plot([x], [y], "o", mfc="none", mec="#d00000", ms=9, mew=1.5, zorder=1e6 + 3)
        self._orig_art.append(ax.annotate("X0 Y0", (x, y), xytext=(8, 8), textcoords="offset points",
                                          color="#d00000", fontsize=9, fontweight="bold", zorder=1e6 + 3))
        self.app.canvas.draw_idle()

    def origin_text(self):
        return f"{self.origin.get()} (X={fmt_num(self.o[0], 3)}, Y={fmt_num(self.o[1], 3)})"

    # ---- contur
    def pick(self):
        self.app.set_status("Frezare: click pe conturul inchis (linie, arc sau cerc)")
        self.app.pick_origin_cb = self.picked_at
        self.app.focus_set()

    def picked_at(self, x, y):
        r = self.contour_at(x, y)
        if isinstance(r, str):
            self.app.set_status("Frezare: " + r)
            self.sel_lbl.configure(text=r, foreground="#b00")
        else:
            self.sel = r
            if self._rect_auto or self.blank_rect_vals() is None:
                self.default_blank_rect()                     # semifabricatul implicit urmeaza conturul
            n = len(r[1])
            self.sel_lbl.configure(text=f"Contur ales ({len(r[0][0])} elemente)" + (f", {n} insule" if n else ""),
                                   foreground="#2a7a2a")
            self.app.set_status("Frezare: contur ales. Calculati traseul.")
            self.invalidate()
            self.compute(quiet=True)
        self.lift()

    def contour_at(self, x, y):
        """Conturul inchis atins + insulele de pe primul nivel din interiorul lui."""
        try:
            from shapely.geometry import Polygon
            from shapely.validation import make_valid
        except ImportError:
            return "lipseste biblioteca 'shapely' (pip install shapely)"
        app = self.app
        skip = (POCKET_LAYER, "TROCOIDAL")
        filt = lambda o: is_profile_entity(o) and o.dxf.get("layer", "") not in skip
        e = app.pick_entity(x, y, types=("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE"), filt=filt)
        if e is None:
            return "nu e niciun contur langa punctul ales"
        ents = [o for o in app.doc.modelspace() if filt(o)
                and o.dxftype() in ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE")]
        conts = exact_contours(ents)
        mine = [i for i, c in enumerate(conts) if any(o is e for o in c[0])]
        if not mine:
            return "conturul atins nu este inchis (sau are ramificatii) - inchideti-l intai"
        polys = [make_valid(Polygon(c[2])) for c in conts]
        oi = max(mine, key=lambda i: polys[i].area)
        P0 = polys[oi]
        isl = [i for i, P in enumerate(polys) if i != oi and P.area < P0.area
               and P0.contains(P.representative_point()) and P0.buffer(1e-6).contains(P)]
        top = [i for i in isl if not any(j != i and polys[j].area > polys[i].area
                                         and polys[j].contains(polys[i].representative_point()) for j in isl)]
        return conts[oi], [conts[i] for i in top]

    # ---- contur exterior: punct de pornire, semifabricat, zone de restrictie
    def build_ext(self, parent):
        self.start_pt = None
        self.blank_cont = None                       # poligonul semifabricatului ales pe desen
        self.zones = []                              # dreptunghiuri (x1, y1, x2, y2) in coordonatele desenului
        f = ttk.LabelFrame(parent, text="4. Contur exterior: pornire, semifabricat, zone de restrictie", padding=6)
        f.pack(fill="x")
        self.ext_frame = f
        r = ttk.Frame(f)
        r.pack(fill="x")
        b = ttk.Button(r, text="🖱 Punct de intrare pe desen", command=self.pick_start)
        b.pack(side="left")
        Tooltip(b, "Click pe desen in afara piesei: pe fiecare nivel freza coboara exact in acest punct si "
                   "merge de acolo spre contur (cu semifabricat: prin trecerile de degrosare). Punctul trebuie "
                   "sa fie la cel putin raza frezei de piesa. Automat: intrare tangenta la mijlocul laturii celei "
                   "mai lungi.")
        ttk.Button(r, text="Automat", command=self.auto_start).pack(side="left", padx=4)
        self.start_lbl = ttk.Label(r, text="intrare automata", foreground="#555")
        self.start_lbl.pack(side="left", padx=6)
        r = ttk.Frame(f)
        r.pack(fill="x", pady=(6, 0))
        ttk.Label(r, text="Semifabricat:").pack(side="left")
        self.blank_kind = tk.StringVar(value="none")
        for v, t, tip in (("none", "Fara", "Conturul se prelucreaza cu o singura traiectorie (pe fiecare nivel Z)."),
                          ("rect", "Dreptunghi", "Semifabricat dreptunghiular (cotele din desen): apare pe desen la "
                                                 "10 mm in jurul conturului; marginile si colturile se trag cu "
                                                 "mouse-ul. Adaosul dintre semifabricat si contur se curata cu "
                                                 "treceri paralele cu conturul, de la margine spre piesa."),
                          ("cont", "Contur din desen", "Semifabricatul = un contur inchis desenat (click pe el).")):
            rb = ttk.Radiobutton(r, text=t, value=v, variable=self.blank_kind, command=self.on_blank_kind)
            rb.pack(side="left", padx=(6, 0))
            Tooltip(rb, tip)
        r = ttk.Frame(f)
        r.pack(fill="x", pady=(4, 0))
        self.bv = {k: tk.StringVar() for k in ("x1", "y1", "x2", "y2")}
        self.blank_ents = []
        for k, t in (("x1", "X min"), ("y1", "Y min"), ("x2", "X max"), ("y2", "Y max")):
            ttk.Label(r, text=t + ":").pack(side="left", padx=(4, 0))
            e = ttk.Entry(r, textvariable=self.bv[k], width=8)
            e.pack(side="left", padx=2)
            self.blank_ents.append(e)
            self.bv[k].trace_add("write", lambda *a: self.on_bv_change())
        b = ttk.Button(r, text="2 colturi pe desen", command=lambda: self.pick_rect(self.set_blank_rect, "Semifabricat"))
        b.pack(side="left", padx=(8, 0))
        self.blank_ents.append(b)
        self.blank_cont_btn = ttk.Button(r, text="Alege conturul", command=self.pick_blank_cont)
        self.blank_cont_btn.pack(side="left", padx=4)
        self.blank_lbl = ttk.Label(f, text="Cotele sunt cele din desen (nu fata de originea programului).",
                                   foreground="#555")
        self.blank_lbl.pack(fill="x", pady=(2, 0))
        r = ttk.Frame(f)
        r.pack(fill="x", pady=(6, 0))
        ttk.Label(r, text="Zone de restrictie (max 4, ex. prinderi): scula urca la Z retragere; pe desen se trag cu mouse-ul").pack(side="left")
        r = ttk.Frame(f)
        r.pack(fill="x", pady=(2, 0))
        self.zlist = tk.Listbox(r, height=4, width=46, font=("Consolas", 9), exportselection=False)
        self.zlist.pack(side="left")
        bb = ttk.Frame(r)
        bb.pack(side="left", padx=6, anchor="n")
        self.zbtns = [ttk.Button(bb, text="➕ Zona (2 colturi pe desen)", command=self.add_zone),
                      ttk.Button(bb, text="🗑 Sterge zona", command=self.del_zone)]
        for b in self.zbtns:
            b.pack(fill="x", pady=1)
        rz = ttk.Frame(bb)
        rz.pack(fill="x", pady=(4, 0))
        ttk.Label(rz, text="Z retragere:").pack(side="left")
        self.zr_ent = ttk.Entry(rz, textvariable=self.v["zr"], width=8)
        self.zr_ent.pack(side="left", padx=4)
        Tooltip(self.zr_ent, "Cota Z (absoluta) la care scula trece peste zonele de restrictie: peste prinderi, "
                             "cel mult Z siguranta.")
        self.zbtns.append(self.zr_ent)

    def _set_state(self, w, on):
        try:
            w.state(["!disabled"] if on else ["disabled"])
        except Exception:
            try:
                w.configure(state="normal" if on else "disabled")
            except Exception:
                pass
        for ch in w.winfo_children():
            self._set_state(ch, on)

    def on_kind(self):
        self.invalidate()
        self._set_state(self.ext_frame, self.kind.get() == "ext")
        if self.kind.get() == "ext":
            self.on_blank_kind(redraw=False)
        else:
            self.draw_blank_rect()

    def on_blank_kind(self, redraw=True):
        k = self.blank_kind.get()
        for e in self.blank_ents:
            self._set_state(e, k == "rect")
        self._set_state(self.blank_cont_btn, k == "cont")
        for w in self.zbtns + [self.zlist]:
            self._set_state(w, k != "none")
        if k == "rect" and self.sel is not None and (self._rect_auto or self.blank_rect_vals() is None):
            self.default_blank_rect()
        if k == "cont" and self.blank_cont is None:
            self.pick_blank_cont()
        if redraw:
            self.invalidate()
            if self.sel is not None and (k != "cont" or self.blank_cont is not None):
                self.compute(quiet=True)
        self.draw_blank_rect()
        if k == "rect" and self.blank_rect_vals() is not None:
            self.app.set_status("Frezare: semifabricatul dreptunghiular e pe desen - trageti marginile sau "
                                "colturile cu mouse-ul ca sa-l ajustati")

    # ---- semifabricatul dreptunghiular pe desen (ajustabil cu mouse-ul)
    BLANK_MARGIN = 10.0
    _rect_auto = True              # dreptunghiul urmeaza conturul ales pana cand utilizatorul il schimba
    _rect_quiet = False

    def blank_rect_vals(self):
        try:
            x1, y1, x2, y2 = (calc(self.bv[key].get()) for key in ("x1", "y1", "x2", "y2"))
        except Exception:
            return None
        return (x1, y1, x2, y2) if x2 > x1 and y2 > y1 else None

    def set_blank_vals(self, rc, auto=False):
        self._rect_quiet = True
        try:
            for key, val in zip(("x1", "y1", "x2", "y2"), rc):
                self.bv[key].set(ro_num(val))
        finally:
            self._rect_quiet = False
        self._rect_auto = auto
        self.draw_blank_rect()

    def default_blank_rect(self):
        """Implicit: gabaritul conturului ales + 10 mm pe fiecare parte."""
        from shapely.geometry import Polygon
        x1, y1, x2, y2 = Polygon(self.sel[0][2]).bounds
        m = self.BLANK_MARGIN
        self.set_blank_vals((x1 - m, y1 - m, x2 + m, y2 + m), auto=True)

    def on_bv_change(self):
        self.invalidate()
        if not self._rect_quiet:
            self._rect_auto = False
            self.draw_blank_rect()

    def rect_shown(self):
        return (self.kind.get() == "ext" and self.blank_kind.get() == "rect"
                and self.blank_rect_vals() is not None)

    def zones_shown(self):
        return self.kind.get() == "ext" and self.blank_kind.get() != "none" and bool(self.zones)

    def draw_blank_rect(self):
        """Pe desen: dreptunghiul plin al semifabricatului si zonele de restrictie (rosu), cu manerele lor
        (colturi si mijlocul laturilor) - se ajusteaza tragand cu mouse-ul."""
        for a in getattr(self, "_brect_art", []):
            try:
                a.remove()
            except Exception:
                pass
        self._brect_art = []
        ax = self.app.ax
        rects = []
        if self.rect_shown():
            rects.append((self.blank_rect_vals(), "#8fb3d9", 0.25, "#1f4e79", 1e6 - 2))
        if self.zones_shown():
            rects += [(z, "#e03030", 0.18, "#c01818", 1e6 - 1) for z in self.zones]
        for (a, b, c, d), fc, al, ec, zo in rects:
            self._brect_art += ax.fill([a, c, c, a], [b, b, d, d], color=fc, alpha=al, zorder=zo)
            self._brect_art += ax.plot([a, c, c, a, a], [b, b, d, d, b], "-", color=ec, lw=1.6, zorder=zo + 0.5)
            mx, my = (a + c) / 2, (b + d) / 2
            self._brect_art += ax.plot([a, c, c, a, mx, c, mx, a], [b, b, d, d, b, my, d, my], "s", ms=7,
                                       mfc="white", mec=ec, mew=1.4, zorder=1e6 + 3)
        try:
            self.app.canvas.draw_idle()
        except Exception:
            pass

    def _rect_of(self, t):
        return self.blank_rect_vals() if t == "blank" else self.zones[t]

    def rect_hit(self, px, py, tol=7.0):
        """Ce se apuca cu mouse-ul in (px, py) pixeli: dict(t = 'blank' sau indicele zonei, hx 'x1'/'x2'/None,
        hy 'y1'/'y2'/None, move = zona intreaga, p0 = punctul apucat, rc0 = dreptunghiul initial) sau None.
        Intai zonele (sunt deasupra), apoi marginea semifabricatului."""
        if not self.winfo_exists():
            return None
        targets = []
        if self.zones_shown():
            targets += list(range(len(self.zones) - 1, -1, -1))
        if self.rect_shown():
            targets.append("blank")
        tr = self.app.ax.transData
        for t in targets:
            a, b, c, d = self._rect_of(t)
            (X1, Y1), (X2, Y2) = tr.transform([(a, b), (c, d)])
            X1, X2 = min(X1, X2), max(X1, X2)
            Y1, Y2 = min(Y1, Y2), max(Y1, Y2)
            inx = X1 - tol <= px <= X2 + tol
            iny = Y1 - tol <= py <= Y2 + tol
            hx = ("x1" if abs(px - X1) <= tol else "x2" if abs(px - X2) <= tol else None) if iny else None
            hy = ("y1" if abs(py - Y1) <= tol else "y2" if abs(py - Y2) <= tol else None) if inx else None
            move = t != "blank" and not (hx or hy) and X1 < px < X2 and Y1 < py < Y2
            if hx or hy or move:
                p0 = tuple(round(float(v), 1) for v in tr.inverted().transform((px, py)))
                return dict(t=t, hx=hx, hy=hy, move=move, p0=p0, rc0=(a, b, c, d))
        return None

    def rect_drag(self, h, x, y):
        """Muta latura / coltul apucat in (x, y) sau zona intreaga; dreptunghiul ramane de cel putin 1 mm."""
        a, b, c, d = h["rc0"] if h["move"] else self._rect_of(h["t"])
        if h["move"]:
            dx, dy = round(x - h["p0"][0], 1), round(y - h["p0"][1], 1)      # pas 0,1 mm: cote rotunde
            rc = [a + dx, b + dy, c + dx, d + dy]
        else:
            rc = [a, b, c, d]
            if h["hx"] == "x1":
                rc[0] = min(x, rc[2] - 1.0)
            elif h["hx"] == "x2":
                rc[2] = max(x, rc[0] + 1.0)
            if h["hy"] == "y1":
                rc[1] = min(y, rc[3] - 1.0)
            elif h["hy"] == "y2":
                rc[3] = max(y, rc[1] + 1.0)
        if h["t"] == "blank":
            self.set_blank_vals(rc)
            what = "Semifabricat"
        else:
            self.zones[h["t"]] = tuple(round(float(v), 6) for v in rc)
            self.fill_zones()
            self.zlist.selection_clear(0, "end")
            self.zlist.selection_set(h["t"])
            self.draw_blank_rect()
            what = f"Zona {h['t'] + 1}"
        self.invalidate()
        self.app.set_status(f"{what}: X {fmt_num(rc[0], 3)} .. {fmt_num(rc[2], 3)}   "
                            f"Y {fmt_num(rc[1], 3)} .. {fmt_num(rc[3], 3)}   "
                            f"({fmt_num(rc[2] - rc[0], 3)} x {fmt_num(rc[3] - rc[1], 3)})")

    def rect_drop(self):
        if self.sel is not None:
            self.compute(quiet=True)

    def _mark(self, cb):
        cb._mill = True
        return cb

    def pick_start(self):
        self.app.set_status("Frezare: click pe punctul in care coboara freza (in afara piesei; agatare activa)")
        self.app.pick_origin_cb = self._mark(lambda x, y: self.set_start((x, y)))
        self.app.focus_set()

    def set_start(self, p):
        self.start_pt = p
        self.start_lbl.configure(text="intrare automata" if p is None else
                                 f"intrare X={fmt_num(p[0], 3)} Y={fmt_num(p[1], 3)} (desen)")
        self.invalidate()
        if p is not None and self.sel is not None:
            self.compute(quiet=True)
        self.lift()

    def auto_start(self):
        self.set_start(None)

    def pick_rect(self, done, what):
        """Doua click-uri pe desen = colturile unui dreptunghi."""
        def c1(x, y):
            def c2(x2, y2):
                done((min(x, x2), min(y, y2), max(x, x2), max(y, y2)))
                self.lift()
            self.app.pick_origin_cb = self._mark(c2)
            self.app.set_status(f"{what}: al doilea colt")
        self.app.pick_origin_cb = self._mark(c1)
        self.app.set_status(f"{what}: primul colt (agatare activa)")
        self.app.focus_set()

    def set_blank_rect(self, rc):
        self.set_blank_vals(rc)
        self.invalidate()
        if self.sel is not None:
            self.compute(quiet=True)

    def pick_blank_cont(self):
        def done(x, y):
            r = self.contour_at(x, y)
            if isinstance(r, str):
                self.blank_lbl.configure(text="Semifabricat: " + r, foreground="#b00")
            else:
                from shapely.geometry import Polygon
                self.blank_cont = Polygon(r[0][2]).buffer(0)
                self.blank_lbl.configure(text=f"Semifabricat: conturul ales ({len(r[0][0])} elemente).",
                                         foreground="#2a7a2a")
                self.invalidate()
                if self.sel is not None:
                    self.compute(quiet=True)
            self.lift()
        self.app.pick_origin_cb = self._mark(done)
        self.app.set_status("Frezare: click pe conturul semifabricatului")
        self.app.focus_set()

    def add_zone(self):
        if len(self.zones) >= 4:
            messagebox.showinfo("Frezare", "Se pot defini cel mult 4 zone de restrictie.", parent=self)
            return
        self.pick_rect(self.set_zone, f"Zona de restrictie {len(self.zones) + 1}")

    def set_zone(self, rc):
        if len(self.zones) >= 4:
            return
        self.zones.append(tuple(rc))
        self.fill_zones()
        self.invalidate()
        self.draw_blank_rect()
        if self.sel is not None:
            self.compute(quiet=True)

    def del_zone(self):
        s = self.zlist.curselection()
        if not s:
            return
        del self.zones[s[0]]
        self.fill_zones()
        self.invalidate()
        self.draw_blank_rect()

    def fill_zones(self):
        self.zlist.delete(0, "end")
        for k, (a, b, c, d) in enumerate(self.zones, 1):
            self.zlist.insert("end", f"{k}: X {fmt_num(a, 2)}..{fmt_num(c, 2)}  Y {fmt_num(b, 2)}..{fmt_num(d, 2)}")

    def get_blank(self):
        """Semifabricatul (poligon shapely) sau None; ValueError cu mesaj."""
        if self.kind.get() != "ext":
            return None
        k = self.blank_kind.get()
        if k == "none":
            return None
        if k == "cont":
            if self.blank_cont is None:
                raise ValueError("Alegeti conturul semifabricatului pe desen.")
            return self.blank_cont
        from shapely.geometry import box
        try:
            x1, y1, x2, y2 = (calc(self.bv[key].get()) for key in ("x1", "y1", "x2", "y2"))
        except Exception:
            raise ValueError("Semifabricat: completati X min, Y min, X max, Y max.")
        if x2 - x1 <= 0 or y2 - y1 <= 0:
            raise ValueError("Semifabricat: X max / Y max trebuie sa fie mai mari decat X min / Y min.")
        return box(x1, y1, x2, y2)

    # ---- scula
    def recalc(self, quiet=False):
        try:
            D = calc(self.v["D"].get())
            z = int(calc(self.v["z"].get()))
            smax = calc(self.app.post_tab.v["smax"].get())
        except Exception:
            self.cinfo.configure(text="")
            if not quiet:
                messagebox.showerror("Frezare", "Completati Ø frezei si numarul de dinti.", parent=self)
            return
        if D <= 0:
            return
        c = mill_cut_data(self.tool.get(), self.mat.get(), D, z, smax)
        for k in ("S", "F", "FA"):
            self.v[k].set(str(c[k]))
        self.cinfo.configure(text=f"{c['text']}  ->  S{c['S']}  F{c['F']}  FA{c['FA']}")

    def num(self, key, name, pos=True, zero_ok=False, empty=None):
        t = self.v[key].get().strip()
        if not t and empty is not None:
            return empty
        try:
            x = calc(t)
        except Exception:
            raise ValueError(f"{name}: valoare gresita „{t}”")
        if pos and (x < 0 or (x == 0 and not zero_ok)):
            raise ValueError(f"{name} trebuie sa fie mai mare ca 0.")
        return x

    # ---- traseu
    def invalidate(self):
        self.plan = None
        self.clear_preview()

    def compute(self, quiet=False):
        """Calculeaza traseele (fara Z) pentru conturul ales si parametrii actuali; le arata pe desen."""
        self.clear_preview()
        self.plan = None
        try:
            if self.sel is None:
                raise ValueError("Alegeti intai conturul pe desen.")
            D = self.num("D", "Ø freza")
            stock = self.num("stock", "Adaosul", zero_ok=True)
            hs = self.num("hs", "Pasul lateral")
            lead = self.num("lead", "Raza intrarii", empty=-1.0)
            blank = self.get_blank()
        except ValueError as ex:
            if not quiet:
                messagebox.showerror("Frezare", str(ex), parent=self)
            return None
        kind = self.kind.get()
        (_ents, segs, _ring), islands = self.sel
        contours = [(segs, "outer")] + ([(s, "island") for _e, s, _r in islands] if kind != "ext" else [])
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            ext = kind == "ext"
            plan = mill_plan(kind, contours, D, stock, min(hs, 100.0) / 100.0 * D,
                             None if lead < 0 else lead, start=self.start_pt if ext else None,
                             blank=blank, zones=self.zones if ext and blank is not None else ())
        except Exception as ex:                       # geometrie neasteptata: mesaj, nu cadere
            plan = f"eroare la calcul: {ex}"
        finally:
            self.config(cursor="")
        if isinstance(plan, str):
            self.info.configure(text="NU SE POATE: " + plan, foreground="#b00")
            return None
        self.plan = dict(plan, kind=kind, D=D, stock=stock)
        self.draw_preview()
        self.info.configure(text=self.describe(), foreground="black")
        return self.plan

    def describe(self):
        p, r = self.plan, self.plan["D"] / 2
        try:
            lv = len(mill_levels(0.0, self.num("depth", "Adancimea"), self.num("vs", "Pasul in Z")))
        except ValueError:
            lv = 0
        t = [f"{MILL_KIND[p['kind']]}: traseul centrului frezei Ø{ro_num(p['D'])}, in sensul avansului "
             f"(frezare concordanta, M03): " + ("sens orar in jurul piesei." if p["kind"] == "ext" else
                                               "sens trigonometric pe peretele interior, orar in jurul insulelor.")]
        t.append(f"Colturi concave: raza minima = raza frezei R{ro_num(r)}; colturi convexe: ocolite pe arc R{ro_num(r)} "
                 "(coltul piesei ramane ascutit). Fara G41 / G42.")
        if p["rough"]:
            rp = p["rough"]
            t.append(f"Golire: {len(rp['paths'])} drum(uri), pas lateral {ro_num(rp['step_used'])} mm, "
                     + (f"intrare pe elice G23 R{ro_num(rp['helix'][1])}." if rp["helix"]
                        else "coborare verticala (nu incape elicea)."))
        if p.get("rings") is not None:
            t.append(f"Semifabricat: {len(p['rings'])} treceri de degrosare paralele cu conturul, numai in limitele "
                     "semifabricatului, de la margine spre piesa" + (f" (adaos de finisare {ro_num(p['stock'])}; finisarea la sfarsit)" if p["stock"] > 1e-9
                                else " (conturul pe fiecare nivel, dupa degrosare)") + ".")
            if p.get("steps") is not None:
                t.append(f"Ordinea trecerilor: cat mai mult pe aceeasi parte; legaturile se fac la adancime prin zona "
                         f"deja golita (inapoi pe trecerea facuta + pas lateral). Retrageri pe nivel: {p.get('lifts', 0)}.")
            if p["zones"]:
                t.append(f"{len(p['zones'])} zone de restrictie: in ele scula urca la Z retragere si coboara dupa "
                         "(materialul de sub prinderi ramane).")
        elif p["kind"] == "ext":
            t.append("Fara semifabricat: o singura traiectorie pe contur.")
        if p["kind"] == "ext" and p.get("S") is not None:
            t.append(f"Intrare: freza coboara in X={fmt_num(p['S'][0], 3)} Y={fmt_num(p['S'][1], 3)} (cercul verde) "
                     "pe fiecare nivel si merge de acolo spre contur.")
        nf = sum(1 for ps in p["passes"] if not ps.get("rough"))
        t.append(f"Treceri pe contur: {len(p['passes'])} ({nf} de finisare)" + (f", {lv} niveluri in Z." if lv else "."))
        t += sorted(set(p["warn"]))
        return "\n".join(t)

    def clear_preview(self):
        for a in self._art:
            try:
                a.remove()
            except Exception:
                pass
        self._art = []
        try:
            self.app.canvas.draw_idle()
        except Exception:
            pass

    def draw_preview(self):
        ax = self.app.ax
        p = self.plan
        if p["rough"]:
            for pts in p["rough"]["paths"]:
                self._art += ax.plot([q[0] for q in pts], [q[1] for q in pts], "-", color="#7aa6d6", lw=0.8,
                                     zorder=1e6)
        for rg in p.get("rings") or []:
            q = mill_sample(rg, 0.3)
            self._art += ax.plot([a[0] for a in q], [a[1] for a in q], "-", color="#7aa6d6", lw=0.8, zorder=1e6)
        if p.get("rings") is not None and self.blank_kind.get() != "rect":   # dreptunghiul: draw_blank_rect
            try:
                bl = self.get_blank()
                for ring in [bl.exterior] + list(bl.interiors):
                    xs, ys = ring.xy
                    self._art += ax.plot(list(xs), list(ys), "--", color="#777", lw=1.0, zorder=1e6)
            except Exception:
                pass
        if p.get("S") is not None:                              # punctul de intrare (coborare)
            self._art += ax.plot([p["S"][0]], [p["S"][1]], "o", mfc="none", mec="#2a9a2a", ms=12, mew=2,
                                 zorder=1e6 + 2)
            self._art += ax.plot([p["S"][0]], [p["S"][1]], "+", color="#2a9a2a", ms=12, mew=2, zorder=1e6 + 2)
        for ps in p["passes"]:
            ls = [x for x in (ps["li"], ps["lo"]) if x]
            for el, col, lw in ((ps["path"], "#e06000" if not ps.get("rough") else "#d0a000", 1.6), (ls, "#2a9a2a", 1.2)):
                if el:
                    q = mill_sample(el, 0.2)
                    self._art += ax.plot([a[0] for a in q], [a[1] for a in q], "-", color=col, lw=lw, zorder=1e6 + 1)
            g = ps["path"][0]                                   # sageata = sensul de mers
            t = seg_dir(g, False)
            L = max(1.0, 0.6 * p["D"])
            self._art.append(ax.annotate("", xy=(g["s"][0] + t[0] * L, g["s"][1] + t[1] * L), xytext=g["s"],
                                         arrowprops=dict(arrowstyle="-|>", color="#e06000", lw=1.6), zorder=1e6 + 2))
        self.app.canvas.draw_idle()

    # ---- operatia
    def make_op(self):
        if self.plan is None and self.compute() is None:
            raise ValueError("Traseul nu s-a putut calcula (vezi mesajul din fereastra).")
        try:
            T = int(self.v["T"].get().strip())
            assert T >= 0
        except Exception:
            raise ValueError("Numarul sculei T trebuie sa fie un numar intreg (ex. 1).")
        depth = self.num("depth", "Adancimea")
        vs = self.num("vs", "Pasul in Z")
        zs = self.num("zs", "Z siguranta", pos=False)
        ra = self.num("ra", "R apropiere", zero_ok=True)
        ramp = self.num("ramp", "Unghiul elicei", zero_ok=True)
        S = int(round(self.num("S", "Turatia S")))
        F = int(round(self.num("F", "Avansul F")))
        FA = int(round(self.num("FA", "Avansul FA")))
        z = int(self.num("z", "Numarul de dinti"))
        z0 = self.app.post_tab.z0()
        if zs <= z0 + ra:
            raise ValueError(f"Z siguranta ({fmt_num(zs, 3)}) trebuie sa fie deasupra lui Z0 + R ({fmt_num(z0 + ra, 3)}).")
        p = self.plan
        zr = zs
        if p.get("zones"):
            zr = self.num("zr", "Z retragere", pos=False)
            if not z0 + ra < zr <= zs:
                raise ValueError(f"Z retragere ({fmt_num(zr, 3)}) trebuie sa fie peste Z0 + R ({fmt_num(z0 + ra, 3)}) "
                                 f"si cel mult Z siguranta ({fmt_num(zs, 3)}).")
        plan = dict(p)
        if p["rough"] is not None and ramp <= 0:
            plan["rough"] = dict(p["rough"], helix=None)
        return dict(kind=p["kind"], tool=self.tool.get(), mat=self.mat.get(), T=T, D=p["D"], z=z, depth=depth,
                    vs=vs, zs=zs, zr=zr, ra=ra, ramp=ramp, S=S, F=F, FA=FA, plan=plan, stock_r=p["stock"],
                    o=tuple(self.o), origin=self.origin_text(), doc_id=id(self.app.doc),
                    piece=self.app.post_tab.piece())

    def apply(self):
        try:
            op = self.make_op()
        except ValueError as ex:
            messagebox.showerror("Frezare", str(ex), parent=self)
            return None
        app = self.app
        app.post_ops.append(op)
        app.post_tab.refresh()
        k = len(app.post_ops)
        txt = (f"Operatia {k} adaugata: {MILL_KIND[op['kind']]}, T{op['T']} Ø{ro_num(op['D'])} {op['tool']}, "
               f"adancime {ro_num(op['depth'])}.")
        self.msg.configure(text=txt)
        app.set_status(txt + " Programul e in tab-ul Postprocesor (stanga).")
        return op

    def close(self):
        self.clear_preview()
        for a in getattr(self, "_orig_art", []) + getattr(self, "_brect_art", []):
            try:
                a.remove()
            except Exception:
                pass
        cb = self.app.pick_origin_cb
        if cb in (self.picked_at, self.set_picked) or getattr(cb, "_mill", False):
            self.app.pick_origin_cb = None
        self.app.mill_dialog = None
        self.destroy()


class PostTab(ttk.Frame):
    """Tab-ul Postprocesor (in stanga, langa Baza desene): setarile programului, lista operatiilor si
    programul generat pentru Fidia (centru vertical)."""

    def __init__(self, parent, app):
        super().__init__(parent, padding=4)
        self.app = app
        ttk.Label(self, text="Fidia - centru vertical   (plan G17 Q1, cicluri fixe G80-G86)",
                  font=("Segoe UI", 10, "bold"), foreground="#1f4e79").pack(anchor="w")
        sf = ttk.LabelFrame(self, text="Setari program", padding=4)
        sf.pack(fill="x", pady=(4, 0))
        self.v = {k: tk.StringVar(value=val) for k, val in
                  (("name", ""), ("z0", "0"), ("zs", "25"), ("zend", "100"), ("smax", "8000"))}
        self.mat = tk.StringVar(value=PIECE_MATERIALS[0])
        self.coolant, self.comments = tk.BooleanVar(value=True), tk.BooleanVar(value=True)
        self.incr, self.nnum = tk.BooleanVar(value=False), tk.BooleanVar(value=True)
        self.ij_incr = tk.BooleanVar(value=False)
        ttk.Label(sf, text="Nume program:").grid(row=0, column=0, sticky="w")
        e = ttk.Entry(sf, textvariable=self.v["name"], width=16)
        e.grid(row=0, column=1, sticky="w", padx=3)
        Tooltip(e, "Gol = codul desenului din baza (sau numele fisierului).")
        ttk.Label(sf, text="Material:").grid(row=0, column=2, sticky="e")
        ttk.Combobox(sf, textvariable=self.mat, values=PIECE_MATERIALS, state="readonly", width=20).grid(
            row=0, column=3, columnspan=3, sticky="w", padx=3)
        for k, (key, lbl, tip) in enumerate((
                ("z0", "Z0 piesa:", "Cota Z a suprafetei piesei (de obicei 0)."),
                ("zs", "Z ciclu:", "Z de pornire / retragere intre gauri (valoarea implicita pentru operatii noi)."),
                ("zend", "Z final:", "Z de siguranta la inceput, la schimbarea sculei si la sfarsit."),
                ("smax", "S max:", "Turatia maxima a axului; turatiile calculate nu o depasesc."))):
            ttk.Label(sf, text=lbl).grid(row=1, column=2 * k, sticky="w" if k == 0 else "e", pady=2)
            en = ttk.Entry(sf, textvariable=self.v[key], width=7)
            en.grid(row=1, column=2 * k + 1, sticky="w", padx=3)
            Tooltip(en, tip)
        cf = ttk.Frame(sf)
        cf.grid(row=2, column=0, columnspan=8, sticky="w")
        for txt, var, tip in (("Racire M08", self.coolant, "M08 dupa pornirea axului; dupa G80 urmeaza M09 (opreste racirea) si M05 (opreste axul)."),
                              ("Comentarii ( )", self.comments, "Comentarii intre paranteze. Atentie: daca parametrul "
                               "SWCNC1 ( este ON, fiecare comentariu opreste programul pana la START."),
                              ("Numerotare N", self.nnum, "Blocuri numerotate N10, N20, ..."),
                              ("R/E incrementale", self.incr, "Bifati doar daca masina are CLFINCR = ON (R = distanta "
                               "de la Z ciclu, E = adancimea de la R). Implicit (OF) R si E sunt cote absolute."),
                              ("I J incrementale", self.ij_incr, "Frezare (G02 / G03 / G23): bifati doar daca masina are "
                               "SWCNC1 IC = ON (centrul I J fata de inceputul arcului). Implicit (OF) I J sunt "
                               "cotele absolute ale centrului.")):
            c = ttk.Checkbutton(cf, text=txt, variable=var)
            c.pack(side="left", padx=(0, 8))
            Tooltip(c, tip)

        of = ttk.LabelFrame(self, text="Operatii", padding=4)
        of.pack(fill="x", pady=(4, 0))
        bb = ttk.Frame(of)
        bb.pack(fill="x")
        b = ttk.Button(bb, text="⌀ Gaurire G8x…", command=app.open_drill, style="ToolBold.TButton")
        b.pack(side="left")
        Tooltip(b, HELP.get("drill", ""))
        b = ttk.Button(bb, text="▭ Frezare contur / pocket…", command=app.open_mill, style="ToolBold.TButton")
        b.pack(side="left", padx=(4, 0))
        Tooltip(b, HELP.get("mill", ""))
        tf = ttk.Frame(of)
        tf.pack(fill="x", pady=(4, 0))
        cols = (("k", "Nr.", 34), ("c", "Ciclu", 52), ("t", "Scula", 150), ("p", "Gauri", 110), ("s", "S", 52),
                ("f", "F", 48))
        self.ops = ttk.Treeview(tf, columns=[c[0] for c in cols], show="headings", height=5, selectmode="browse")
        for c, t, w in cols:
            self.ops.heading(c, text=t)
            self.ops.column(c, width=w, anchor="center" if c in ("k", "c") else "w", stretch=c == "t")
        ys = ttk.Scrollbar(tf, orient="vertical", command=self.ops.yview)
        self.ops.configure(yscrollcommand=ys.set)
        self.ops.pack(side="left", fill="x", expand=True)
        ys.pack(side="right", fill="y")
        bb = ttk.Frame(of)
        bb.pack(fill="x", pady=(4, 0))
        for t_, c_ in (("▲ Sus", lambda: self.move(-1)), ("▼ Jos", lambda: self.move(1)),
                       ("🗑 Sterge", self.delete), ("Program nou", self.clear)):
            ttk.Button(bb, text=t_, command=c_).pack(side="left", padx=(0, 3))

        pf = ttk.LabelFrame(self, text="Program generat", padding=4)
        pf.pack(fill="both", expand=True, pady=(4, 0))
        tf = ttk.Frame(pf)
        tf.pack(fill="both", expand=True)
        self.text = tk.Text(tf, font=("Consolas", 9), wrap="none", height=10, background="#fbfcfe")
        ys = ttk.Scrollbar(tf, orient="vertical", command=self.text.yview)
        xs = ttk.Scrollbar(tf, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        ys.pack(side="right", fill="y")
        xs.pack(side="bottom", fill="x")
        self.text.pack(side="left", fill="both", expand=True)
        bb = ttk.Frame(pf)
        bb.pack(fill="x", pady=(4, 0))
        ttk.Button(bb, text="💾 Salveaza programul…", command=self.save).pack(side="left")
        ttk.Button(bb, text="📋 Copiaza", command=self.copy).pack(side="left", padx=4)
        self.lines = []
        for var in list(self.v.values()) + [self.coolant, self.comments, self.incr, self.nnum, self.ij_incr]:
            var.trace_add("write", lambda *a: self.refresh_program())
        self.refresh()

    # ---- setari
    def z0(self):
        try:
            return calc(self.v["z0"].get())
        except Exception:
            return 0.0

    def piece(self):
        app = self.app
        try:
            if app.current_id:
                r = app.db.get(app.current_id)
                return r["cod"], f"{r['cod']} - {r['denumire']}"
        except Exception:
            pass
        if app.doc_path:
            n = os.path.splitext(os.path.basename(app.doc_path))[0]
            return n, n
        return "", ""

    def settings(self):
        out = {}
        for k, name in (("z0", "Z0 piesa"), ("zend", "Z final"), ("smax", "S max")):
            try:
                out[k] = calc(self.v[k].get())
            except Exception:
                raise ValueError(f"{name}: valoare gresita „{self.v[k].get()}”")
        pieces = [op["piece"] for op in self.app.post_ops if op.get("piece") and op["piece"][0]]
        code, piece = pieces[0] if pieces else self.piece()
        if len({p[0] for p in pieces}) > 1:
            piece += " - ATENTIE: OPERATII DIN DESENE DIFERITE"
        origins = {op.get("origin") for op in self.app.post_ops}
        out.update(name=self.v["name"].get().strip() or code or "PROGRAM", piece=piece,
                   origin=" / ".join(sorted(o for o in origins if o)) + (" - ATENTIE: ORIGINI DIFERITE"
                                                                       if len(origins) > 1 else ""),
                   coolant=self.coolant.get(), comments=self.comments.get(), incr=self.incr.get(),
                   nnum=self.nnum.get(), ij_incr=self.ij_incr.get())
        zs_low = [k for k, op in enumerate(self.app.post_ops, 1) if op["zs"] > out["zend"]]
        if zs_low:
            raise ValueError(f"Z final ({fmt_num(out['zend'], 3)}) e sub Z ciclu la operatiile {fmt_positions(zs_low)}.")
        return out

    # ---- operatii
    def refresh(self):
        self.ops.delete(*self.ops.get_children())
        for k, op in enumerate(self.app.post_ops, 1):
            if op.get("kind") in MILL_KIND:
                self.ops.insert("", "end", iid=str(k), values=(
                    k, MILL_SHORT[op["kind"]], f"T{op['T']} Ø{ro_num(op['D'])} {op['tool']}",
                    f"adanc. {ro_num(op['depth'])}", op["S"], op["F"]))
                continue
            th = f" {op['thr']}" if op["cycle"] == "G84" else ""
            self.ops.insert("", "end", iid=str(k), values=(
                k, op["cycle"], f"T{op['T']} Ø{ro_num(op['D'])}{th} {op['tool']}",
                f"{len(op['pts'])}: {fmt_positions(p[0] for p in op['pts'])}", op["S"], op["F"]))
        self.refresh_program()

    def refresh_program(self):
        if not self.app.post_ops:
            self.lines = []
            txt = "(Niciun program inca.)\n\nApasati Gaurire G8x, bifati pozitiile din tabelul de gauri,\n" \
                  "alegeti ciclul si scula, apoi Adauga operatia in program.\n\nSau Frezare contur / pocket: " \
                  "alegeti conturul pe desen,\nfreza si adancimea, apoi Adauga operatia in program."
        else:
            try:
                self.lines = fidia_program(self.app.post_ops, self.settings())
                txt = "\n".join(self.lines)
            except ValueError as ex:
                self.lines = []
                txt = f"(Setari gresite: {ex})"
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", txt)
        self.text.configure(state="disabled")

    def _sel(self):
        s = self.ops.selection()
        return int(s[0]) - 1 if s else None

    def move(self, d):
        i = self._sel()
        ops = self.app.post_ops
        if i is None or not 0 <= i + d < len(ops):
            return
        ops[i], ops[i + d] = ops[i + d], ops[i]
        self.refresh()
        self.ops.selection_set(str(i + d + 1))

    def delete(self):
        i = self._sel()
        if i is None:
            return
        del self.app.post_ops[i]
        self.refresh()
        self._sync_dialog()

    def clear(self):
        if self.app.post_ops and not messagebox.askyesno("Postprocesor", "Stergeti toate operatiile (program nou)?"):
            return
        self.app.post_ops.clear()
        self.refresh()
        self._sync_dialog()

    def _sync_dialog(self):
        d = self.app.drill_dialog
        if d is not None and d.winfo_exists():
            d.fill_tree()

    # ---- fisier
    def save(self):
        if not self.lines:
            messagebox.showinfo("Postprocesor", "Nu exista inca un program (adaugati operatii).")
            return
        name = safe_name(self.settings()["name"])
        p = filedialog.asksaveasfilename(title="Salveaza programul CNC", initialdir=OUT, initialfile=f"{name}.nc",
                                         defaultextension=".nc",
                                         filetypes=[("Program CNC", "*.nc *.iso *.txt"), ("Toate fisierele", "*.*")])
        if not p:
            return
        try:
            with open(p, "w", encoding="ascii", errors="replace", newline="\r\n") as f:
                f.write("\n".join(self.lines) + "\n")
        except OSError as ex:
            messagebox.showerror("Postprocesor", f"Nu pot scrie fisierul:\n{p}\n\n{ex}")
            return
        self.app.set_status(f"Program salvat: {p} ({len(self.lines)} linii)")

    def copy(self):
        if self.lines:
            self.app.clipboard_clear()
            self.app.clipboard_append("\r\n".join(self.lines) + "\r\n")
            self.app.set_status(f"Programul ({len(self.lines)} linii) a fost copiat in clipboard.")


class GearDialog(tk.Toplevel):
    """Macro: profil de roata dintata cilindrica cu dinti drepti (evolventa), centrul in origine."""
    FIELDS = [("Modul m [mm]", "m", "2"), ("Numar dinti z", "z", "20"),
              ("Unghi de presiune α [°]", "alpha", "20"), ("Deplasare profil x", "x", "0"),
              ("Coef. inaltime cap ha*", "ha", "1"), ("Coef. inaltime picior hf*", "hf", "1,25"),
              ("Coef. raza racordare picior ρf*", "rho", "0,38"), ("Puncte pe flanc", "npts", "100"),
              ("Rotire [°] (0 = dinte pe axa X)", "rot", "0"),
              ("Diametru alezaj (0 = fara)", "bore", "0"), ("Latime canal pana b (0 = fara)", "kb", "0"),
              ("Canal pana t2 (adancime in butuc)", "kt", "0")]

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Roata dintata – profil evolventic")
        self.transient(app)
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=10)
        frm.pack(fill="both", expand=True)
        self.v = {}
        for i, (lbl, key, val) in enumerate(self.FIELDS):
            ttk.Label(frm, text=lbl + ":").grid(row=i, column=0, sticky="w", pady=2)
            var = tk.StringVar(value=val)
            e = ttk.Entry(frm, textvariable=var, width=14)
            e.grid(row=i, column=1, padx=4, pady=2)
            e.bind("<Return>", lambda ev: self.generate())
            var.trace_add("write", lambda *a: self.update_info())
            self.v[key] = var
        n = len(self.FIELDS)
        self.circ = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm, text="Cerc de divizare + axe (strat CONSTRUCTIE)", variable=self.circ).grid(
            row=n, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.table = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm, text="Tabel cu datele rotii in dreapta desenului", variable=self.table).grid(
            row=n + 1, column=0, columnspan=2, sticky="w")
        inf = ttk.Frame(frm)
        inf.grid(row=0, column=2, rowspan=n + 2, sticky="nsew", padx=(14, 0))
        self.info = tk.Text(inf, width=78, height=30, font=("Consolas", 9), relief="solid", bd=1,
                            wrap="word", padx=8, pady=6, background="#fbfcfe")
        sb = ttk.Scrollbar(inf, orient="vertical", command=self.info.yview)
        self.info.configure(yscrollcommand=sb.set)
        self.info.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.info.tag_configure("h", font=("Segoe UI", 10, "bold"), foreground="#1f4e79", spacing1=6, spacing3=2)
        self.info.tag_configure("v", foreground="#000", font=("Consolas", 9, "bold"))
        self.info.tag_configure("n", foreground="#555")
        self.info.tag_configure("w", foreground="#b00", font=("Segoe UI", 9, "bold"))
        n += 1
        b = ttk.Frame(frm)
        b.grid(row=n + 1, column=0, columnspan=3, sticky="we", pady=(10, 0))
        ttk.Button(b, text="Genereaza in desen", command=self.generate).pack(side="left")
        ttk.Button(b, text="Inchide", command=self.destroy).pack(side="right")
        self.update_info()

    def params(self):
        p = {}
        for lbl, key, _ in self.FIELDS:
            s = self.v[key].get().strip()
            try:
                p[key] = calc(s) if s else 0.0
            except ValueError as ex:
                raise ValueError(f"„{lbl}”: {ex}")
        if abs(p["z"] - round(p["z"])) > 1e-9:
            raise ValueError("numarul de dinti trebuie intreg")
        p["z"], p["npts"] = int(round(p["z"])), int(round(p["npts"]))
        if not 5 <= p["npts"] <= 1000:
            raise ValueError("puncte pe flanc: intre 5 si 1000")
        return p

    def update_info(self):
        T = self.info
        T.configure(state="normal")
        T.delete("1.0", "end")
        put = lambda s, tag=None: T.insert("end", s, tag)
        try:
            p = self.params()
            if p["m"] <= 0 or p["z"] < 3:
                raise ValueError("m > 0 si z ≥ 3")
            m, z, al, x, ha, hf = p["m"], p["z"], p["alpha"], p["x"], p["ha"], p["hf"]
            g = gear_data(m, z, al, x, ha, hf)
            f = lambda v: f"{v:.6f}".replace(".", ",")
            dev = flank_deviation(m, z, al, x, ha, hf, p["npts"])
            ar = math.radians(al)

            def row(sym, formula, val, expl):
                put(f"{sym:<4}= {formula:<34}", None)
                put(f"= {val:>14}", "v")
                put(f"\n      {expl}\n", "n")
            put("DATE CALCULATE\n", "h")
            row("d", f"m·z = {m:g}·{z}", f(g["d"]),
                "diametrul de divizare – cercul pe care rostogoleste cremaliera de referinta")
            row("da", f"d + 2·m·(ha*+x)", f(g["da"]), "diametrul de cap (exterior) – varful dintilor")
            row("df", f"d − 2·m·(hf*−x)", f(g["df"]), "diametrul de picior – fundul golurilor dintre dinti")
            row("db", f"d·cos α = d·cos {al:g}°", f(g["db"]),
                "diametrul cercului de baza – de aici porneste evolventa (flancul activ)")
            row("h", "(da − df)/2 = m·(ha*+hf*)", f((g["da"] - g["df"]) / 2), "inaltimea dintelui")
            row("p", "π·m", f(g["p"]), "pasul – distanta dintre doi dinti masurata pe cercul de divizare")
            row("s", "m·(π/2 + 2·x·tg α)", f(g["s"]), "grosimea dintelui (pe arc) pe cercul de divizare")
            row("ρf", f"ρf*·m = {p['rho']:g}·{m:g}", f(p["rho"] * m),
                "raza de racordare de la piciorul dintelui (concentrator de tensiuni)")
            row(f"W{g['k']}", f"m·cos α·[π(k−0,5)+z·inv α]+2xm·sin α", f(g["Wk"]),
                f"cota peste k={g['k']} dinti – se masoara cu micrometrul cu talere (control la executie)")
            row("inv α", "tg α − α", f"{inv_fn(ar):.8f}".replace(".", ","), "functia evolventa a unghiului de presiune")
            row("z min", "2·(ha* − x)/sin²α", f"{g['zmin']:.2f}".replace(".", ","),
                "sub acest numar de dinti apare subtaierea la danturare (x pozitiv o evita)")
            row("abat.", f"coarda–evolventa, {p['npts']} puncte", f"{dev:.7f}".replace(".", ","),
                "abaterea maxima a poliliniei fata de evolventa teoretica [mm] (mai multe puncte = mai mic)")
            try:
                _, warn = gear_profile(m, z, al, x, ha, hf, p["rho"], 5)
                for w in warn:
                    put(f"\n⚠ {w}\n", "w")
            except ValueError as ex:
                put(f"\n✖ {ex}\n", "w")
            put("\nSEMNIFICATIA PARAMETRILOR\n", "h")
            for s in (
                "m – modulul [mm]: marimea dintelui; standardizat (0,5 · 1 · 1,25 · 1,5 · 2 · 2,5 · 3 · 4 · 5 · 6 · 8 · 10 …).",
                "z – numarul de dinti: impreuna cu m da diametrul de divizare d = m·z.",
                "α – unghiul de presiune al cremalierei de referinta; standard 20° (ISO 53).",
                "x – coeficientul deplasarii de profil: x > 0 departeaza scula → dinte mai gros la baza, "
                "evita subtaierea, dar varful devine mai subtire; x < 0 invers.",
                "ha* – coeficientul inaltimii capului (standard 1): capul dintelui = ha*·m.",
                "hf* – coeficientul inaltimii piciorului (standard 1,25): piciorul = hf*·m; diferenta de 0,25·m "
                "este jocul la fund fata de roata conjugata.",
                "ρf* – coeficientul razei de racordare la picior (standard 0,38): ρf = ρf*·m.",
                "Puncte pe flanc – cate puncte aproximeaza evolventa in polilinie; arcele (cap, fund, racordari) "
                "sunt arce reale.",
                "Rotire – roteste roata in jurul originii (0° = un dinte centrat pe axa X).",
                "Alezaj / pana – gaura centrala Ø si canalul de pana: latimea b, fundul canalului la R_alezaj + t2.",
            ):
                put("• " + s + "\n", "n")
            put("\nOBSERVATII\n", "h")
            put("• Profil pentru roata cilindrica exterioara cu dinti drepti, centrul in origine 0,0.\n"
                "• Sub cercul de baza flancul continua radial si se racordeaza cu raza ρf (aproximarea uzuala "
                "in CAD; nu e trohoida exacta generata de cremaliera).\n"
                "• Pentru electroeroziune: compensarea firului (offset) se face in masina / CAM.\n", "n")
        except Exception as ex:
            put(f"✖ {ex}", "w")
        T.configure(state="disabled")

    def generate(self):
        app = self.app
        try:
            p = self.params()
            V, warn = gear_profile(p["m"], p["z"], p["alpha"], p["x"], p["ha"], p["hf"], p["rho"],
                                   p["npts"], p["rot"])
            key = bore_with_key(p["bore"], p["kb"], p["kt"]) if p["bore"] > 0 else None
            if p["bore"] > 0 and p["bore"] >= gear_data(p["m"], p["z"], p["alpha"], p["x"],
                                                        p["ha"], p["hf"])["df"]:
                raise ValueError("alezajul e mai mare decat diametrul de picior")
            if key and p["bore"] / 2 + p["kt"] >= gear_data(p["m"], p["z"], p["alpha"], p["x"],
                                                            p["ha"], p["hf"])["df"] / 2:
                raise ValueError("canalul de pana iese din roata")
        except ValueError as ex:
            messagebox.showerror("Roata dintata", str(ex), parent=self)
            return
        if app.doc is None:
            app.new_drawing()
        doc, msp = app.doc, app.doc.modelspace()
        ents = [msp.add_lwpolyline(V, format="xyb", close=True)]
        if p["bore"] > 0:
            if key:
                ents.append(msp.add_lwpolyline(key, format="xyb", close=True))
            else:
                ents.append(msp.add_circle((0, 0), p["bore"] / 2))
        if self.circ.get():
            if "CONSTRUCTIE" not in doc.layers:
                lt = "CENTER" if "CENTER" in doc.linetypes else "CONTINUOUS"
                doc.layers.add("CONSTRUCTIE", color=8, linetype=lt)
            at = {"layer": "CONSTRUCTIE"}
            g = gear_data(p["m"], p["z"], p["alpha"], p["x"], p["ha"], p["hf"])
            L = g["da"] / 2 + 2 * p["m"]
            ents.append(msp.add_circle((0, 0), g["d"] / 2, dxfattribs=at))
            ents.append(msp.add_line((-L, 0), (L, 0), dxfattribs=at))
            ents.append(msp.add_line((0, -L), (0, L), dxfattribs=at))
        if self.table.get():
            g = gear_data(p["m"], p["z"], p["alpha"], p["x"], p["ha"], p["hf"])
            if "TABEL" not in doc.layers:
                doc.layers.add("TABEL", color=7)
            h = min(TEXT_HEIGHTS, key=lambda v: abs(math.log(v / max(g["da"] / 30, 1.0))))
            f6 = lambda v: f"{v:.6f}".replace(".", ",")
            g6 = lambda v: f"{v:g}".replace(".", ",")
            rows = [
                ("Modul", "m", g6(p["m"])),
                ("Numar de dinti", "z", str(p["z"])),
                ("Unghi de presiune", "α", g6(p["alpha"]) + "°"),
                ("Deplasare de profil", "x", g6(p["x"])),
                ("Profil de referinta", "", f"ha*={g6(p['ha'])} hf*={g6(p['hf'])} ρf*={g6(p['rho'])}"),
                ("Diametru de divizare", "d", f6(g["d"])),
                ("Diametru de cap", "da", f6(g["da"])),
                ("Diametru de picior", "df", f6(g["df"])),
                ("Diametru de baza", "db", f6(g["db"])),
                ("Pas", "p", f6(g["p"])),
                ("Grosime dinte pe d", "s", f6(g["s"])),
                ("Nr. dinti pentru masurare", "k", str(g["k"])),
                ("Cota peste k dinti", f"W{g['k']}", f6(g["Wk"])),
            ]
            tb = draw_table(msp, g["da"] / 2 + max(8 * h, 0.25 * g["da"]), g["da"] / 2,
                            "DATE ROATA DINTATA", rows, [17 * h, 4 * h, 15 * h], h, "TABEL")
            tag_table(doc, tb)
            ents += tb
        app.added_dims.append(ents)
        app.modified = True
        app.collect_geometry()
        app.render(keep_view=False)
        app.update_info()
        app.set_status(f"Roata dintata m={p['m']:g} z={p['z']} generata ({len(V)} varfuri)."
                       + (" Atentie: " + "; ".join(warn) if warn else "") + "  Ctrl+Z = anuleaza")


class PolygonDialog(tk.Toplevel):
    """Macro: poligon regulat cu n laturi inscris in cercul exterior sau circumscris cercului interior."""
    FIELDS = [("Numar de laturi n", "n", "6"), ("Diametrul cercului", "dia", "50"), ("Centru X", "cx", "0"),
              ("Centru Y", "cy", "0"), ("Rotire [°] (0 = latura de jos orizontala)", "rot", "0")]

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Poligon regulat")
        self.transient(app)
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=10)
        frm.pack(fill="both", expand=True)
        self.v = {}
        for i, (lbl, key, val) in enumerate(self.FIELDS):
            ttk.Label(frm, text=lbl + ":").grid(row=i, column=0, sticky="w", pady=2)
            var = tk.StringVar(value=val)
            e = ttk.Entry(frm, textvariable=var, width=14)
            e.grid(row=i, column=1, padx=4, pady=2)
            e.bind("<Return>", lambda ev: self.generate())
            var.trace_add("write", lambda *a: self.update_info())
            self.v[key] = var
        n = len(self.FIELDS)
        self.inner = tk.BooleanVar(value=False)
        kf = ttk.Frame(frm)
        kf.grid(row=n, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Radiobutton(kf, text="Cerc exterior (varfurile pe cerc)", value=False, variable=self.inner,
                        command=self.update_info).pack(anchor="w")
        ttk.Radiobutton(kf, text="Cerc interior (laturile tangente la cerc)", value=True, variable=self.inner,
                        command=self.update_info).pack(anchor="w")
        self.circ = tk.BooleanVar(value=False)
        ttk.Checkbutton(frm, text="Deseneaza si cercul (strat CONSTRUCTIE)", variable=self.circ).grid(
            row=n + 1, column=0, columnspan=2, sticky="w", pady=(4, 0))
        circle = next((e for e in app.sel if e.dxftype() == "CIRCLE" and e.is_alive), None)
        if circle is not None:
            c = circle.dxf.center
            self.v["dia"].set(f"{2 * circle.dxf.radius:g}".replace(".", ","))
            self.v["cx"].set(f"{c.x:g}".replace(".", ","))
            self.v["cy"].set(f"{c.y:g}".replace(".", ","))
        self.info = tk.Text(frm, width=56, height=16, font=("Consolas", 9), relief="solid", bd=1,
                            wrap="word", padx=8, pady=6, background="#fbfcfe")
        self.info.grid(row=0, column=2, rowspan=n + 2, sticky="nsew", padx=(14, 0))
        self.info.tag_configure("h", font=("Segoe UI", 10, "bold"), foreground="#1f4e79", spacing1=4, spacing3=2)
        self.info.tag_configure("v", font=("Consolas", 9, "bold"))
        self.info.tag_configure("n", foreground="#555")
        self.info.tag_configure("w", foreground="#b00", font=("Segoe UI", 9, "bold"))
        b = ttk.Frame(frm)
        b.grid(row=n + 2, column=0, columnspan=3, sticky="we", pady=(10, 0))
        ttk.Button(b, text="Genereaza in desen", command=self.generate).pack(side="left")
        ttk.Button(b, text="Inchide", command=self.destroy).pack(side="right")
        self.update_info()

    def params(self):
        p = {}
        for lbl, key, _ in self.FIELDS:
            t = self.v[key].get().strip()
            try:
                p[key] = calc(t) if t else 0.0
            except ValueError as ex:
                raise ValueError(f"„{lbl}”: {ex}")
        if abs(p["n"] - round(p["n"])) > 1e-9 or p["n"] < 3:
            raise ValueError("numarul de laturi trebuie intreg, minim 3")
        if p["n"] > 1000:
            raise ValueError("maxim 1000 de laturi")
        p["n"] = int(round(p["n"]))
        if p["dia"] <= 0:
            raise ValueError("diametrul trebuie > 0")
        return p

    def update_info(self):
        if not hasattr(self, "info"):
            return
        T = self.info
        T.configure(state="normal")
        T.delete("1.0", "end")
        put = lambda t, tag=None: T.insert("end", t, tag)
        f = lambda v: f"{v:.6f}".replace(".", ",")
        try:
            p = self.params()
            d = polygon_data(p["n"], p["dia"], self.inner.get())
            put(f"POLIGON REGULAT CU {p['n']} LATURI\n", "h")
            for lbl, v in (("Raza cercului exterior R", d["R"]), ("Raza cercului interior r", d["r"]),
                           ("Latura a", d["a"]), ("Perimetrul", d["P"]), ("Aria", d["A"]),
                           ("Unghiul interior [°]", d["ang"]),
                           ("Intre fete (cheie)" if p["n"] % 2 == 0 else "Varf - latura opusa", d["flats"])):
                put(f"{lbl:<27}= ", None)
                put(f"{f(v):>16}\n", "v")
            if d["corners"]:
                put(f"{'Intre colturi':<27}= ", None)
                put(f"{f(d['corners']):>16}\n", "v")
            put("\nFORMULE\n", "h")
            put("r = R·cos(180°/n)     a = 2·R·sin(180°/n)\n"
                "Aria = n·a·r/2        unghi interior = 180°·(n-2)/n\n", "n")
            put("\nOBSERVATII\n", "h")
            put("• Cerc exterior: varfurile sunt pe cerc (diametrul = intre colturi la n par).\n"
                "• Cerc interior: laturile sunt tangente la cerc (diametrul = intre fete / cheia la n par).\n"
                "• Rotire 0: latura de jos e orizontala. Unghiul pozitiv roteste trigonometric.\n"
                "• Selectati un cerc inainte de a deschide fereastra: diametrul si centrul se iau de la el.\n", "n")
        except Exception as ex:
            put(f"✖ {ex}", "w")
        T.configure(state="disabled")

    def apply(self):
        self.generate()

    def generate(self):
        app = self.app
        try:
            p = self.params()
            V = regular_polygon(p["n"], p["dia"], self.inner.get(), p["cx"], p["cy"], p["rot"])
        except ValueError as ex:
            messagebox.showerror("Poligon regulat", str(ex), parent=self)
            return
        if app.doc is None:
            app.new_drawing()
        doc, msp = app.doc, app.doc.modelspace()
        ents = [msp.add_lwpolyline(V, close=True)]
        if self.circ.get():
            if "CONSTRUCTIE" not in doc.layers:
                lt = "CENTER" if "CENTER" in doc.linetypes else "CONTINUOUS"
                doc.layers.add("CONSTRUCTIE", color=8, linetype=lt)
            ents.append(msp.add_circle((p["cx"], p["cy"]), p["dia"] / 2, dxfattribs={"layer": "CONSTRUCTIE"}))
        app.added_dims.append(ents)
        app.modified = True
        app.collect_geometry()
        app.render(keep_view=True)
        app.update_info()
        d = polygon_data(p["n"], p["dia"], self.inner.get())
        app.set_status(f"Poligon regulat cu {p['n']} laturi, latura {d['a']:.6g}, R = {d['R']:.6g}, "
                       f"r = {d['r']:.6g} generat.  Ctrl+Z = anuleaza")


class ThreadDialog(tk.Toplevel):
    """Baza de filete metrice ISO (pas gros + fin) si gaura filetata: transforma gaurile selectate
    (cercul devine cercul de burghiu + 3/4 cerc subtire la diametrul nominal, ISO 6410) sau deseneaza una noua."""
    COLS = (("filet", "Filet", 86), ("pas", "Pas", 46), ("d2", "d2", 62), ("d3", "d3", 62), ("D1", "D1", 62),
            ("burghiu", "Burghiu", 64), ("trecere", "Trecere f / m / c", 130))

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Filete metrice ISO / gaura filetata")
        self.transient(app)
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=10)
        frm.pack(fill="both", expand=True)
        self.circles = [e for e in app.sel if e.dxftype() == "CIRCLE" and e.is_alive]
        left = ttk.Frame(frm)
        left.grid(row=0, column=0, sticky="nsew")
        ttk.Label(left, text="Baza de filete (click pe rand = alege):", font=("Segoe UI", 10, "bold"),
                  foreground="#1f4e79").pack(anchor="w")
        tf = ttk.Frame(left)
        tf.pack(fill="both", expand=True, pady=(2, 0))
        self.tree = ttk.Treeview(tf, columns=[c[0] for c in self.COLS], show="headings", height=18,
                                 selectmode="browse")
        for k, t, w in self.COLS:
            self.tree.heading(k, text=t)
            self.tree.column(k, width=w, anchor="center")
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        f = lambda v: f"{v:.3f}".rstrip("0").rstrip(".").replace(".", ",")
        for d, P in sorted(set(THREAD_COARSE) | set(THREAD_FINE)):
            t = thread_data(d, P)
            cl = " / ".join(f(v) for v in t["clear"]) if t["clear"] and t["coarse"] else ""
            self.tree.insert("", "end", iid=t["name"], values=(t["name"], f(P), f(t["d2"]), f(t["d3"]), f(t["D1"]),
                                                               f(t["drill"]), cl),
                             tags=("gros",) if t["coarse"] else ())
        self.tree.tag_configure("gros", font=("Segoe UI", 9, "bold"))
        self.tree.bind("<<TreeviewSelect>>", self.on_pick)
        right = ttk.Frame(frm)
        right.grid(row=0, column=1, sticky="nsew", padx=(14, 0))
        r = 0
        ttk.Label(right, text="Filet:").grid(row=r, column=0, sticky="w", pady=2)
        self.th = tk.StringVar(value="M10")
        e = ttk.Entry(right, textvariable=self.th, width=14, font=("Consolas", 11))
        e.grid(row=r, column=1, sticky="w", padx=4)
        e.bind("<Return>", lambda ev: self.generate())
        r += 1
        self.v = {}
        for lbl, key in (("Centru X", "cx"), ("Centru Y", "cy")):
            ttk.Label(right, text=lbl + ":").grid(row=r, column=0, sticky="w", pady=2)
            self.v[key] = tk.StringVar(value="0")
            ttk.Entry(right, textvariable=self.v[key], width=14).grid(row=r, column=1, sticky="w", padx=4)
            r += 1
        self.hole = tk.StringVar(value="drill")
        ttk.Radiobutton(right, text="Cercul gaurii = burghiul (pentru gaurire)", value="drill",
                        variable=self.hole, command=self.update_info).grid(row=r, column=0, columnspan=2, sticky="w")
        r += 1
        ttk.Radiobutton(right, text="Cercul gaurii = D1 (diametrul interior al filetului)", value="D1",
                        variable=self.hole, command=self.update_info).grid(row=r, column=0, columnspan=2, sticky="w")
        r += 1
        self.note = tk.BooleanVar(value=True)
        ttk.Checkbutton(right, text="Nota cu filetul langa gaura (strat COTE)", variable=self.note).grid(
            row=r, column=0, columnspan=2, sticky="w", pady=(2, 0))
        r += 1
        self.info = tk.Text(right, width=56, height=21, font=("Consolas", 9), relief="solid", bd=1,
                            wrap="word", padx=8, pady=6, background="#fbfcfe")
        self.info.grid(row=r, column=0, columnspan=2, sticky="nsew", pady=(8, 0))
        self.info.tag_configure("h", font=("Segoe UI", 10, "bold"), foreground="#1f4e79", spacing1=4, spacing3=2)
        self.info.tag_configure("v", font=("Consolas", 9, "bold"))
        self.info.tag_configure("n", foreground="#555")
        self.info.tag_configure("w", foreground="#b00", font=("Segoe UI", 9, "bold"))
        r += 1
        b = ttk.Frame(frm)
        b.grid(row=1, column=0, columnspan=2, sticky="we", pady=(10, 0))
        n = len(self.circles)
        self.go = ttk.Button(b, text=(f"Transforma gaurile selectate ({n}) in gauri filetate" if n else
                                      "Deseneaza gaura filetata in X;Y"), command=self.generate)
        self.go.pack(side="left")
        self.bclick = ttk.Button(b, text="⌖ Cu mouse-ul", command=lambda: self.start_place("click"))
        self.bclick.pack(side="left", padx=(8, 0))
        self.bbox = ttk.Button(b, text="⬚ Puncte din fereastra", command=lambda: self.start_place("box"))
        self.bbox.pack(side="left", padx=(4, 0))
        ttk.Button(b, text="Inchide", command=self.close).pack(side="right")
        self.protocol("WM_DELETE_WINDOW", self.close)
        if self.circles:
            c0 = self.circles[0]
            self.th.set(thread_name(*thread_for_hole(2 * c0.dxf.radius)))
            self.v["cx"].set(f"{c0.dxf.center.x:g}".replace(".", ","))
            self.v["cy"].set(f"{c0.dxf.center.y:g}".replace(".", ","))
        self.th.trace_add("write", lambda *a: self.update_info())
        self.update_info()
        self._show_row()

    def _show_row(self):
        try:
            name = thread_name(*thread_parse(self.th.get()))
        except ValueError:
            return
        if self.tree.exists(name) and tuple(self.tree.selection()) != (name,):
            self.tree.selection_set(name)
            self.tree.see(name)

    def on_pick(self, ev=None):
        s = self.tree.selection()
        if not s:
            return
        try:
            cur = thread_name(*thread_parse(self.th.get()))
        except ValueError:
            cur = None
        if s[0] != cur:                                # fara bucla: randul ales = filetul scris
            self.th.set(s[0])

    def update_info(self):
        if not hasattr(self, "info"):
            return
        T = self.info
        T.configure(state="normal")
        T.delete("1.0", "end")
        put = lambda t, tag=None: T.insert("end", t, tag)
        f = lambda v: f"{v:.4f}".rstrip("0").rstrip(".").replace(".", ",")
        try:
            t = thread_data(*thread_parse(self.th.get()))
            put(f"FILET {t['name']}  ({'pas gros' if t['coarse'] else 'pas fin'})\n", "h")
            for lbl, v in (("Diametrul nominal d = D", t["d"]), ("Pasul P", t["P"]),
                           ("Diametrul mediu d2 = D2", t["d2"]), ("Interior surub d3", t["d3"]),
                           ("Interior piulita D1", t["D1"]), ("Inaltimea profilului H", t["H"]),
                           ("Burghiu pentru filet", t["drill"])):
                put(f"{lbl:<26}= ", None)
                put(f"{f(v):>10}\n", "v")
            if t["clear"] and t["coarse"]:
                put(f"{'Gaura de trecere f/m/c':<26}= ", None)
                put(" / ".join(f(v) for v in t["clear"]) + "\n", "v")
            put("\nIN DESEN (ISO 6410)\n", "h")
            put(f"• cercul gaurii: Ø{f(t['drill'] if self.hole.get() == 'drill' else t['D1'])}"
                f" (contur, pentru masina);\n• 3/4 cerc subtire Ø{f(t['d'])} pe stratul {THREAD_LAYER} "
                "(nu intra in profil).\n", "n")
            put("\nADANCIME DE INSURUBARE (orientativ)\n", "h")
            put(f"otel ≈ {f(t['d'])}  •  fonta ≈ {f(1.25 * t['d'])}  •  aluminiu ≈ {f(2 * t['d'])} mm\n", "n")
            if self.circles:
                put(f"\nGauri selectate: {len(self.circles)} (Ø"
                    + ", Ø".join(sorted({f(2 * c.dxf.radius) for c in self.circles})) + ")\n", "n")
            else:
                put("\nSelectati gaurile in desen (Selectare, Ctrl+click) inainte de a deschide fereastra "
                    "ca sa le transformati; altfel se deseneaza o gaura noua in X;Y.\n", "n")
            put("\nPE DESEN\n", "h")
            put("⌖ Cu mouse-ul: fiecare click pe desen pune o gaura filetata (agatarea pe capete, "
                "centre, intersectii, puncte e activa). ⬚ Puncte din fereastra: trageti o fereastra - "
                "punctele (Punct) din ea devin gauri filetate, cercurile cuprinse se transforma. Filetul se "
                "poate schimba intre click-uri. Esc = gata.\n", "n")
        except ValueError as ex:
            put(f"✖ {ex}", "w")
        T.configure(state="disabled")
        self._show_row()

    def apply(self):
        self.generate()

    def generate(self):
        try:
            cx = calc(self.v["cx"].get() or "0")
            cy = calc(self.v["cy"].get() or "0")
        except ValueError as ex:
            messagebox.showerror("Filet", str(ex), parent=self)
            return
        targets = [c for c in self.circles if c.is_alive] or [None]
        self.make_holes([(None, c) if c is not None else ((cx, cy), None) for c in targets])
        self.circles = []
        self.go.configure(text="Deseneaza gaura filetata in X;Y")
        self.update_info()

    # ---- gauri puse pe desen: cu mouse-ul sau din fereastra
    def start_place(self, kind):
        app = self.app
        if app.doc is None:
            app.new_drawing()
        try:
            t = thread_data(*thread_parse(self.th.get()))
        except ValueError as ex:
            messagebox.showerror("Filet", str(ex), parent=self)
            return
        app.cancel_pick()
        app.thread_place = {"kind": kind, "dlg": self}
        app.canvas.get_tk_widget().focus_set()
        app.set_status((f"Filet {t['name']}: click pe desen = gaura filetata (agatarea e activa)" if kind == "click"
                        else f"Filet {t['name']}: trageti o fereastra peste punctele / gaurile de filetat "
                             "(click simplu = o gaura in punctul atins)") + ".  Esc = gata")

    def stop_place(self):
        if getattr(self.app, "thread_place", None) and self.app.thread_place.get("dlg") is self:
            self.app.thread_place = None

    def place_points(self, pts):
        """Gauri filetate in punctele date (punctele - entitati POINT - din acel loc se inlocuiesc)."""
        msp = self.app.doc.modelspace()
        items = []
        for p in pts:
            olds = [o for o in msp if o.dxftype() == "POINT" and math.dist((o.dxf.location.x, o.dxf.location.y), p) < 1e-6]
            circ = [o for o in msp if o.dxftype() == "CIRCLE" and is_profile_entity(o)
                    and math.dist((o.dxf.center.x, o.dxf.center.y), p) < 1e-6]
            if circ:                                        # click pe centrul unei gauri: gaura se transforma
                items.append((None, circ[0], olds + circ[1:]))
            else:
                items.append((tuple(p), None, olds))
        return self.make_holes(items)

    def place_box(self, p0, p1):
        """Punctele (POINT) si cercurile cuprinse complet in fereastra -> gauri filetate."""
        x0, x1 = sorted((p0[0], p1[0]))
        y0, y1 = sorted((p0[1], p1[1]))
        inb = lambda x, y: x0 - 1e-9 <= x <= x1 + 1e-9 and y0 - 1e-9 <= y <= y1 + 1e-9
        msp = self.app.doc.modelspace()
        items, seen = [], set()
        for o in msp:
            if o.dxftype() == "POINT" and inb(o.dxf.location.x, o.dxf.location.y):
                k = (round(o.dxf.location.x, 6), round(o.dxf.location.y, 6))
                if k in seen:
                    continue
                seen.add(k)
                items.append(((o.dxf.location.x, o.dxf.location.y), None,
                              [q for q in msp if q.dxftype() == "POINT"
                               and math.dist((q.dxf.location.x, q.dxf.location.y), k) < 1e-6]))
        for o in msp:
            if o.dxftype() == "CIRCLE" and is_profile_entity(o):
                c, r = o.dxf.center, o.dxf.radius
                k = (round(c.x, 6), round(c.y, 6))
                if inb(c.x - r, c.y - r) and inb(c.x + r, c.y + r):
                    i = next((j for j, it in enumerate(items) if it[0] is not None
                              and (round(it[0][0], 6), round(it[0][1], 6)) == k), None)
                    prev = next((it for it in items if it[1] is not None and
                                 (round(it[1].dxf.center.x, 6), round(it[1].dxf.center.y, 6)) == k), None)
                    if prev is not None:                    # cercuri concentrice: o singura gaura
                        prev[2].append(o)
                    elif i is not None:                     # punct + cerc in acelasi loc: se transforma cercul
                        items[i] = (None, o, items[i][2])
                    else:
                        seen.add(k)
                        items.append((None, o, []))
        if not items:
            self.app.set_status("Filet: in fereastra nu este niciun punct (Punct) si nicio gaura cuprinsa complet. "
                                "Trageti alta fereastra sau Esc = gata")
            return 0
        return self.make_holes(items)

    def make_holes(self, items):
        """items = [(centru sau None, cerc de transformat sau None, [entitati de inlocuit])] -> numarul de gauri."""
        app = self.app
        try:
            t = thread_data(*thread_parse(self.th.get()))
        except ValueError as ex:
            messagebox.showerror("Filet", str(ex), parent=self)
            return 0
        if app.doc is None:
            app.new_drawing()
        doc, msp = app.doc, app.doc.modelspace()
        if THREAD_LAYER not in doc.layers:
            doc.layers.add(THREAD_LAYER, color=7)
        rh = (t["drill"] if self.hole.get() == "drill" else t["D1"]) / 2
        removed, added = [], []
        try:
            h = float(str(app.txt_h.get()).replace(",", "."))
        except ValueError:
            h = 3.5
        for it in items:
            ctr, c, extra = it if len(it) == 3 else (it[0], it[1], [])
            attrs = {}
            if c is not None:
                ctr = (c.dxf.center.x, c.dxf.center.y)
                attrs = {"layer": c.dxf.get("layer", "0")}
                removed.append(c)
            removed.extend(o for o in extra if not any(o is q for q in removed))
            for o in list(msp):                             # filetul vechi (arc + nota) al aceleiasi gauri
                if o.dxftype() == "ARC" and o.dxf.get("layer", "") == THREAD_LAYER \
                        and math.dist((o.dxf.center.x, o.dxf.center.y), ctr) < 1e-6:
                    removed.append(o)
                elif o.dxftype() == "CIRCLE" and o.has_xdata(THREAD_APPID) \
                        and math.dist((o.dxf.center.x, o.dxf.center.y), ctr) < 1e-6 and not any(o is q for q in removed):
                    removed.append(o)                       # gaura filetata deja in acel punct: se inlocuieste
                elif o.dxftype() == "TEXT" and o.dxf.get("layer", "") == "COTE" and not any(o is q for q in removed):
                    try:                                    # nota veche a filetului (pusa de program langa gaura)
                        to_ = thread_data(*thread_parse(o.dxf.text))
                    except Exception:
                        continue
                    ho_ = o.dxf.get("height", h)
                    ko_ = to_["d"] / 2 * 0.75
                    if math.dist((o.dxf.insert.x, o.dxf.insert.y),
                                 (ctr[0] + ko_ + ho_ * 0.3, ctr[1] - ko_ - ho_ * 1.3)) < 1e-6:
                        removed.append(o)
            hc = msp.add_circle(ctr, rh, dxfattribs=attrs)
            if THREAD_APPID not in doc.appids:
                doc.appids.new(THREAD_APPID)
            hc.set_xdata(THREAD_APPID, [(1000, t["name"])])
            added.append(hc)
            added.append(msp.add_arc(ctr, t["d"] / 2, 90, 0, dxfattribs={"layer": THREAD_LAYER}))
            if self.note.get():
                k = t["d"] / 2 * 0.75
                added.append(msp.add_text(t["name"], height=h, dxfattribs={
                    "layer": "COTE", "insert": (ctr[0] + k + h * 0.3, ctr[1] - k - h * 1.3)}))
        for e in removed:
            msp.unlink_entity(e)
        app.added_dims.append(("replace", removed, added))
        app.sel = []
        app.modified = True
        app.collect_geometry()
        app.render(keep_view=True)
        app.update_info()
        n = len(items)
        nconv = sum(1 for it in items if it[1] is not None)
        msg = (f"{n} gauri filetate {t['name']}" if n > 1 else f"Gaura filetata {t['name']}") + \
            (f" ({nconv} transformate din gauri existente)" if nconv else "") + \
            f" (burghiu Ø{t['drill']:g}".replace(".", ",") + ").  Ctrl+Z = anuleaza"
        if getattr(app, "thread_place", None):
            msg += "  |  " + ("click = alta gaura" if app.thread_place["kind"] == "click" else "alta fereastra") + \
                ", Esc = gata"
        app.set_status(msg)
        return n

    def close(self):
        self.stop_place()
        self.app.set_status(self.app.mode_hint(self.app.mode.get()))
        self.destroy()


class ToleranceDialog(tk.Toplevel):
    """Baza de tolerante: ISO 286 (campuri, ajustaje) si ISO 2768-1 (tolerante generale)."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Tolerante ISO 286 / ISO 2768")
        self.transient(app)
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=10)
        frm.pack(fill="both", expand=True)
        self.v = {}
        for i, (lbl, key, val) in enumerate((("Dimensiunea nominala [mm]", "size", "25"),
                                             ("Camp / ajustaj ISO 286 (H7, g6, H7/g6)", "fit", "H7/g6"),
                                             ("Clasa ISO 2768 (f, m, c, v)", "cls", "m"))):
            ttk.Label(frm, text=lbl + ":").grid(row=i, column=0, sticky="w", pady=2)
            var = tk.StringVar(value=val)
            ttk.Entry(frm, textvariable=var, width=14, font=("Consolas", 11)).grid(row=i, column=1, sticky="w", padx=4)
            var.trace_add("write", lambda *a: self.update_info())
            self.v[key] = var
        self.info = tk.Text(frm, width=86, height=40, font=("Consolas", 9), relief="solid", bd=1,
                            wrap="word", padx=8, pady=6, background="#fbfcfe")
        self.info.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=(8, 0))
        self.info.tag_configure("h", font=("Segoe UI", 10, "bold"), foreground="#1f4e79", spacing1=4, spacing3=2)
        self.info.tag_configure("v", font=("Consolas", 9, "bold"))
        self.info.tag_configure("n", foreground="#555")
        self.info.tag_configure("w", foreground="#b00", font=("Segoe UI", 9, "bold"))
        b = ttk.Frame(frm)
        b.grid(row=4, column=0, columnspan=2, sticky="we", pady=(10, 0))
        ttk.Button(b, text="Copie la media tolerantelor", command=app.tol_mean_copy).pack(side="left")
        ttk.Button(b, text="Inchide", command=self.destroy).pack(side="right")
        self.update_info()

    def update_info(self):
        if not hasattr(self, "info"):
            return
        T = self.info
        T.configure(state="normal")
        T.delete("1.0", "end")
        put = lambda t, tag=None: T.insert("end", t, tag)
        um = lambda v: f"{v * 1000:+.1f}".replace(".0", "").replace(".", ",") if abs(v) > 1e-12 else "0"
        mm = lambda v: f"{v:.4f}".replace(".", ",")
        try:
            size = calc(self.v["size"].get())
            put(f"DIMENSIUNEA NOMINALA {size:g} mm\n".replace(".", ","), "h")
            try:
                put("Tolerante fundamentale [µm]:  ", None)
                put("  ".join(f"IT{g}={iso_it(g, size) * 1000:g}" for g in range(5, 12)) + "\n", "v")
            except ValueError as ex:
                put(f"{ex}\n", "w")
            fits = [s_.strip() for s_ in self.v["fit"].get().replace("\\", "/").split("/") if s_.strip()]
            devs = []
            for sp in fits:
                try:
                    up, dn = iso_fit(sp, size)
                except ValueError as ex:
                    put(f"\n{sp}: {ex}\n", "w")
                    continue
                devs.append((sp, up, dn))
                kind = "alezaj (gaura)" if sp[0].isupper() else "arbore"
                put(f"\n{size:g} {sp}  -  {kind}\n".replace(".", ","), "h")
                for lbl, v in (("abatere superioara", f"{um(up)} µm"), ("abatere inferioara", f"{um(dn)} µm"),
                               ("dimensiune maxima", mm(size + up)), ("dimensiune minima", mm(size + dn)),
                               ("MEDIA (pentru masina)", mm(size + (up + dn) / 2)),
                               ("toleranta", f"{(up - dn) * 1000:g} µm".replace(".", ","))):
                    put(f"  {lbl:<24}= ", None)
                    put(f"{v}\n", "v")
            holes = [d_ for d_ in devs if d_[0][0].isupper()]
            shafts = [d_ for d_ in devs if d_[0][0].islower()]
            if holes and shafts:
                (hs, hu, hd), (ss, su, sd) = holes[0], shafts[0]
                jmax, jmin = hu - sd, hd - su
                put(f"\nAJUSTAJ {hs}/{ss}\n", "h")
                if jmin >= 0:
                    put(f"  cu joc: joc minim {um(jmin)} µm, joc maxim {um(jmax)} µm\n", "v")
                elif jmax <= 0:
                    put(f"  cu strangere: strangere minima {um(-jmax)} µm, maxima {um(-jmin)} µm\n", "v")
                else:
                    put(f"  intermediar: joc maxim {um(jmax)} µm, strangere maxima {um(-jmin)} µm\n", "v")
            cls = self.v["cls"].get().strip().lower()
            if cls:
                put(f"\nISO 2768-1 clasa {cls}\n", "h")
                try:
                    put(f"  dimensiune liniara {size:g}: ±{iso2768(cls, size):g} mm\n".replace(".", ","), "v")
                except ValueError as ex:
                    put(f"  {ex}\n", "w")
                if cls in ISO2768_RAD:
                    rr = ISO2768_RAD[cls]
                    put(f"  raze / tesituri: 0,5-3: ±{rr[0]:g}   3-6: ±{rr[1]:g}   peste 6: ±{rr[2]:g}\n"
                        .replace(".", ","), "n")
                    put("  unghiuri (latura scurta): ≤10: " + "  10-50: ".join(ISO2768_ANG[cls][:2])
                        + "  50-120: " + ISO2768_ANG[cls][2] + "  120-400: " + ISO2768_ANG[cls][3]
                        + "  >400: " + ISO2768_ANG[cls][4] + "\n", "n")
            put("\nPE DESEN\n", "h")
            put("• Dublu click pe o cota -> Toleranta: ISO 286 (scrieti campul, ex. H7) sau ISO 2768 (clasa), sau "
                "abateri scrise de mana. Abaterile se recalculeaza cand se schimba valoarea cotei.\n"
                "• Copie la media tolerantelor: desen nou in care fiecare cota tolerata este adusa la mijlocul "
                "tolerantei (ex. Ø25 H7 -> 25,0105), pentru CNC / electroeroziune. Originalul ramane neschimbat.\n",
                "n")
        except ValueError as ex:
            put(f"✖ {ex}", "w")
        T.configure(state="disabled")


class KeyDialog(tk.Toplevel):
    """Macro: alezaj (butuc) sau arbore cu canal de pana paralela, dimensiuni DIN 6885-1."""
    FIELDS = [("Diametru d [mm]", "d", "40"), ("Centru X", "cx", "0"), ("Centru Y", "cy", "0"),
              ("Pozitia canalului [°] (90 = sus)", "ang", "90"), ("Latime canal b", "b", ""),
              ("Adancime in arbore t1", "t1", ""), ("Adancime in butuc t2", "t2", "")]

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Alezaj + canal de pana")
        self.transient(app)
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=10)
        frm.pack(fill="both", expand=True)
        self.circle = next((e for e in app.sel if e.dxftype() == "CIRCLE" and e.is_alive), None)
        self.v = {}
        for i, (lbl, key, val) in enumerate(self.FIELDS):
            ttk.Label(frm, text=lbl + ":").grid(row=i, column=0, sticky="w", pady=2)
            var = tk.StringVar(value=val)
            e = ttk.Entry(frm, textvariable=var, width=14)
            e.grid(row=i, column=1, padx=4, pady=2)
            e.bind("<Return>", lambda ev: self.generate())
            self.v[key] = var
        n = len(self.FIELDS)
        self.kind = tk.StringVar(value="hub")
        kf = ttk.Frame(frm)
        kf.grid(row=n, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Radiobutton(kf, text="Butuc (alezaj, canal t2)", value="hub", variable=self.kind,
                        command=self.update_info).pack(side="left")
        ttk.Radiobutton(kf, text="Arbore (canal t1)", value="shaft", variable=self.kind,
                        command=self.update_info).pack(side="left", padx=(10, 0))
        self.std = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm, text="b, t1, t2 standard (DIN 6885-1) dupa diametru", variable=self.std,
                        command=self.fill_std).grid(row=n + 1, column=0, columnspan=2, sticky="w")
        self.dims = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm, text="Cote (Ø, b, d + t2 / d - t1)", variable=self.dims).grid(
            row=n + 2, column=0, columnspan=2, sticky="w")
        self.repl = tk.BooleanVar(value=self.circle is not None)
        cb = ttk.Checkbutton(frm, text="Inlocuieste cercul selectat", variable=self.repl)
        cb.grid(row=n + 3, column=0, columnspan=2, sticky="w")
        if self.circle is None:
            cb.state(["disabled"])
        else:
            c = self.circle.dxf.center
            self.v["d"].set(f"{2 * self.circle.dxf.radius:g}".replace(".", ","))
            self.v["cx"].set(f"{c.x:g}".replace(".", ","))
            self.v["cy"].set(f"{c.y:g}".replace(".", ","))
        self.info = tk.Text(frm, width=64, height=22, font=("Consolas", 9), relief="solid", bd=1,
                            wrap="word", padx=8, pady=6, background="#fbfcfe")
        self.info.grid(row=0, column=2, rowspan=n + 4, sticky="nsew", padx=(14, 0))
        self.info.tag_configure("h", font=("Segoe UI", 10, "bold"), foreground="#1f4e79", spacing1=4, spacing3=2)
        self.info.tag_configure("v", font=("Consolas", 9, "bold"))
        self.info.tag_configure("n", foreground="#555")
        self.info.tag_configure("w", foreground="#b00", font=("Segoe UI", 9, "bold"))
        b = ttk.Frame(frm)
        b.grid(row=n + 4, column=0, columnspan=3, sticky="we", pady=(10, 0))
        ttk.Button(b, text="Genereaza in desen", command=self.generate).pack(side="left")
        ttk.Button(b, text="Inchide", command=self.destroy).pack(side="right")
        self.v["d"].trace_add("write", lambda *a: self.fill_std())
        for k in ("cx", "cy", "ang", "b", "t1", "t2"):
            self.v[k].trace_add("write", lambda *a: self.update_info())
        self.fill_std()

    def fill_std(self):
        if self.std.get():
            try:
                st = key_std(calc(self.v["d"].get()))
            except Exception:
                st = None
            if st:
                for k, val in zip(("b", "t1", "t2"), (st[0], st[2], st[3])):
                    t = f"{val:g}".replace(".", ",")
                    if self.v[k].get() != t:
                        self.v[k].set(t)
        self.update_info()

    def params(self):
        p = {}
        for lbl, key, _ in self.FIELDS:
            t = self.v[key].get().strip()
            try:
                p[key] = calc(t) if t else 0.0
            except ValueError as ex:
                raise ValueError(f"„{lbl}”: {ex}")
        p["depth"] = p["t2"] if self.kind.get() == "hub" else -p["t1"]
        if (p["t2"] if self.kind.get() == "hub" else p["t1"]) <= 0:
            raise ValueError("adancimea canalului (t1 / t2) trebuie > 0")
        return p

    def update_info(self):
        T = self.info
        T.configure(state="normal")
        T.delete("1.0", "end")
        put = lambda t, tag=None: T.insert("end", t, tag)
        f = lambda v: f"{v:.3f}".replace(".", ",")
        try:
            p = self.params()
            key_profile(p["d"], p["b"], p["depth"])
            st = key_std(p["d"])
            put("PANA PARALELA DIN 6885-1\n", "h")
            if st:
                put(f"d peste {st[4]:g} pana la {st[5]:g}: pana b x h = {st[0]:g} x {st[1]:g}, "
                    f"t1 = {st[2]:g}, t2 = {st[3]:g}\n".replace(".", ","), "v")
                if abs(p["b"] - st[0]) > 1e-9 or abs(p["t1"] - st[2]) > 1e-9 or abs(p["t2"] - st[3]) > 1e-9:
                    put("Valorile introduse difera de standard.\n", "w")
            else:
                put("Diametrul e in afara tabelului (6...500 mm) - b, t1, t2 se dau manual.\n", "w")
            put("\nCOTE DE EXECUTIE\n", "h")
            if self.kind.get() == "hub":
                put(f"Alezaj Ø{f(p['d'])}  (tolerante uzuale H7)\n", "v")
                put(f"d + t2 = {f(p['d'] + p['t2'])}   (de la fundul canalului la partea opusa a alezajului)\n", "v")
                put(f"b = {f(p['b'])}   butuc: JS9 (normal) / P9 (strans)\n", "v")
            else:
                put(f"Arbore Ø{f(p['d'])}  (tolerante uzuale k6 / m6)\n", "v")
                put(f"d - t1 = {f(p['d'] - p['t1'])}   (de la fundul canalului la partea opusa a arborelui)\n", "v")
                put(f"b = {f(p['b'])}   arbore: N9 (normal) / P9 (strans)\n", "v")
            put("\nOBSERVATII\n", "h")
            put("• Selectati un cerc inainte de a deschide fereastra: diametrul si centrul se iau de la el, iar "
                "cercul se inlocuieste cu alezajul cu canal.\n"
                "• Pozitia canalului: 90° = sus, 0° = dreapta, 180° = stanga, 270° = jos.\n"
                "• t1 = adancimea canalului in arbore, t2 = in butuc (masurate de la cerc, pe axa canalului).\n"
                "• Colturile canalului sunt drepte; racordarea se poate face cu Racordare.\n", "n")
        except Exception as ex:
            put(f"✖ {ex}", "w")
        T.configure(state="disabled")

    def apply(self):
        self.generate()

    def generate(self):
        app = self.app
        try:
            p = self.params()
            V = key_profile(p["d"], p["b"], p["depth"], p["cx"], p["cy"], p["ang"])
        except ValueError as ex:
            messagebox.showerror("Alezaj + pana", str(ex), parent=self)
            return
        if app.doc is None:
            app.new_drawing()
        msp = app.doc.modelspace()
        import uuid
        uid = uuid.uuid4().hex[:12]
        ents = [msp.add_lwpolyline(V, format="xyb", close=True)]
        key_tag(app.doc, ents[0], uid, "P", self.std.get())
        if self.dims.get():
            dd = self.add_dims(msp, p)
            for d_, role in zip(dd, ("B", "T", "D")):
                key_tag(app.doc, d_, uid, role)
            ents += dd
        removed = []
        if self.repl.get() and self.circle is not None and self.circle.is_alive:
            removed = [self.circle]
            msp.unlink_entity(self.circle)
            self.circle = None
            self.repl.set(False)
        if removed:
            app.added_dims.append(("replace", removed, ents))
            app.sel = []
        else:
            app.added_dims.append(ents)
        app.modified = True
        app.collect_geometry()
        app.render(keep_view=True)
        app.update_info()
        k = f"d + t2 = {p['d'] + p['t2']:g}" if self.kind.get() == "hub" else f"d - t1 = {p['d'] - p['t1']:g}"
        app.set_status(f"{'Alezaj' if self.kind.get() == 'hub' else 'Arbore'} Ø{p['d']:g} cu canal de pana "
                       f"b = {p['b']:g}, {k} generat.  Ctrl+Z = anuleaza")

    def add_dims(self, msp, p):
        app, out = self.app, []
        a = math.radians(p["ang"])
        u = (math.cos(a), math.sin(a))                  # spre canal
        w = (-u[1], u[0])                               # perpendicular (stanga canalului)
        P = lambda s, t: (p["cx"] + u[0] * s + w[0] * t, p["cy"] + u[1] * s + w[1] * t)
        r, b2 = p["d"] / 2, p["b"] / 2
        yt = r + p["depth"]
        try:
            h = float(app.txt_h.get().replace(",", "."))
        except ValueError:
            h = 3.5
        at = {"layer": "COTE"}
        ov = msp.add_linear_dim(base=P(yt + 3 * h, 0), p1=P(yt, -b2), p2=P(yt, b2), angle=p["ang"] - 90,
                                dimstyle="EZDXF", override=app.dim_override(), dxfattribs=at)
        ov.render()
        out.append(ov.dimension)
        ov = msp.add_linear_dim(base=P(0, -(r + 3 * h)), p1=P(-r, 0), p2=P(yt, -b2), angle=p["ang"],
                                dimstyle="EZDXF", override=app.dim_override(), dxfattribs=at)
        ov.render()
        out.append(ov.dimension)
        ov = msp.add_diameter_dim(center=(p["cx"], p["cy"]), radius=r, angle=p["ang"] - 135, dimstyle="EZDXF",
                                  override=app.dim_override(), dxfattribs=at)
        ov.render()
        out.append(ov.dimension)
        return out


class CoordDialog(tk.Toplevel):
    """Desenare exacta prin valori numerice (virgula sau punctul ca separator zecimal)."""
    TABS = {
        "Punct": [("X", "0"), ("Y", "0")],
        "Linie": [("X1", "0"), ("Y1", "0"), ("X2", ""), ("Y2", ""),
                  ("sau Lungime", ""), ("Unghi [°]", "0")],
        "Cerc": [("Xc", "0"), ("Yc", "0"), ("Diametru", ""), ("sau Raza", "")],
        "Arc": [("Xc", "0"), ("Yc", "0"), ("Raza", ""), ("Unghi start [°]", "0"), ("Unghi final [°]", "90")],
        "Dreptunghi": [("X colt", "0"), ("Y colt", "0"), ("Latime", ""), ("Inaltime", "")],
        "Canal drept": [("X1 centru capat", "0"), ("Y1 centru capat", "0"), ("X2 centru capat", ""),
                        ("Y2 centru capat", ""), ("sau Lungime intre centre", ""), ("Unghi [°]", "0"),
                        ("Latime canal", "")],
        "Canal pe cerc": [("Xc", "0"), ("Yc", "0"), ("Raza axei", ""), ("Unghi start [°]", "0"),
                          ("Unghi final [°]", "90"), ("Latime canal", "")],
    }

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Desenare prin coordonate")
        self.transient(app)
        self.resizable(False, False)
        nb = ttk.Notebook(self, padding=6)
        nb.pack(fill="both", expand=True)
        self.vars = {}
        self.line_kind = tk.StringVar(value="libera")
        self.entries = {}
        for tab, fields in self.TABS.items():
            f = ttk.Frame(nb, padding=8)
            nb.add(f, text=tab)
            self.vars[tab] = {}
            r0 = 0
            if tab == "Linie":
                rk = ttk.Frame(f)
                rk.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
                ttk.Label(rk, text="Tip:").pack(side="left")
                for k in ("libera", "orizontala", "verticala"):
                    ttk.Radiobutton(rk, text=k.capitalize(), value=k, variable=self.line_kind,
                                    command=self.update_line_fields).pack(side="left", padx=4)
                r0 = 1
            for i, (lbl, val) in enumerate(fields):
                ttk.Label(f, text=lbl + ":").grid(row=r0 + i, column=0, sticky="w", pady=2)
                v = tk.StringVar(value=val)
                e = ttk.Entry(f, textvariable=v, width=22)
                e.grid(row=r0 + i, column=1, pady=2, padx=4)
                e.bind("<Return>", lambda ev, t=tab: self.draw(t))
                res = ttk.Label(f, text="", foreground="#06c", width=16)
                res.grid(row=r0 + i, column=2, sticky="w")
                v.trace_add("write", lambda *a, v=v, res=res: self.show_result(v, res))
                self.show_result(v, res)
                self.vars[tab][lbl] = v
                self.entries[(tab, lbl)] = e
            n = r0 + len(fields)
            if tab == "Linie":
                self.line_note = ttk.Label(f, text="", foreground="#666", wraplength=330, justify="left")
                self.line_note.grid(row=n, column=0, columnspan=3, sticky="w")
            ttk.Button(f, text="Deseneaza", command=lambda t=tab: self.draw(t)).grid(
                row=n + 1, column=0, columnspan=3, sticky="we", pady=(8, 0))
        ttk.Label(self, text="In campuri se pot scrie calcule: 12,5+3*2   (100-2*7,5)/2   25:2   2^3   "
                             "sqrt(2)   cos(30)*40   pi*20  (unghiuri in grade)",
                  foreground="#666", padding=(8, 0), wraplength=420, justify="left").pack(fill="x")
        self.msg = ttk.Label(self, text="", foreground="#0a5", padding=(8, 2, 8, 6), wraplength=420)
        self.msg.pack(fill="x")
        self.update_line_fields()

    @staticmethod
    def show_result(v, lbl):
        s = v.get().strip()
        if not s or re.fullmatch(r"-?\d+([.,]\d*)?", s):
            lbl.configure(text="")          # numar simplu – nu e nevoie de rezultat
            return
        try:
            lbl.configure(text=f"= {calc(s):.7g}".replace(".", ","), foreground="#06c")
        except Exception:
            lbl.configure(text="?", foreground="#c00")

    def update_line_fields(self):
        k = self.line_kind.get()
        enable = {"libera": ("X2", "Y2", "sau Lungime", "Unghi [°]"),
                  "orizontala": ("X2", "sau Lungime"),
                  "verticala": ("Y2", "sau Lungime")}[k]
        for key in ("X2", "Y2", "sau Lungime", "Unghi [°]"):
            self.entries[("Linie", key)].configure(state="normal" if key in enable else "disabled")
        self.line_note.configure(text={
            "libera": "Dati X2 si Y2, sau (daca X2/Y2 sunt goale) lungimea si unghiul.",
            "orizontala": "Y2 = Y1. Dati X2, sau lungimea (negativa = spre stanga).",
            "verticala": "X2 = X1. Dati Y2, sau lungimea (negativa = in jos)."}[k])

    def val(self, tab, key, required=True):
        s = self.vars[tab][key].get().strip()
        if not s:
            if required:
                raise ValueError(f"completati „{key}”")
            return None
        try:
            return calc(s)
        except ValueError as ex:
            raise ValueError(f"„{key}”: {ex}")

    def draw(self, tab):
        app = self.app
        msp = app.doc.modelspace()
        try:
            if tab == "Punct":
                x, y = self.val(tab, "X"), self.val(tab, "Y")
                app.add_point("point", x, y)
                txt = f"Punct ({x:g}; {y:g})"
            elif tab == "Linie":
                x1, y1 = self.val(tab, "X1"), self.val(tab, "Y1")
                kind = self.line_kind.get()
                if kind == "orizontala":
                    x2 = self.val(tab, "X2", False)
                    if x2 is None:
                        x2 = x1 + self.val(tab, "sau Lungime")
                    y2 = y1
                elif kind == "verticala":
                    y2 = self.val(tab, "Y2", False)
                    if y2 is None:
                        y2 = y1 + self.val(tab, "sau Lungime")
                    x2 = x1
                else:
                    x2, y2 = self.val(tab, "X2", False), self.val(tab, "Y2", False)
                    if x2 is None or y2 is None:
                        x2, y2 = polar(x1, y1, self.val(tab, "sau Lungime"), self.val(tab, "Unghi [°]"))
                if math.dist((x1, y1), (x2, y2)) < 1e-12:
                    raise ValueError("punctele coincid")
                app.add_entity(msp.add_line((x1, y1), (x2, y2)))
                txt = f"Linie ({x1:g}; {y1:g}) → ({x2:.7g}; {y2:.7g})"
            elif tab == "Cerc":
                xc, yc = self.val(tab, "Xc"), self.val(tab, "Yc")
                d = self.val(tab, "Diametru", False)
                r = d / 2 if d is not None else self.val(tab, "sau Raza")
                if r <= 0:
                    raise ValueError("raza trebuie > 0")
                app.add_entity(msp.add_circle((xc, yc), r))
                txt = f"Cerc centru ({xc:g}; {yc:g}) Ø{2 * r:g}"
            elif tab == "Arc":
                xc, yc, r = self.val(tab, "Xc"), self.val(tab, "Yc"), self.val(tab, "Raza")
                a1, a2 = self.val(tab, "Unghi start [°]"), self.val(tab, "Unghi final [°]")
                if r <= 0:
                    raise ValueError("raza trebuie > 0")
                app.add_entity(msp.add_arc((xc, yc), r, a1, a2))
                txt = f"Arc R{r:g} de la {a1:g}° la {a2:g}° (sens trigonometric)"
            elif tab == "Canal drept":
                x1, y1 = self.val(tab, "X1 centru capat"), self.val(tab, "Y1 centru capat")
                x2, y2 = self.val(tab, "X2 centru capat", False), self.val(tab, "Y2 centru capat", False)
                if x2 is None or y2 is None:
                    x2, y2 = polar(x1, y1, self.val(tab, "sau Lungime intre centre"), self.val(tab, "Unghi [°]"))
                w = self.val(tab, "Latime canal")
                v = slot_straight((x1, y1), (x2, y2), w)
                if isinstance(v, str):
                    raise ValueError(v)
                app.add_entity(msp.add_lwpolyline(v, format="xyb", close=True))
                txt = (f"Canal drept ({x1:g}; {y1:g}) → ({x2:.7g}; {y2:.7g}), latime {w:g}, "
                       f"lungime totala {math.dist((x1, y1), (x2, y2)) + w:.7g}")
            elif tab == "Canal pe cerc":
                xc, yc, r = self.val(tab, "Xc"), self.val(tab, "Yc"), self.val(tab, "Raza axei")
                a1, a2 = self.val(tab, "Unghi start [°]"), self.val(tab, "Unghi final [°]")
                w = self.val(tab, "Latime canal")
                if r <= 0:
                    raise ValueError("raza axei trebuie > 0")
                v = slot_arc((xc, yc), r, a1, a2, w)
                if isinstance(v, str):
                    raise ValueError(v)
                app.add_entity(msp.add_lwpolyline(v, format="xyb", close=True))
                txt = f"Canal pe cerc R{r:g}, de la {a1:g}° la {a2:g}° (sens trigonometric), latime {w:g}"
            else:
                x, y = self.val(tab, "X colt"), self.val(tab, "Y colt")
                w, h = self.val(tab, "Latime"), self.val(tab, "Inaltime")
                app.add_entity(msp.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], close=True))
                txt = f"Dreptunghi {w:g} × {h:g} din ({x:g}; {y:g})"
        except Exception as ex:
            self.msg.configure(text=f"Eroare: {ex}", foreground="#c00")
            return
        self.msg.configure(text=f"Desenat: {txt}   (Ctrl+Z in fereastra principala = anuleaza)",
                           foreground="#0a5")


class DxfCheckDialog(tk.Toplevel):
    """Verificare DXF (lista problemelor, aratate pe desen) si Curatare DXF (repararea problemelor bifate)."""

    def __init__(self, app, clean=False):
        super().__init__(app)
        self.app, self.clean = app, clean
        self.transient(app)
        self.geometry("760x560")
        self.res, self._art, self.report = {}, [], []
        self.fix = {k for k, _t, can, dflt, *_ in DXF_CHECKS if can and dflt}
        f = ttk.Frame(self, padding=8)
        f.pack(fill="both", expand=True)
        top = ttk.Frame(f)
        top.pack(fill="x")
        ttk.Label(top, text="Gol maxim intre capete care se unesc [mm]:").pack(side="left")
        self.gap = tk.StringVar(value=ro_num(DXF_GAP, 4))
        ge = ttk.Entry(top, textvariable=self.gap, width=8)
        ge.pack(side="left", padx=4)
        ge.bind("<Return>", lambda e: self.refresh())
        ttk.Button(top, text="Verifica din nou", command=self.refresh).pack(side="left", padx=6)
        self.head = ttk.Label(f, text="", font=("Segoe UI", 10, "bold"), padding=(0, 6))
        self.head.pack(anchor="w")
        cols = ("rep", "n", "info")
        self.tree = ttk.Treeview(f, columns=cols, height=12, selectmode="browse")
        self.tree.heading("#0", text="Problema")
        self.tree.heading("rep", text="Repara")
        self.tree.heading("n", text="Nr.")
        self.tree.heading("info", text="Detalii")
        self.tree.column("#0", width=330)
        self.tree.column("rep", width=60, anchor="center")
        self.tree.column("n", width=50, anchor="e")
        self.tree.column("info", width=270)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show_sel())
        self.tree.bind("<Button-1>", self.on_click, add="+")
        self.expl = tk.Text(f, height=6, wrap="word", font=("Segoe UI", 9), relief="solid", bd=1, background="#f6f8fb")
        self.expl.pack(fill="x", pady=(6, 0))
        bf = ttk.Frame(f)
        bf.pack(fill="x", pady=(8, 0))
        self.b_show = ttk.Button(bf, text="Arata pe desen", command=self.zoom_sel)
        self.b_show.pack(side="left")
        self.b_clean = ttk.Button(bf, text="Curata problemele bifate", command=self.apply)
        self.b_clean.pack(side="left", padx=6)
        ttk.Button(bf, text="Inchide", command=self.close).pack(side="right")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.set_mode(clean)
        self.refresh()

    def set_mode(self, clean):
        self.clean = clean
        self.title("Curatare DXF" if clean else "Verificare DXF")
        self.b_clean.configure(text="Curata problemele bifate" if clean else "Curatare DXF ...")

    def gap_value(self):
        try:
            g = calc(self.gap.get())
            if g < 0 or g > 10:
                raise ValueError
            return g
        except Exception:
            messagebox.showerror("Verificare DXF", "Golul maxim trebuie sa fie un numar intre 0 si 10 mm.", parent=self)
            return None

    def refresh(self):
        g = self.gap_value()
        if g is None or self.app.doc is None:
            return
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            self.res = dxf_check(self.app.doc, g)
        finally:
            self.config(cursor="")
        self.fill()

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        for k, title, can, *_ in DXF_CHECKS:
            if k not in self.res:
                continue
            r = self.res[k]
            mark = ("☑" if k in self.fix else "☐") if can else "-"
            self.tree.insert("", "end", iid=k, text=title, values=(mark, r["n"], r["info"]))
        if self.res:
            fixable = sum(1 for k in self.res if DXF_CHECK[k][2])
            self.head.configure(text=f"{len(self.res)} tipuri de probleme gasite ({fixable} se pot repara automat)",
                                foreground="#b00000")
        else:
            self.head.configure(text="Nu am gasit probleme: desenul este curat.", foreground="#1a7a1a")
        rep = "".join(f"✔ {t}\n" for _k, t in self.report)
        self.expl.configure(state="normal")
        self.expl.delete("1.0", "end")
        if rep:
            self.expl.insert("end", "Curatare facuta (Ctrl+Z = anuleaza):\n" + rep)
        elif self.res:
            self.expl.insert("end", "Alegeti o problema din lista: explicatia apare aici, iar elementele ei se "
                                    "coloreaza pe desen. " + ("Click in coloana Repara = bifeaza / debifeaza."
                                                             if self.clean else ""))
        self.expl.configure(state="disabled")
        self.clear_marks()

    def on_click(self, ev):
        if not self.clean or self.tree.identify_column(ev.x) != "#1":
            return
        k = self.tree.identify_row(ev.y)
        if not k or not DXF_CHECK[k][2]:
            return
        self.fix ^= {k}
        self.tree.set(k, "rep", "☑" if k in self.fix else "☐")

    def show_sel(self):
        s = self.tree.selection()
        if not s:
            return
        k = s[0]
        _k, title, can, _d, why, how = DXF_CHECK[k]
        self.expl.configure(state="normal")
        self.expl.delete("1.0", "end")
        self.expl.insert("end", f"{title}: {self.res[k]['info']}\n{why}\n")
        self.expl.insert("end", ("Curatarea: " + how) if can else "Nu se repara automat - verificati / corectati de mana.")
        self.expl.configure(state="disabled")
        self.mark(k)

    def clear_marks(self):
        for a in self._art:
            try:
                a.remove()
            except Exception:
                pass
        self._art = []
        try:
            self.app.canvas.draw_idle()
        except Exception:
            pass

    def _ent_xy(self, e):
        try:
            pr = profile_prims([e]) if e.dxftype() in GEOM_TYPES else []
            if pr:
                return [prim_xy(P) for P in pr]
            from ezdxf import bbox
            b = bbox.extents([e])
            if b.has_data:
                (x0, y0), (x1, y1) = (b.extmin.x, b.extmin.y), (b.extmax.x, b.extmax.y)
                return [([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0])]
        except Exception:
            pass
        return []

    def mark(self, k):
        self.clear_marks()
        r = self.res.get(k)
        if not r:
            return
        ax = self.app.ax
        for e in r["ents"][:3000]:
            for u, v in self._ent_xy(e):
                (ln,) = ax.plot(u, v, color="#e00000", lw=3, alpha=0.7, zorder=1e6)
                self._art.append(ln)
        if r["pts"]:
            (p,) = ax.plot([q[0] for q in r["pts"]], [q[1] for q in r["pts"]], "o", ms=14, mfc="none",
                           mec="#0050ff", mew=2.2, zorder=1e6 + 1)
            self._art.append(p)
        self.app.canvas.draw_idle()

    def zoom_sel(self):
        s = self.tree.selection()
        if not s or s[0] not in self.res:
            return
        r = self.res[s[0]]
        xs, ys = [p[0] for p in r["pts"]], [p[1] for p in r["pts"]]
        for e in ([] if xs else r["ents"][:3000]):            # cu puncte (goluri, capete): zoom pe puncte
            for u, v in self._ent_xy(e):
                xs += list(u)
                ys += list(v)
        if not xs:
            return
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        m = max(x1 - x0, y1 - y0, 2.0) * 0.15 + 1.0
        ax = self.app.ax
        ax.set_xlim(x0 - m, x1 + m)
        ax.set_ylim(y0 - m, y1 + m)
        self.app.update_grid()
        self.app.canvas.draw_idle()

    def apply(self):
        if not self.clean:
            self.set_mode(True)
            self.fill()
            return
        g = self.gap_value()
        if g is None or self.app.doc is None:
            return
        keys = [k for k in self.fix if k in self.res]
        if not keys:
            messagebox.showinfo("Curatare DXF", "Nu e bifata nicio problema care se poate repara.", parent=self)
            return
        app = self.app
        self.clear_marks()
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            removed, added, self.report = dxf_clean(app.doc, keys, g)
        finally:
            self.config(cursor="")
        if removed or added:
            app.added_dims.append(("replace", removed, added))
            app.modified = True
            app.collect_geometry()
            app.render(keep_view=True)
            app.update_info()
        app.set_status("Curatare DXF: " + "; ".join(t for _k, t in self.report) + ".  Ctrl+Z = anuleaza")
        self.res = dxf_check(app.doc, g)
        self.fill()

    def close(self):
        self.clear_marks()
        self.app.dxf_dialog = None
        self.destroy()


class ExportProfileDialog(tk.Toplevel):
    """Export DXF curat pentru masina (electroeroziune, laser, CNC): doar geometria profilului."""

    def __init__(self, app, ents, source):
        super().__init__(app)
        self.app, self.ents = app, ents
        self.title("Export profil DXF pentru masina")
        self.transient(app)
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=14)
        frm.pack(fill="both", expand=True)
        F = ("Segoe UI", 10)
        ttk.Label(frm, text=f"Se exporta: {source}", font=("Segoe UI", 11, "bold"),
                  foreground="#1f4e79").grid(row=0, column=0, columnspan=2, sticky="w")
        prims = profile_prims(ents)
        op = open_ends(prims)
        nL = sum(P[0] == "L" for P in prims)
        nA = sum(P[0] == "A" and not P[5] for P in prims)
        nC = sum(P[0] == "A" and P[5] for P in prims)
        ext = bbox.extents(ents)
        dims = f"{ext.size.x:.4f} x {ext.size.y:.4f} mm" if ext.has_data else "-"
        info = (f"{len(ents)} obiecte  ->  {nL} linii, {nA} arce, {nC} cercuri\n"
                f"Gabarit: {dims}\n"
                f"Contur: " + ("INCHIS - gata de prelucrare" if not op else
                               f"DESCHIS - {len(op)} capete libere (ex. X={op[0][0]:g} Y={op[0][1]:g})"))
        ttk.Label(frm, text=info, font=F, justify="left",
                  foreground="#0a5" if not op else "#b00").grid(row=1, column=0, columnspan=2, sticky="w",
                                                                  pady=(4, 10))
        ttk.Label(frm, text="Format DXF:", font=F).grid(row=2, column=0, sticky="w")
        self.ver = tk.StringVar(value="R12")
        vf = ttk.Frame(frm)
        vf.grid(row=2, column=1, sticky="w")
        ttk.Radiobutton(vf, text="R12 (AC1009) - compatibil cu orice masina", value="R12",
                        variable=self.ver, command=self.sync).pack(anchor="w")
        ttk.Radiobutton(vf, text="R2000 (AC1015)", value="R2000", variable=self.ver,
                        command=self.sync).pack(anchor="w")
        self.explode = tk.BooleanVar(value=True)
        self.cb = ttk.Checkbutton(frm, text="Descompune poliliniile in linii si arce (recomandat)",
                                  variable=self.explode)
        self.cb.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(frm, text="Se scriu doar LINE / ARC / CIRCLE pe stratul 0, coordonate exacte in mm,\n"
                            "fara cote, texte, axe, tabele, hasuri sau blocuri. Originea ramane cea din desen.\n"
                            "SPLINE / ELIPSE se aproximeaza cu linii (abatere max. 0,001 mm).",
                  foreground="#555", justify="left").grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
        b = ttk.Frame(frm)
        b.grid(row=5, column=0, columnspan=2, sticky="we", pady=(14, 0))
        ttk.Button(b, text="Salveaza DXF...", command=self.save).pack(side="left")
        ttk.Button(b, text="Renunta", command=self.destroy).pack(side="right")
        self.sync()
        self.grab_set()

    def sync(self):
        if self.ver.get() == "R12":
            self.explode.set(True)
            self.cb.state(["disabled"])
        else:
            self.cb.state(["!disabled"])

    def save(self):
        app = self.app
        if app.current_id:
            base = app.db.get(app.current_id)["cod"]
        else:
            base = os.path.splitext(os.path.basename(app.doc_path or "profil"))[0]
        p = filedialog.asksaveasfilename(parent=self, title="Salveaza profil DXF", initialdir=OUT,
                                         initialfile=f"{safe_name(base)}_profil.dxf",
                                         defaultextension=".dxf", filetypes=[("DXF", "*.dxf")])
        if not p:
            return
        try:
            st = write_machine_dxf(p, self.ents, self.ver.get(), self.explode.get())
        except Exception as ex:
            messagebox.showerror("Export profil", f"Eroare la salvare:\n{ex}", parent=self)
            return
        msg = (f"Salvat: {p}\n\n{st['LINE']} linii, {st['ARC']} arce, {st['CIRCLE']} cercuri"
               + (f", {st['LWPOLYLINE']} polilinii" if st["LWPOLYLINE"] else "")
               + f"\nGabarit {st['size'][0]:.4f} x {st['size'][1]:.4f} mm\n"
               + ("Contur inchis." if not st["open"] else f"ATENTIE: contur deschis ({len(st['open'])} capete libere)."))
        app.set_status(f"Profil exportat: {p}")
        messagebox.showinfo("Export profil", msg, parent=self)
        self.destroy()


def parse_positions(s):
    """'2, 4-6' -> {2, 4, 5, 6}"""
    out = set()
    for part in re.split(r"[,; ]+", s.strip()):
        if not part:
            continue
        m = re.fullmatch(r"(\d+)-(\d+)", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if b < a or b - a > 10000:
                raise ValueError(f"interval invalid „{part}”")
            out.update(range(a, b + 1))
        elif part.isdigit():
            out.add(int(part))
        else:
            raise ValueError(f"pozitie invalida „{part}”")
    return out


def fmt_positions(nums):
    """{2, 4, 5, 6} -> '2, 4-6'"""
    nums, out, i = sorted(nums), [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(str(nums[i]) if j == i else f"{nums[i]}-{nums[j]}")
        i = j + 1
    return ", ".join(out)


# ------------------------------------------------------------ cercuri tangente la linii
def _line_nd(L):
    """Linie (A, B) -> (n, d): normala unitara si n·X = d."""
    (ax_, ay_), (bx, by) = L
    dx, dy = bx - ax_, by - ay_
    ln = math.hypot(dx, dy)
    if ln < 1e-12:
        raise ValueError("linie de lungime zero")
    n = (-dy / ln, dx / ln)
    return n, n[0] * ax_ + n[1] * ay_


def _foot(c, L):
    n, d = _line_nd(L)
    s_ = n[0] * c[0] + n[1] * c[1] - d
    return (c[0] - s_ * n[0], c[1] - s_ * n[1])


def _pick_score(c, lines, picks):
    return sum(math.dist(_foot(c, L), k) for L, k in zip(lines, picks))


def circle_2lines_r(L1, L2, r, k1, k2):
    """Cerc de raza r tangent la dreptele L1, L2; se alege solutia cu punctele de tangenta cele mai
    apropiate de punctele de click k1, k2.  -> (centru, [punctele de tangenta]) sau mesaj de eroare."""
    if r <= 0:
        return "raza trebuie sa fie > 0"
    (n1, d1), (n2, d2) = _line_nd(L1), _line_nd(L2)
    det = n1[0] * n2[1] - n1[1] * n2[0]
    cands = []
    if abs(det) < 1e-12:                                    # linii paralele
        if n1[0] * n2[0] + n1[1] * n2[1] < 0:
            n2, d2 = (-n2[0], -n2[1]), -d2
        D = abs(d2 - d1)
        if D < 1e-12:
            return "liniile sunt suprapuse"
        if abs(D - 2 * r) > 1e-9 * max(1.0, D):
            return f"liniile sunt paralele: raza trebuie sa fie jumatate din distanta, R = {D / 2:.6f}"
        dm = (d1 + d2) / 2
        u = (-n1[1], n1[0])
        m = ((k1[0] + k2[0]) / 2, (k1[1] + k2[1]) / 2)
        t = u[0] * m[0] + u[1] * m[1]
        cands = [(u[0] * t + n1[0] * dm, u[1] * t + n1[1] * dm)]
    else:
        for s1 in (1, -1):
            for s2 in (1, -1):
                e1, e2 = d1 + s1 * r, d2 + s2 * r
                cands.append(((e1 * n2[1] - n1[1] * e2) / det, (n1[0] * e2 - e1 * n2[0]) / det))
    c = min(cands, key=lambda q: _pick_score(q, (L1, L2), (k1, k2)))
    return c, [_foot(c, L1), _foot(c, L2)]


def circle_3lines(L1, L2, L3, k1, k2, k3):
    """Cerc tangent la 3 drepte (inscris sau exinscris), ales dupa punctele de click.
    -> (centru, raza, [punctele de tangenta]) sau mesaj de eroare."""
    Ls, ks = (L1, L2, L3), (k1, k2, k3)
    nd = [_line_nd(L) for L in Ls]
    cands = []
    for s2 in (1, -1):
        for s3 in (1, -1):
            sg = (1, s2, s3)
            M_ = [[nd[i][0][0], nd[i][0][1], -sg[i]] for i in range(3)]
            b = [nd[i][1] for i in range(3)]
            for flip in (1, -1):                              # r > 0 pentru una din orientari
                A = [[row[0], row[1], row[2] * flip] for row in M_]
                det = (A[0][0] * (A[1][1] * A[2][2] - A[1][2] * A[2][1])
                       - A[0][1] * (A[1][0] * A[2][2] - A[1][2] * A[2][0])
                       + A[0][2] * (A[1][0] * A[2][1] - A[1][1] * A[2][0]))
                if abs(det) < 1e-12:
                    continue

                def cram(col):
                    B = [row[:] for row in A]
                    for i in range(3):
                        B[i][col] = b[i]
                    return (B[0][0] * (B[1][1] * B[2][2] - B[1][2] * B[2][1])
                            - B[0][1] * (B[1][0] * B[2][2] - B[1][2] * B[2][0])
                            + B[0][2] * (B[1][0] * B[2][1] - B[1][1] * B[2][0])) / det
                cx, cy, r = cram(0), cram(1), cram(2)
                if r > 1e-9:
                    cands.append(((cx, cy), r))
    if not cands:
        return "nu exista cerc tangent la cele 3 linii (sunt paralele sau trec prin acelasi punct)"
    c, r = min(cands, key=lambda q: _pick_score(q[0], Ls, ks))
    return c, r, [_foot(c, L) for L in Ls]


class TanCircleDialog(tk.Toplevel):
    """Raza cercului tangent la 2 linii; previzualizare in timp real."""

    def __init__(self, app, L1, L2, k1, k2):
        super().__init__(app)
        self.app, self.L, self.k = app, (L1, L2), (k1, k2)
        self.title("Cerc tangent la 2 linii")
        self.transient(app)
        self.resizable(False, False)
        self._art = []
        f = ttk.Frame(self, padding=10)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="Raza:").grid(row=0, column=0, sticky="w")
        self.v = tk.StringVar(value=f"{app.tc_r:g}" if getattr(app, "tc_r", None) else "")
        self.e = ttk.Entry(f, textvariable=self.v, width=16)
        self.e.grid(row=0, column=1, padx=6)
        self.kind = tk.StringVar(value="R")
        ttk.Radiobutton(f, text="raza", value="R", variable=self.kind, command=self.refresh).grid(row=0, column=2)
        ttk.Radiobutton(f, text="diametru", value="D", variable=self.kind,
                        command=self.refresh).grid(row=0, column=3)
        self.msg = ttk.Label(f, text="", foreground="#06c", wraplength=330, justify="left")
        self.msg.grid(row=1, column=0, columnspan=4, sticky="w", pady=(6, 0))
        bf = ttk.Frame(f)
        bf.grid(row=2, column=0, columnspan=4, sticky="e", pady=(8, 0))
        ttk.Button(bf, text="Deseneaza", command=self.apply).pack(side="left", padx=4)
        ttk.Button(bf, text="Renunta", command=self.close).pack(side="left")
        self.e.bind("<Return>", lambda ev: self.apply())
        self.bind("<Escape>", lambda ev: self.close())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.v.trace_add("write", lambda *a: self.refresh())
        try:
            px, py = app.winfo_pointerxy()
            self.geometry(f"+{px + 20}+{py + 20}")
        except Exception:
            pass
        self.refresh()
        self.e.focus_set()
        self.e.select_range(0, "end")

    def result(self):
        r = calc(self.v.get())
        if self.kind.get() == "D":
            r /= 2
        res = circle_2lines_r(*self.L, r, *self.k)
        if isinstance(res, str):
            raise ValueError(res)
        return r, res

    def _clear(self):
        for a in self._art:
            try:
                a.remove()
            except Exception:
                pass
        self._art = []

    def refresh(self):
        self._clear()
        ax = self.app.ax
        for L in self.L:
            (ln,) = ax.plot([L[0][0], L[1][0]], [L[0][1], L[1][1]], color="#ff8c00", lw=2.5, zorder=1e6)
            self._art.append(ln)
        try:
            if not self.v.get().strip():
                raise ValueError("tastati raza")
            r, (c, tps) = self.result()
            t = np.linspace(0, 2 * np.pi, 120)
            (ln,) = ax.plot(c[0] + r * np.cos(t), c[1] + r * np.sin(t), "--", color="#0070ff", lw=1.3, zorder=1e6)
            (pt,) = ax.plot([q[0] for q in tps] + [c[0]], [q[1] for q in tps] + [c[1]], "o", ms=5,
                            color="#c00000", zorder=1e6 + 1)
            self._art += [ln, pt]
            self.msg.config(foreground="#06c", text=f"Centru X = {c[0]:.6f}  Y = {c[1]:.6f}   R = {r:.6f}")
        except ValueError as ex:
            self.msg.config(foreground="#c00", text=str(ex))
        self.app.canvas.draw_idle()

    def apply(self):
        try:
            r, (c, tps) = self.result()
        except ValueError as ex:
            self.msg.config(foreground="#c00", text=str(ex))
            return
        self._clear()
        self.app.tc_r = r
        self.app.add_entity(self.app.doc.modelspace().add_circle(c, r))
        self.app.set_status(f"Cerc tangent la 2 linii: centru ({c[0]:.6f}; {c[1]:.6f}), R = {r:.6f}.  "
                            + MODE_HINT["circ2t"])
        self.app.tc_dialog = None
        self.destroy()

    def close(self):
        self._clear()
        self.app.canvas.draw_idle()
        self.app.tc_dialog = None
        self.app.set_status(MODE_HINT["circ2t"])
        self.destroy()


# ------------------------------------------------------------ POCKET (golire cu insule)
POCKET_LAYER = "POCKET"
POCKET_MIN_GAP = 0.1          # distanta minima intre doua portiuni diferite ale traseului [mm] (cerinta atelier)


def _negligible(g):
    """Rest de material neglijabil: mai subtire de 0,01 mm (urme ale aproximarii)."""
    return g.is_empty or g.buffer(-0.005).is_empty


def _separate(G, h, qs=32, opening=True):
    """Zona G micsorata astfel incat marginile ei sa nu se apropie sub 2h:
    - deschidere (eroziune + dilatare cu h): dispar partile mai inguste de 2h; laturile drepte raman exacte;
    - la strangulari (doua margini diferite mai apropiate de 2h) zona se retrage LOCAL in jurul locului."""
    from shapely.ops import unary_union
    q = 8
    if opening:                                  # nu si la trecerea de langa perete: colturile raman exacte
        G = G.buffer(-h * 1.05, quad_segs=q).buffer(h * 1.05, quad_segs=q)
    for _it in range(3):
        if G.is_empty:
            return G
        rings = []
        for p_ in getattr(G, "geoms", [G]):
            if p_.geom_type == "Polygon":
                rings.append(p_.exterior)
                rings += list(p_.interiors)
        close = []
        for a in range(len(rings)):
            for b in range(a + 1, len(rings)):
                if rings[a].distance(rings[b]) < 2 * h - 1e-9:
                    z = rings[a].buffer(2 * h, quad_segs=q).intersection(rings[b].buffer(2 * h, quad_segs=q))
                    if not z.is_empty:
                        close.append(z)
        if not close:
            break
        G = G.difference(unary_union(close).buffer(h, quad_segs=q))
        G = G.buffer(-h * 0.5, quad_segs=q).buffer(h * 0.5, quad_segs=q)
    return G


def path_clearance(path, skip=2.0):
    """Cea mai mica distanta intre doua portiuni ale traseului aflate la peste `skip` mm una de alta
    de-a lungul traseului (adica treceri / legaturi diferite, nu segmente vecine)."""
    from shapely.geometry import LineString
    from shapely.strtree import STRtree
    if len(path) < 3:
        return float("inf")
    segs, cum = [], [0.0]
    for a, b in zip(path, path[1:]):
        segs.append(LineString([a, b]))
        cum.append(cum[-1] + math.dist(a, b))
    tree = STRtree(segs)
    best = float("inf")
    for i, sg in enumerate(segs):
        for j in tree.query(sg.buffer(POCKET_MIN_GAP * 2)):
            j = int(j)
            if j <= i or cum[j] - cum[i + 1] < skip:
                continue
            d = sg.distance(segs[j])
            if d < best:
                best = d
    return best


def segs_ring(segs, tol=0.001):
    """Lant inchis orientat -> lista de puncte (arcele aproximate cu abatere <= tol)."""
    pts = []
    for g in segs:
        pts.append(tuple(g["s"]))
        if g["k"] == "A":
            th = _arc_theta(g)
            R = g["R"]
            da = 2 * math.acos(max(-1.0, 1 - tol / R)) if R > tol else th
            n = max(2, int(math.ceil(th / max(da, 1e-6))))
            a0 = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0])
            sg = 1 if g["ccw"] else -1
            for k in range(1, n):
                u = a0 + sg * th * k / n
                pts.append((g["c"][0] + R * math.cos(u), g["c"][1] + R * math.sin(u)))
    return pts


def circle_ring(c, R, tol=0.001):
    da = 2 * math.acos(max(-1.0, 1 - tol / R)) if R > tol else math.pi / 2
    n = max(16, int(math.ceil(2 * math.pi / da)))
    return [(c[0] + R * math.cos(2 * math.pi * k / n), c[1] + R * math.sin(2 * math.pi * k / n)) for k in range(n)]


def closed_contours(ents):
    """Entitatile de profil -> [(lista_entitati, inel_puncte)] doar pentru contururile INCHISE."""
    out, seen = [], set()
    cand = [e for e in ents if e.dxftype() in ("LINE", "ARC", "LWPOLYLINE", "POLYLINE")]
    for e in ents:
        if e.dxftype() == "CIRCLE":
            out.append(([e], circle_ring((e.dxf.center.x, e.dxf.center.y), e.dxf.radius)))
    for e in cand:
        if id(e) in seen:
            continue
        ch = chain_of(e, cand)
        seen.update(id(o) for o in ch)
        try:
            prims = [P for o in ch for P in ent_prims(o)]
        except Exception:
            continue
        full = [P for P in prims if P[0] == "A" and P[5]]
        for P in full:                                   # arc complet (din polilinie cu 2 semicercuri etc.)
            out.append((ch, circle_ring(P[1], P[2])))
        prims = [P for P in prims if not (P[0] == "A" and P[5])]
        if not prims:
            continue
        res = order_segments(prims)
        if res and res[1]:
            out.append((ch, segs_ring(res[0])))
    return out


def pocket_region(outer_ring, island_rings):
    """Zona de golit: conturul exterior minus insulele (shapely)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from shapely.validation import make_valid
    outer = make_valid(Polygon(outer_ring))
    isl = [make_valid(Polygon(r)) for r in island_rings]
    return outer.difference(unary_union(isl)) if isl else outer


def _rings_of(geom):
    """Toate inelele (exterior + interioare) ale unei geometrii (Multi)Polygon, ca liste de puncte."""
    out = []
    polys = getattr(geom, "geoms", [geom])
    for p in polys:
        if p.is_empty or p.geom_type != "Polygon":
            continue
        out.append(list(p.exterior.coords))
        out += [list(i.coords) for i in p.interiors]
    return out


def _ring_rec(coords, level):
    """Inel inchis -> structura cu lungimi cumulate (pentru deplasari pe arc)."""
    from shapely.geometry import LineString
    pts = [tuple(map(float, p)) for p in coords]
    if math.dist(pts[0], pts[-1]) > 1e-12:
        pts.append(pts[0])
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.dist(a, b))
    return {"pts": pts, "cum": cum, "L": cum[-1], "lv": level, "ls": LineString(pts)}


def _ring_at(R, s):
    """Punctul de pe inel la pozitia s (mm, in sensul coordonatelor), cu indexul segmentului."""
    L = R["L"]
    s %= L
    cum = R["cum"]
    import bisect
    i = min(max(bisect.bisect_right(cum, s) - 1, 0), len(cum) - 2)
    t = (s - cum[i]) / max(cum[i + 1] - cum[i], 1e-300)
    a, b = R["pts"][i], R["pts"][i + 1]
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), i


def _ring_walk(R, s0, length, d):
    """Punctele inelului de la pozitia s0, mergand `length` mm in sensul d (+1 / -1). Include capetele."""
    import bisect
    L, cum, pts = R["L"], R["cum"], R["pts"]
    if d < 0:
        rev = {"pts": pts[::-1], "cum": [L - c for c in cum[::-1]], "L": L}
        return _ring_walk(rev, L - (s0 % L), length, 1)
    n = len(pts) - 1
    s = s0 % L
    e = s + max(length, 0.0)
    out = [_ring_at(R, s)[0]]
    k = bisect.bisect_right(cum, s)
    while k < 3 * n + 3:
        pos = cum[k % n] + (k // n) * L
        if pos >= e - 1e-12:
            break
        if pos > s + 1e-12:
            out.append(pts[k % n])
        k += 1
    out.append(_ring_at(R, e)[0])
    return out


def _tangent(R, s, d):
    a, _ = _ring_at(R, s - 1e-4 * d)
    b, _ = _ring_at(R, s + 1e-4 * d)
    v = (b[0] - a[0], b[1] - a[1])
    n = math.hypot(*v) or 1.0
    return (v[0] / n, v[1] / n)


def _prune_rings(rings, reach, r, gaps, qs, tolA):
    """Elimina trecerile marginale (capete de ramura) a caror zona e deja curatata de trecerile vecine."""
    from shapely.ops import unary_union
    from shapely.strtree import STRtree
    n = len(rings)
    tree = STRtree([R["ls"] for R in rings])
    adj = [set() for _ in range(n)]
    for i, R in enumerate(rings):
        if R["lv"] >= len(gaps):
            continue
        g_ = gaps[R["lv"]] * 1.08 + 1e-6
        for j in tree.query(R["ls"].buffer(g_)):
            j = int(j)
            if rings[j]["lv"] == R["lv"] + 1 and R["ls"].distance(rings[j]["ls"]) <= g_:
                adj[i].add(j)
                adj[j].add(i)
    cover = [R["ls"].buffer(r, quad_segs=qs) for R in rings]
    gone = set()
    for _pass in range(6):
        changed = False
        for i in sorted(range(n), key=lambda q: rings[q]["L"]):
            if i in gone or len(adj[i] - gone) > 1 or len(gone) >= n - 1:
                continue
            near = [int(j) for j in tree.query(cover[i].buffer(r)) if int(j) != i and int(j) not in gone]
            if not near:
                continue
            rest = cover[i].intersection(reach).difference(unary_union([cover[j] for j in near]).buffer(1e-7))
            parts = [g for g in getattr(rest, "geoms", [rest]) if not _negligible(g) and g.area > tolA * 0.25]
            if not parts:
                gone.add(i)
                changed = True
        if not changed:
            break
    return [R for i, R in enumerate(rings) if i not in gone]


def pocket_paths(region, D, step, stock=0.0, fix=True, qs=64):
    res = _pocket_paths(region, D, step, stock, fix, qs)
    if not isinstance(res, str):
        res["clearance"] = min((path_clearance(p) for p in res["paths"]), default=float("inf"))
    return res


def _pocket_paths(region, D, step, stock=0.0, fix=True, qs=64):
    """Golire prin offseturi succesive (contur paralel), ca O SINGURA polilinie deschisa, continua si fara
    auto-intersectii: trecerile formeaza un arbore (vecine = la un pas distanta); se porneste din cea mai
    adanca, ramurile laterale se parcurg ca ocoluri dus-intors (legaturi paralele, sens opus), iesirea spre
    exterior fara intoarcere.  fix = daca ramane material, pasul se micsoreaza uniform pana se curata tot.
    -> dict sau mesaj de eroare."""
    from shapely.ops import unary_union
    r = D / 2.0
    if D <= 0 or step <= 0:
        return "diametrul sculei si pasul trebuie sa fie > 0"
    C = region.buffer(-(r + stock + 0.003), quad_segs=qs)
    if C.is_empty or C.area < 1e-9:
        return "scula nu incape in zona de golit (diametru prea mare sau adaos prea mare)"
    reach = C.buffer(r, quad_segs=qs)
    tolA = (0.002 * D) ** 2
    def run(st):
        res = _pocket_once(C, reach, r, st, qs, tolA)
        if not isinstance(res, str):
            res["step_used"] = st
        return res

    res = run(step)
    if isinstance(res, str) or res["cleared"] or not fix:
        return res
    # strategia 1: pasul cerut + treceri intregi intermediare doar intre nivelurile unde ramane material
    refined = None
    dl = list(res["dists"])
    cur = res
    for _it in range(8):
        add = set()
        for g in cur["residual"]:
            pt = g.representative_point()
            t = C.boundary.distance(pt) if C.contains(pt) else 0.0
            k = max([q for q in range(len(dl)) if dl[q] <= t + 1e-9], default=0)
            nxt = dl[k + 1] if k + 1 < len(dl) else max(t, dl[k] + 1e-6)
            mid = (dl[k] + nxt) / 2 if nxt - dl[k] > 0.02 * D else None
            if mid is not None and all(abs(mid - q) > 1e-6 for q in dl):
                add.add(round(mid, 9))
        if not add:
            break
        dl = sorted(set(dl) | add)
        cur = _pocket_once(C, reach, r, step, qs, tolA, dists=dl)
        if isinstance(cur, str):
            break
        cur["step_used"] = step
        cur["refined"] = len(dl) - res["levels"]
        if cur["cleared"]:
            refined = cur
            break
    # pasul cerut lasa material: se cauta CEL MAI MARE pas care curata tot (mai putine treceri = traseu scurt)
    hi, lo, best = step, None, res
    s_try = step
    while lo is None and s_try > max(0.05 * D, 2 * POCKET_MIN_GAP):
        s_try *= 0.85
        r2 = run(s_try)
        if isinstance(r2, str):
            return r2
        if r2["cleared"]:
            lo, best = s_try, r2
        else:
            hi = s_try
    if lo is None:
        return refined or best
    for _it in range(6):                         # injumatatire intre ultimul pas bun si primul prea mare
        if hi - lo < 0.01 * step:
            break
        mid = (lo + hi) / 2
        r2 = run(mid)
        if isinstance(r2, str):
            break
        if r2["cleared"]:
            lo, best = mid, r2
        else:
            hi = mid
    if refined is not None and refined["length"] <= best["length"]:
        return refined                            # mai scurt: pasul cerut + cateva treceri intermediare
    return best


def _pocket_once(C, reach, r, step, qs, tolA, prune=True, dists=None):
    from shapely.geometry import LineString, Point
    from shapely.ops import unary_union, nearest_points
    from shapely.strtree import STRtree
    if dists is None:                            # distante uniforme: 0, pas, 2*pas, ...
        dists, k = [], 0
        while True:
            Ck = C if k == 0 else C.buffer(-k * step, quad_segs=qs)
            if Ck.is_empty or Ck.area < 1e-12:
                break
            dists.append(k * step)
            k += 1
            if k > 5000:
                return "prea multe treceri (pas prea mic fata de piesa)"
    rings, used_d = [], []
    for d_ in dists:
        Ck = C if d_ == 0 else C.buffer(-d_, quad_segs=qs)
        if Ck.is_empty or Ck.area < 1e-12:
            break
        Ck = _separate(Ck, POCKET_MIN_GAP / 2, qs, opening=d_ > 0)
        if Ck.is_empty or Ck.area < 1e-12:
            continue
        lv = len(used_d)
        used_d.append(d_)
        for co in _rings_of(Ck):
            if len(co) >= 4:
                R_ = _ring_rec(co, lv)
                if R_["L"] >= 8 * POCKET_MIN_GAP:    # inele minuscule: zona lor o curata trecerile vecine
                    rings.append(R_)
    dists = used_d
    levels = len(dists)
    gaps = [dists[q + 1] - dists[q] for q in range(len(dists) - 1)] or [step]
    step = max(gaps)                             # toleranta pentru legaturi = cel mai mare pas folosit
    if not rings:
        return "nu s-a putut genera traiectoria"
    all_rings = list(rings)
    if prune and len(rings) > 1:
        rings = _prune_rings(rings, reach, r, gaps, qs, tolA)
    n = len(rings)
    tree = STRtree([R["ls"] for R in rings])
    Cok = C.buffer(1e-6)
    # vecini: niveluri consecutive, la ~un pas distanta
    adj = [[] for _ in range(n)]
    for i, R in enumerate(rings):
        if R["lv"] >= len(gaps) or levels < 2:
            continue
        g_ = gaps[R["lv"]] * 1.08 + 1e-6
        for j in tree.query(R["ls"].buffer(g_)):
            j = int(j)
            if rings[j]["lv"] == R["lv"] + 1 and R["ls"].distance(rings[j]["ls"]) <= g_:
                adj[i].append(j)
                adj[j].append(i)

    placed = []                                  # legaturile deja puse

    GAP = POCKET_MIN_GAP                         # distanta minima a unei legaturi fata de alte treceri

    def link_ok(p, q, own=(), extra=()):
        """Legatura dreapta p-q: in zona permisa, nu taie trecerile proprii (i, c) decat in capete si sta
        la cel putin GAP de toate celelalte treceri (si la strangulari, unde doua treceri aproape se ating)."""
        Lq = math.dist(p, q)
        if Lq < 1e-9:
            return True
        seg = LineString([p, q])
        if not Cok.contains(seg):
            return False
        f = min(2e-4 / Lq, 0.25)
        a = (p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f)
        b = (p[0] + (q[0] - p[0]) * (1 - f), p[1] + (q[1] - p[1]) * (1 - f))
        inner = LineString([a, b])
        for j in tree.query(seg.buffer(GAP)):
            j = int(j)
            if j in own:
                if rings[j]["ls"].intersects(inner):
                    return False
            elif rings[j]["ls"].distance(seg) < GAP:
                return False
        for o in list(placed) + list(extra):
            if o.distance(seg) < GAP - 1e-9:
                return False
        return True

    def put(p, q):
        if math.dist(p, q) > 1e-9:
            placed.append(LineString([p, q]))

    visited = [False] * n
    links = []                                   # pentru verificarea finala

    def delta(R):
        # portiunea sarita la capatul unei treceri (intre legatura de dus si cea de intors): foarte mica,
        # ca sa nu ramana material langa pereti; legaturile raman paralele, fara sa se atinga
        # legaturile dus / intors ale unui ocol stau la ~0,35 mm una de alta (minim 0,3 mm intre treceri)
        return min(POCKET_MIN_GAP * 1.15, R["L"] / 6.0)

    def plan_attach(i, s_entry, d, c, used):
        """Punct de plecare pe inelul i (pozitie u de la intrare, in sensul d) spre inelul c."""
        R, Q = rings[i], rings[c]
        dl = delta(R)
        L = R["L"]
        cands = []
        pA, pB = nearest_points(R["ls"], Q["ls"])
        sA = R["ls"].project(pA)
        cands.append(sA)
        m = max(8, int(L / max(step * 0.25, 1e-3)))
        cands += [L * t / m for t in range(m)]
        found = []
        for sa in cands:
            u = ((sa - s_entry) * d) % L
            if u < dl * 1.5 or u > L - dl * 3.5:
                continue
            if any(abs(u - v) < dl * 3 for v in used):
                continue
            A, _ = _ring_at(R, sa)
            B = nearest_points(Point(A), Q["ls"])[1]
            dist = math.dist(A, (B.x, B.y))
            if dist > step * 1.3 + 1e-6:
                continue
            found.append((dist, u, sa, A, (B.x, B.y)))
        found.sort(key=lambda t: t[0])
        return [t[1:] for t in found[:40]]

    def visit(i, s_entry, d, ret, dl_end=None):
        """Parcurge inelul i de la s_entry in sensul d; ret = se intoarce la parinte (ocol) sau nu (iesire)."""
        R = rings[i]
        visited[i] = True
        L, dl = R["L"], delta(R)
        end_u = L - (dl_end if dl_end is not None else dl)
        kids = [c for c in adj[i] if not visited[c]]
        for c in kids:
            visited[c] = True                     # revendicate de acest inel
        exit_c = None
        if not ret and kids:
            pend, _ = _ring_at(R, s_entry + d * end_u)
            # iesirea: inelul vecin cel mai apropiat de capatul parcurgerii, preferabil spre exterior
            cand = sorted(kids, key=lambda c: (rings[c]["lv"] >= R["lv"], rings[c]["ls"].distance(Point(pend))))
            for c in cand:
                B = nearest_points(Point(pend), rings[c]["ls"])[1]
                if math.dist(pend, (B.x, B.y)) <= step * 1.3 + 1e-6 and link_ok(pend, (B.x, B.y), own=(i, c)):
                    exit_c = (c, (B.x, B.y))
                    break
        exc, used = [], []
        if exit_c:
            put(_ring_at(R, s_entry + d * end_u)[0], exit_c[1])
        for c in kids:
            if exit_c and c == exit_c[0]:
                continue
            ok = None
            Q = rings[c]
            for (u, sa, A, B) in plan_attach(i, s_entry, d, c, used):
                sB = Q["ls"].project(Point(B))
                tA = _tangent(R, sa, d)
                tq = _tangent(Q, sB, 1)
                dq = -1 if tq[0] * tA[0] + tq[1] * tA[1] > 0 else 1
                Bend, _ = _ring_at(Q, sB + dq * (Q["L"] - delta(Q)))
                A2, _ = _ring_at(R, sa + d * delta(R))
                if not link_ok(A, B, own=(i, c)):
                    continue
                if not link_ok(Bend, A2, own=(i, c), extra=[LineString([A, B])] if math.dist(A, B) > 1e-9 else []):
                    continue
                ok = (u, sa, A, B, sB, dq, Bend, A2)
                break
            if ok is None:
                visited[c] = False                # nu se poate de aici - ramane pentru alt inel
                continue
            put(ok[2], ok[3]); put(ok[6], ok[7])
            used.append(ok[0])
            exc.append((ok, c))
        exc.sort(key=lambda t: t[0][0])
        out = []
        u_prev = 0.0
        for (u, sa, A, B, sB, dq, Bend, A2), c in exc:
            # sensul copilului e opus parintelui in punctul de legatura -> legaturile dus/intors sunt paralele
            out += _ring_walk(R, s_entry + d * u_prev, u - u_prev, d)
            out += visit(c, sB, dq, True)
            u_prev = u + delta(R)
        out += _ring_walk(R, s_entry + d * u_prev, end_u - u_prev, d)
        if ret:
            return out
        if exit_c:
            c, B = exit_c
            Q = rings[c]
            sB = Q["ls"].project(Point(B))
            out += visit(c, sB, d, False)
        return out

    # start: inelul cel mai adanc; capatul parcurgerii langa iesire
    root = max(range(n), key=lambda i: (rings[i]["lv"], -rings[i]["L"]))
    Rr = rings[root]
    # la intrare: capatul primei treceri sta la ~3 x distanta minima de punctul de start
    dl = min(max(delta(Rr), 3 * POCKET_MIN_GAP), Rr["L"] / 4.0)
    s0 = 0.0
    outs = [c for c in adj[root]]
    if outs:
        c = min(outs, key=lambda c: Rr["ls"].distance(rings[c]["ls"]))
        pA = nearest_points(Rr["ls"], rings[c]["ls"])[0]
        s0 = Rr["ls"].project(pA) + dl            # parcurgerea se termina in pA
    paths = [visit(root, s0, 1, False, dl_end=dl)]
    # inele ramase nevizitate (neconectabile): drumuri separate (retrageri)
    while not all(visited):
        i = max((j for j in range(n) if not visited[j]), key=lambda j: rings[j]["lv"])
        paths.append(visit(i, 0.0, 1, False))

    def clean(p):
        q = [p[0]]
        for x in p[1:]:
            if math.dist(x, q[-1]) > 1e-7:
                q.append(x)
        return q
    paths = [clean([(round(x, 9) + 0.0, round(y, 9) + 0.0) for x, y in p]) for p in paths]
    cut = unary_union([LineString(p).buffer(r, quad_segs=qs) for p in paths if len(p) > 1])
    rest = reach.difference(cut.buffer(1e-7))
    rest = [g for g in getattr(rest, "geoms", [rest]) if not _negligible(g) and g.area > tolA]
    simple = all(LineString(p).is_simple for p in paths if len(p) > 1)
    clear_min = None                              # se calculeaza o singura data, pentru rezultatul final
    if len(paths) > 1:
        from shapely.geometry import MultiLineString
        simple = simple and MultiLineString(paths).is_simple
    if rest and prune and n < len(all_rings):
        return _pocket_once(C, reach, r, step, qs, tolA, prune=False, dists=dists)   # siguranta
    return {"paths": paths, "cleared": not rest, "residual_area": sum(g.area for g in rest), "residual": rest,
            "levels": levels, "extra": 0, "pruned": len(all_rings) - n, "dists": dists, "length": sum(LineString(p).length for p in paths if len(p) > 1),
            "retracts": len(paths) - 1, "simple": simple, "loops": n, "reach": reach, "C": C,
            "clearance": clear_min}


# ------------------------------------------------------------ FREZARE TROCOIDALA
TROC_LAYER = "TROCOIDAL"
TROC_SIDES_CLOSED = ["exterior", "interior", "centrat pe profil"]
TROC_SIDES_OPEN = ["stanga", "dreapta", "centrat pe profil"]


def profile_line(segs, closed):
    """Lant orientat -> lista de puncte (arcele aproximate fin); la lant inchis primul punct se repeta."""
    pts = segs_ring(segs)
    pts.append(tuple(segs[-1]["e"]) if not closed else pts[0])
    return pts


def troc_base(pts, closed, side, offset, qs=64):
    """Linia de mijloc a canalului: profilul deplasat cu `offset` pe partea aleasa (shapely, colturi rotunde).
    -> (lista puncte, inchis) sau mesaj."""
    from shapely.geometry import Polygon, LineString
    from shapely.validation import make_valid
    if side.startswith("centrat") or offset <= 1e-12:
        return list(pts), closed
    if closed:
        P = make_valid(Polygon(pts[:-1]))
        G = P.buffer(offset if side == "exterior" else -offset, quad_segs=qs)
        if G.is_empty:
            return "profilul e prea mic pentru un canal interior de aceasta latime"
        polys = list(getattr(G, "geoms", [G]))
        if len(polys) != 1 or polys[0].geom_type != "Polygon":
            return "canalul interior se rupe in mai multe bucati (profil prea ingust) - micsorati latimea"
        ring = list(polys[0].exterior.coords)
        # acelasi sens de parcurgere ca profilul (sensul trigonometric al poligonului initial)
        if (Polygon(ring).exterior.is_ccw) != (Polygon(pts[:-1]).exterior.is_ccw):
            ring = ring[::-1]
        return ring, True
    L = LineString(pts)
    off = L.offset_curve(offset if side == "stanga" else -offset, quad_segs=qs, join_style="round")
    if off.is_empty:
        return "nu se poate deplasa profilul deschis cu aceasta latime"
    if off.geom_type == "MultiLineString":
        off = max(off.geoms, key=lambda g: g.length)
    co = list(off.coords)
    # shapely 2 pastreaza sensul liniei; ne asiguram ca incepe langa inceputul profilului
    if math.dist(co[-1], pts[0]) < math.dist(co[0], pts[0]):
        co = co[::-1]
    return co, False


def trochoid(base, closed, rho, pitch, ccw=True, tol=0.005):
    """Traiectoria trocoidala: bucle de raza rho al caror centru avanseaza cu `pitch` pe bucla de-a lungul
    liniei `base`. Intrare si iesire unice (o singura polilinie). -> (puncte, nr_bucle)."""
    cum = [0.0]
    for a, b in zip(base, base[1:]):
        cum.append(cum[-1] + math.dist(a, b))
    Lb = cum[-1]
    import bisect

    def at(s):
        if closed:
            s %= Lb
        s = min(max(s, 0.0), Lb)
        i = min(max(bisect.bisect_right(cum, s) - 1, 0), len(base) - 2)
        t = (s - cum[i]) / max(cum[i + 1] - cum[i], 1e-300)
        a, b = base[i], base[i + 1]
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

    def tangent(s):
        w = max(rho, pitch, 0.05)                      # tangenta netezita pe o fereastra ~ raza buclei
        if closed:
            a, b = at(s - w), at(s + w)
        else:
            a, b = at(max(s - w, 0)), at(min(s + w, Lb))
        v = (b[0] - a[0], b[1] - a[1])
        n = math.hypot(*v) or 1.0
        return (v[0] / n, v[1] / n)

    nloops = max(1, int(math.ceil(Lb / pitch)))
    da = 2 * math.acos(max(-1.0, 1 - tol / rho)) if rho > tol else math.pi / 8
    per = max(24, int(math.ceil(2 * math.pi / da)))
    sg = 1 if ccw else -1
    out = []
    total = nloops * per
    for k in range(total + 1):
        t = 2 * math.pi * k / per
        s = Lb * k / total
        c = at(s)
        T = tangent(s)
        N = (-T[1], T[0])
        # bucla: pornesc din spate (-T), trec prin lateral si ajung in fata; sensul dat de sg
        u = (-math.cos(t), sg * math.sin(t))
        out.append((c[0] + rho * (u[0] * T[0] + u[1] * N[0]), c[1] + rho * (u[0] * T[1] + u[1] * N[1])))
    return out, nloops, Lb


class TrocDialog(tk.Toplevel):
    """Frezare trocoidala pe un profil: scula, latime canal, avans pe bucla, pozitia canalului, adaos."""

    def __init__(self, app, ents, segs, closed, circle=None):
        super().__init__(app)
        self.app, self.ents = app, ents
        self.closed = closed
        self.pts = circle if circle is not None else profile_line(segs, closed)
        if circle is not None:
            self.pts = list(circle) + [circle[0]]
        self.title("Frezare trocoidala")
        self.transient(app)
        self.resizable(False, False)
        self._art, self.res, self._job = [], None, None
        last = getattr(app, "_last_troc", None) or {"D": "10", "W": "16", "pitch": "1", "stock": "0"}
        f = ttk.Frame(self, padding=10)
        f.pack(fill="both", expand=True)
        Lp = sum(math.dist(a, b) for a, b in zip(self.pts, self.pts[1:]))
        ttk.Label(f, text=f"Profil {'INCHIS' if closed else 'DESCHIS'}, lungime {Lp:.2f} mm.",
                  font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        self.v = {}
        rows = (("Diametru scula [mm]", "D", ""), ("Latime canal [mm]", "W", "> diametrul sculei"),
                ("Avans pe bucla [mm]", "pitch", "cat inainteaza o bucla"),
                ("Adaos fata de profil [mm]", "stock", "0 = marginea canalului pe profil"))
        for i, (lbl, k, hint) in enumerate(rows):
            ttk.Label(f, text=lbl + ":").grid(row=i + 1, column=0, sticky="w", pady=2)
            self.v[k] = tk.StringVar(value=last[k])
            e = ttk.Entry(f, textvariable=self.v[k], width=12)
            e.grid(row=i + 1, column=1, sticky="w", padx=4)
            e.bind("<Return>", lambda ev: self.refresh())
            ttk.Label(f, text=hint, foreground="#666").grid(row=i + 1, column=2, sticky="w")
        ttk.Label(f, text="Pozitia canalului:").grid(row=5, column=0, sticky="w", pady=(6, 2))
        sides = TROC_SIDES_CLOSED if closed else TROC_SIDES_OPEN
        self.side = tk.StringVar(value=last.get("side") if last.get("side") in sides else sides[0])
        cb = ttk.Combobox(f, textvariable=self.side, values=sides, state="readonly", width=20)
        cb.grid(row=5, column=1, columnspan=2, sticky="w", padx=4, pady=(6, 2))
        cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        ttk.Label(f, text="Sensul buclelor:").grid(row=6, column=0, sticky="w")
        self.dir = tk.StringVar(value=last.get("dir", "trigonometric"))
        cb2 = ttk.Combobox(f, textvariable=self.dir, values=["trigonometric", "orar"], state="readonly", width=20)
        cb2.grid(row=6, column=1, columnspan=2, sticky="w", padx=4)
        cb2.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        self.info = ttk.Label(f, text="", justify="left", wraplength=470)
        self.info.grid(row=7, column=0, columnspan=3, sticky="w", pady=(8, 0))
        bf = ttk.Frame(f)
        bf.grid(row=8, column=0, columnspan=3, sticky="e", pady=(10, 0))
        ttk.Button(bf, text="Previzualizare", command=self.refresh).pack(side="left", padx=4)
        ttk.Button(bf, text="Genereaza", command=self.apply).pack(side="left", padx=4)
        ttk.Button(bf, text="Renunta", command=self.close).pack(side="left")
        for k in self.v:
            self.v[k].trace_add("write", lambda *a: self._schedule())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        self.refresh()

    def _schedule(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(400, self.refresh)

    def _clear(self):
        for a in self._art:
            try:
                a.remove()
            except Exception:
                pass
        self._art = []

    def compute(self):
        from shapely.geometry import LineString
        D, W, pitch, sk = (calc(self.v[k].get()) for k in ("D", "W", "pitch", "stock"))
        if D <= 0 or pitch <= 0 or sk < 0:
            raise ValueError("diametrul si avansul > 0, adaosul >= 0")
        rho = (W - D) / 2
        if rho < 0.05:
            raise ValueError("latimea canalului trebuie sa fie mai mare decat diametrul sculei (minim +0,1 mm)")
        if pitch > 2 * rho:
            raise ValueError(f"avansul pe bucla e prea mare (maxim {2 * rho:g} = latime - diametru)")
        side = self.side.get()
        off = 0.0 if side.startswith("centrat") else W / 2 + sk + 0.003
        b = troc_base(self.pts, self.closed, side, off)
        if isinstance(b, str):
            raise ValueError(b)
        base, cl = b
        path, nloops, Lb = trochoid(base, cl, rho, pitch, ccw=self.dir.get() == "trigonometric")
        res = {"path": path, "loops": nloops, "Lb": Lb, "length": LineString(path).length, "base": base,
               "D": D, "W": W, "pitch": pitch, "stock": sk, "side": side}
        if not side.startswith("centrat"):
            res["clear"] = LineString(self.pts).distance(LineString(path)) - D / 2
        return res

    def refresh(self):
        self._job = None
        self._clear()
        ax = self.app.ax
        (pl,) = ax.plot(*zip(*self.pts), color="#0050c0", lw=2.4, alpha=0.6, zorder=1e5)
        self._art.append(pl)
        try:
            res = self.compute()
        except ValueError as ex:
            self.res = None
            self.info.config(foreground="#c00", text=f"Valoare invalida: {ex}")
            self.app.canvas.draw_idle()
            return
        self.res = res
        xs, ys = zip(*res["path"])
        (ln,) = ax.plot(xs, ys, color="#a000a0", lw=0.7, zorder=1e5 + 1)
        (a0,) = ax.plot([xs[0]], [ys[0]], "o", ms=7, color="#00a000", zorder=1e5 + 2)
        (a1,) = ax.plot([xs[-1]], [ys[-1]], "s", ms=7, color="#c00000", zorder=1e5 + 2)
        self._art += [ln, a0, a1]
        msg = (f"{res['loops']} bucle de raza {(res['W'] - res['D']) / 2:g} mm, avans {res['pitch']:g} mm/bucla; "
               f"linia de mijloc a canalului {res['Lb']:.1f} mm; lungime traseu {res['length']:.1f} mm.\n"
               "O singura polilinie: intrare (cerc verde), iesire (patrat rosu).\n")
        if "clear" in res:
            ok = res["clear"] >= res["stock"] - 1e-6
            msg += (f"Distanta minima scula - profil: {res['clear']:.4f} mm" +
                    (" (profilul nu e atins)." if ok else "  ATENTIE: scula intra in profil!"))
        else:
            msg += "Canal centrat pe profil: scula freaza peste linia profilului."
        self.info.config(foreground="#060", text=msg)
        self.app.canvas.draw_idle()

    def apply(self):
        self.refresh()
        if not self.res:
            return
        self.app._last_troc = {"D": self.v["D"].get(), "W": self.v["W"].get(), "pitch": self.v["pitch"].get(),
                               "stock": self.v["stock"].get(), "side": self.side.get(), "dir": self.dir.get()}
        self._clear()
        self.app.add_toolpath(self.res["path"], TROC_LAYER, 6,
                              f"Frezare trocoidala Ø{self.res['D']:g}, canal {self.res['W']:g}, "
                              f"{self.res['loops']} bucle, {self.res['length']:.1f} mm (stratul {TROC_LAYER})")
        self.app.troc_dialog = None
        self.destroy()

    def close(self):
        if self._job:
            self.after_cancel(self._job)
        self._clear()
        self.app.canvas.draw_idle()
        self.app.troc_dialog = None
        self.destroy()


class PocketDialog(tk.Toplevel):
    """Pocket: diametru scula, pas, adaos; previzualizare si verificarea materialului ramas."""

    def __init__(self, app, outer, islands):
        super().__init__(app)
        self.app, self.outer, self.islands = app, outer, islands      # (entitati, inel)
        self.title("Pocket (golire)")
        self.transient(app)
        self.resizable(False, False)
        self._art, self.res = [], None
        last = getattr(app, "_last_pocket", None) or {"D": "10", "step": "5", "stock": "0", "fix": True}
        f = ttk.Frame(self, padding=10)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text=f"Contur exterior + {len(islands)} insule gasite in interior.",
                  font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        self.v = {}
        for i, (lbl, k, hint) in enumerate((("Diametru scula [mm]", "D", ""),
                                            ("Pas lateral [mm]", "step", ""),
                                            ("Adaos pe pereti / insule [mm]", "stock", "0 = la cota"))):
            ttk.Label(f, text=lbl + ":").grid(row=i + 1, column=0, sticky="w", pady=2)
            self.v[k] = tk.StringVar(value=last[k])
            e = ttk.Entry(f, textvariable=self.v[k], width=12)
            e.grid(row=i + 1, column=1, sticky="w", padx=4)
            e.bind("<Return>", lambda ev: self.refresh())
            ttk.Label(f, text=hint, foreground="#666").grid(row=i + 1, column=2, sticky="w")
        self.pct = ttk.Label(f, text="", foreground="#666")
        self.pct.grid(row=2, column=2, sticky="w")
        self.fix = tk.BooleanVar(value=last["fix"])
        ttk.Checkbutton(f, text="Curatare totala: daca ramane material, pasul se micsoreaza automat "
                                "pana se curata tot", variable=self.fix, command=self.refresh).grid(
            row=4, column=0, columnspan=3, sticky="w", pady=(6, 2))
        self.info = ttk.Label(f, text="", justify="left", wraplength=470)
        self.info.grid(row=5, column=0, columnspan=3, sticky="w", pady=(6, 0))
        bf = ttk.Frame(f)
        bf.grid(row=6, column=0, columnspan=3, sticky="e", pady=(10, 0))
        ttk.Button(bf, text="Previzualizare", command=self.refresh).pack(side="left", padx=4)
        ttk.Button(bf, text="Genereaza", command=self.apply).pack(side="left", padx=4)
        ttk.Button(bf, text="Renunta", command=self.close).pack(side="left")
        for k in self.v:
            self.v[k].trace_add("write", lambda *a: self._schedule())
        self._job = None
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        self.refresh()

    def _schedule(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(500, self.refresh)

    def values(self):
        D, st, sk = (calc(self.v[k].get()) for k in ("D", "step", "stock"))
        if D <= 0 or st <= 0 or sk < 0:
            raise ValueError("diametrul si pasul > 0, adaosul >= 0")
        return D, st, sk

    def _clear(self):
        for a in self._art:
            try:
                a.remove()
            except Exception:
                pass
        self._art = []

    def refresh(self):
        self._job = None
        self._clear()
        ax = self.app.ax
        for ring, col in [(self.outer[1], "#0050c0")] + [(i[1], "#ff8c00") for i in self.islands]:
            xs, ys = zip(*(list(ring) + [ring[0]]))
            (ln,) = ax.plot(xs, ys, color=col, lw=2.4, alpha=0.6, zorder=1e5)
            self._art.append(ln)
        try:
            D, st, sk = self.values()
            self.pct.config(text=f"= {st / D * 100:.0f}% din diametru")
            self.config(cursor="watch"); self.update_idletasks()
            region = pocket_region(self.outer[1], [i[1] for i in self.islands])
            res = pocket_paths(region, D, st, sk, self.fix.get())
        except ValueError as ex:
            self.res = None
            self.info.config(foreground="#c00", text=f"Valoare invalida: {ex}")
            self.app.canvas.draw_idle()
            return
        except Exception as ex:                       # shapely lipsa sau geometrie imposibila
            self.res = None
            self.info.config(foreground="#c00", text=f"Nu pot calcula pocketul: {ex}")
            self.app.canvas.draw_idle()
            return
        finally:
            self.config(cursor="")
        if isinstance(res, str):
            self.res = None
            self.info.config(foreground="#c00", text=res)
            self.app.canvas.draw_idle()
            return
        self.res = res
        for p in res["paths"]:
            xs, ys = zip(*p)
            (ln,) = ax.plot(xs, ys, color="#00a000", lw=1.0, zorder=1e5 + 1)
            (a0,) = ax.plot([xs[0]], [ys[0]], "o", ms=7, color="#00a000", zorder=1e5 + 2)
            (a1,) = ax.plot([xs[-1]], [ys[-1]], "s", ms=7, color="#c00000", zorder=1e5 + 2)
            self._art += [ln, a0, a1]
        for g in res["residual"]:
            for poly in getattr(g, "geoms", [g]):
                if poly.geom_type == "Polygon":
                    (fl,) = ax.fill(*poly.exterior.xy, color="#ff0000", alpha=0.45, zorder=1e5 + 3)
                    self._art.append(fl)
        ok = res["cleared"]
        su = res.get("step_used", st)
        msg = (f"Treceri: {res['loops']} (pe {res['levels']} niveluri de offset), pas folosit {su:.4g} mm" +
               (f" (micsorat de la {st:g} ca sa nu ramana material)" if su < st - 1e-9 else "") +
               f".  Lungime traseu: {res['length']:.1f} mm.\n" +
               ("Traseu: O SINGURA polilinie deschisa, continua" if len(res["paths"]) == 1 else
                f"Traseu: {len(res['paths'])} polilinii ({res['retracts']} retrageri)") +
               (", fara intersectii" if res.get("simple", True) else ", ATENTIE: are intersectii!") +
               f"; distanta minima intre treceri {res.get('clearance', float('inf')):.3f} mm "
               f"(minim {POCKET_MIN_GAP:g}).\n")
        p0, p1 = res["paths"][0][0], res["paths"][-1][-1]
        msg += (f"Intrare (cerc verde) X={p0[0]:.3f} Y={p0[1]:.3f};  "
                f"iesire (patrat rosu) X={p1[0]:.3f} Y={p1[1]:.3f}.\n")
        msg += ("Material curatat TOTAL (in afara colturilor interioare mai mici decat raza sculei)." if ok else
                f"RAMANE MATERIAL: {len(res['residual'])} zone, {res['residual_area']:.2f} mm² (rosu pe desen). "
                "Micsorati pasul sau bifati Curatare totala.")
        self.info.config(foreground="#060" if ok else "#c00", text=msg)
        self.app.canvas.draw_idle()

    def apply(self):
        self.refresh()
        if not self.res:
            return
        D, st, sk = self.values()
        st = self.res.get("step_used", st)
        self.app._last_pocket = {"D": self.v["D"].get(), "step": self.v["step"].get(),
                                 "stock": self.v["stock"].get(), "fix": self.fix.get()}
        self._clear()
        self.app.add_pocket(self.res, D, st, sk)
        self.app.pocket_dialog = None
        self.destroy()

    def close(self):
        if self._job:
            self.after_cancel(self._job)
        self._clear()
        self.app.canvas.draw_idle()
        self.app.pocket_dialog = None
        self.destroy()


class RotDialog(tk.Toplevel):
    """Rotire / rotire-copiere: centru, unghi, numar de repetari, pozitii omise (tabel)."""

    def __init__(self, app, mode):
        super().__init__(app)
        self.app, self.mode = app, mode
        self.title("Rotire" if mode == "rotate" else "Rotire-copiere")
        self.transient(app)
        self.resizable(False, True)
        self._art = []
        prims = []
        for e in app.sel:
            if e.dxftype() == "DIMENSION":
                continue
            try:
                prims += ent_prims(e)
            except Exception:
                pass
        self.prims = prims
        self.sel = list(app.sel)
        xs, ys = [], []
        for P in prims:                       # incadrare exacta (capete + extremele arcelor)
            if P[0] == "L":
                pts = [P[1], P[2]]
            else:
                c, r, a1 = P[1], P[2], P[3]
                sp = _span(P)
                angs = [a1, a1 + sp] + [k * 90.0 for k in range(-4, 9) if 0 <= (k * 90.0 - a1) % 360 <= sp]
                pts = [(c[0] + r * math.cos(math.radians(t)), c[1] + r * math.sin(math.radians(t))) for t in angs]
            xs += [q[0] for q in pts]
            ys += [q[1] for q in pts]
        self.ref = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2) if xs else (0.0, 0.0)
        last = getattr(app, "_last_rot", None) or {}
        c0 = last.get("c") or (0.0, 0.0)
        f = ttk.Frame(self, padding=8)
        f.pack(fill="both", expand=True)
        self.v = {}
        rows = [("Centru X", "cx", f"{c0[0]:g}"), ("Centru Y", "cy", f"{c0[1]:g}"),
                ("Unghi intre pozitii [°]", "ang", last.get("ang", "90" if mode == "rotate" else "45")),
                ("Numar repetari (copii)", "n", "1" if mode == "rotate" else last.get("n", "7")),
                ("Pozitii care NU apar", "skip", "0" if mode == "rotate" else "")]
        self.entries = {}
        for i, (lbl, k, val) in enumerate(rows):
            ttk.Label(f, text=lbl + ":").grid(row=i, column=0, sticky="w", pady=2)
            self.v[k] = tk.StringVar(value=val)
            e = ttk.Entry(f, textvariable=self.v[k], width=18)
            e.grid(row=i, column=1, sticky="we", pady=2, padx=4)
            e.bind("<Return>", lambda ev: self.apply())
            self.v[k].trace_add("write", lambda *a: self.refresh())
            self.entries[k] = e
        ttk.Button(f, text="⌖ Centrul pe desen", command=self.pick_center).grid(
            row=0, column=2, rowspan=2, sticky="ns", padx=4)
        self.full = tk.BooleanVar(value=False)
        ttk.Checkbutton(f, text="Pe cerc complet (unghi = 360 / (repetari + 1))", variable=self.full,
                        command=self.refresh).grid(row=5, column=0, columnspan=3, sticky="w", pady=(2, 4))
        ttk.Label(f, text="Pozitia 0 = obiectele originale (0 la „NU apar” = originalul se muta).\n"
                          "Pozitii: ex. 2, 4-6.   Click pe un rand din tabel = apare / nu apare.",
                  foreground="#666", justify="left").grid(row=6, column=0, columnspan=3, sticky="w")
        cols = ("poz", "unghi", "x", "y", "apare")
        tf = ttk.Frame(f)
        tf.grid(row=7, column=0, columnspan=3, sticky="nsew", pady=4)
        f.rowconfigure(7, weight=1)
        self.tree = ttk.Treeview(tf, columns=cols, show="headings", height=10, selectmode="none")
        for c, t, w in zip(cols, ("Poz.", "Unghi [°]", "X centru obiect", "Y centru obiect", "Apare"),
                           (60, 90, 115, 115, 55)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="center")
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.tree.tag_configure("nu", foreground="#999999", background="#f0f0f0")
        self.tree.bind("<ButtonRelease-1>", self.toggle_row)
        self.msg = ttk.Label(f, text="", foreground="#c00", wraplength=440, justify="left")
        self.msg.grid(row=8, column=0, columnspan=3, sticky="w")
        bf = ttk.Frame(f)
        bf.grid(row=9, column=0, columnspan=3, sticky="e", pady=(6, 0))
        ttk.Button(bf, text="Aplica", command=self.apply).pack(side="left", padx=4)
        ttk.Button(bf, text="Renunta", command=self.close).pack(side="left")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        self.refresh()

    # ---------------------------------------------------------------
    def values(self):
        cx, cy = calc(self.v["cx"].get()), calc(self.v["cy"].get())
        n = calc(self.v["n"].get())
        if abs(n - round(n)) > 1e-9 or n < 0 or n > 1000:
            raise ValueError("numarul de repetari: intreg intre 0 si 1000")
        n = int(round(n))
        ang = 360.0 / (n + 1) if self.full.get() else calc(self.v["ang"].get())
        skip = parse_positions(self.v["skip"].get())
        bad = sorted(k for k in skip if k > n)
        if bad:
            raise ValueError(f"pozitia {bad[0]} nu exista (pozitii 0..{n})")
        return (cx, cy), ang, n, skip

    def _pos(self, c, a):
        rx, ry = self.ref[0] - c[0], self.ref[1] - c[1]
        return c[0] + rx * math.cos(a) - ry * math.sin(a), c[1] + rx * math.sin(a) + ry * math.cos(a)

    def refresh(self):
        if getattr(self, "_busy", False):
            return
        self.tree.delete(*self.tree.get_children())
        self.entries["ang"].configure(state="disabled" if self.full.get() else "normal")
        try:
            c, ang, n, skip = self.values()
            if self.full.get():
                self._busy = True
                self.v["ang"].set(f"{ang:.10g}")
                self._busy = False
        except ValueError as ex:
            self.msg.config(text=f"Valoare invalida: {ex}")
            self.preview(None)
            return
        self.msg.config(text="" if any(i not in skip for i in range(n + 1)) else
                        "Toate pozitiile sunt omise – nu ramane nimic.")
        for i in range(n + 1):
            x, y = self._pos(c, math.radians(ang * i))
            ok = i not in skip
            self.tree.insert("", "end", iid=str(i),
                             values=(i if i else "0 (orig.)", f"{ang * i:.4f}", f"{round(x, 4) + 0.0:.4f}",
                                     f"{round(y, 4) + 0.0:.4f}",
                                     "da" if ok else "NU"), tags=() if ok else ("nu",))
        self.preview((c, ang, n, skip))

    def toggle_row(self, ev):
        iid = self.tree.identify_row(ev.y)
        if not iid:
            return
        try:
            skip = parse_positions(self.v["skip"].get())
        except ValueError:
            skip = set()
        skip ^= {int(iid)}
        self.v["skip"].set(fmt_positions(skip))

    def preview(self, data):
        ax = self.app.ax
        for a in self._art:
            try:
                a.remove()
            except Exception:
                pass
        self._art = []
        if data:
            c, ang, n, skip = data
            for i in range(n + 1):
                a = math.radians(ang * i)
                ca, sa = math.cos(a), math.sin(a)
                ok = i not in skip
                if i:
                    xs, ys = [], []
                    for P in self.prims:
                        px, py = prim_xy(P, 40)
                        xs += [c[0] + (u - c[0]) * ca - (v - c[1]) * sa for u, v in zip(px, py)] + [np.nan]
                        ys += [c[1] + (u - c[0]) * sa + (v - c[1]) * ca for u, v in zip(px, py)] + [np.nan]
                    (ln,) = ax.plot(xs, ys, "--" if ok else ":", color="#0070ff" if ok else "#bbbbbb",
                                    lw=1.2 if ok else 0.8, zorder=1e6)
                    self._art.append(ln)
                tx, ty = self._pos(c, a)
                col = "#c00000" if ok else "#999999"
                self._art.append(ax.text(tx, ty, str(i), color=col, fontsize=10, fontweight="bold",
                                         ha="center", va="center", zorder=1e6 + 1,
                                         bbox=dict(boxstyle="circle,pad=0.25", fc="white", ec=col, lw=1)))
            (cm,) = ax.plot([c[0]], [c[1]], "+", ms=14, mew=2, color="#c00000", zorder=1e6 + 2)
            self._art.append(cm)
        self.app.canvas.draw_idle()

    def pick_center(self):
        self.app.set_status("Rotire: click pe centrul de rotatie (agatarea e activa)")

        def cb(x, y):
            self.v["cx"].set(f"{x:.6f}".rstrip("0").rstrip("."))
            self.v["cy"].set(f"{y:.6f}".rstrip("0").rstrip("."))
            self.lift()
        self.app.pick_origin_cb = cb

    def apply(self):
        try:
            c, ang, n, skip = self.values()
        except ValueError as ex:
            self.msg.config(text=f"Valoare invalida: {ex}")
            return
        if all(i in skip for i in range(n + 1)):
            self.msg.config(text="Toate pozitiile sunt omise – nu ramane nimic.")
            return
        self.app._last_rot = {"c": c, "ang": self.v["ang"].get(), "n": self.v["n"].get()}
        self.preview(None)
        self.app.pick_origin_cb = None
        self.app.sel = self.sel
        self.app.do_rotate(c, ang, n, skip)
        self.destroy()

    def close(self):
        self.preview(None)
        self.app.pick_origin_cb = None
        self.app.sel, self.app.xphase = [], "select"
        self.app.draw_selection()
        self.app.set_status(MODE_HINT.get(self.app.mode.get(), ""))
        self.destroy()


class GridDialog(tk.Toplevel):
    """Copiere in grila (randuri x coloane) a unei piese intregi, pornind de la un punct de baza ales de
    utilizator (in interiorul piesei sau pe contur). Tabel cu pozitiile, ca la Rotire-copiere."""

    def __init__(self, app, piece, dims, base):
        super().__init__(app)
        self.app, self.piece, self.dims = app, list(piece), list(dims)
        self.title("Copiere in grila")
        self.transient(app)
        self.resizable(False, True)
        self._art = []
        self.prims = []
        for e in self.piece:
            try:
                self.prims += ent_prims(e)
            except Exception:
                pass
        # gabaritul exact (cercurile / arcele dupa punctele de cadran): pasul = gabarit + distanta trebuie sa
        # iasa exact (inainte: poligon cu 72 de puncte -> cerc Ø10 = 9,9951 x 9,9976)
        self.box = prims_bbox(self.prims) or (0.0, 0.0, 0.0, 0.0)
        last = getattr(app, "_last_grid", None) or {}
        W, H = self.box[2] - self.box[0], self.box[3] - self.box[1]
        f = ttk.Frame(self, padding=8)
        f.pack(fill="both", expand=True)
        self.v = {}
        # gauri (piesa = numai cercuri): pasul se da intotdeauna de la centru la centru, baza = centrul
        self.holes = bool(self.piece) and all(e.dxftype() == "CIRCLE" for e in self.piece)
        if self.holes:
            cs = [e for e in self.piece if e.dxftype() == "CIRCLE"]
            if len(cs) == 1:
                base = (cs[0].dxf.center.x, cs[0].dxf.center.y)
        self.gap = tk.BooleanVar(value=False if self.holes else last.get("gap", False))
        rows = [("Punct de baza X", "bx", f"{base[0]:.6f}".rstrip("0").rstrip(".")),
                ("Punct de baza Y", "by", f"{base[1]:.6f}".rstrip("0").rstrip(".")),
                ("Coloane (pe X)", "nc", last.get("nc", "3")), ("Randuri (pe Y)", "nr", last.get("nr", "2")),
                ("Pas X", "px", last.get("px", "5")), ("Pas Y", "py", last.get("py", "5")),
                ("Unghiul grilei [°]", "ang", last.get("ang", "0")),
                ("Pozitii care NU apar", "skip", "")]
        self.lbl = {}
        self.entries = {}
        for i, (lbl, k, val) in enumerate(rows):
            self.lbl[k] = ttk.Label(f, text=lbl + ":")
            self.lbl[k].grid(row=i, column=0, sticky="w", pady=2)
            self.v[k] = tk.StringVar(value=val)
            e = ttk.Entry(f, textvariable=self.v[k], width=18)
            e.grid(row=i, column=1, sticky="we", pady=2, padx=4)
            e.bind("<Return>", lambda ev: self.apply())
            self.v[k].trace_add("write", lambda *a: self.refresh())
            self.entries[k] = e
        ttk.Button(f, text="⌖ Baza pe desen", command=self.pick_base).grid(
            row=0, column=2, rowspan=2, sticky="ns", padx=4)
        ttk.Checkbutton(f, text="Pasul = distanta INTRE piese (gabarit + pas)", variable=self.gap,
                        command=self.refresh).grid(row=4, column=2, rowspan=2, sticky="w", padx=4)
        ttk.Label(f, text=f"Piesa: {len(self.piece)} elemente, {len(self.dims)} cote; gabarit "
                          f"{W:.4f} x {H:.4f}.\nPozitia 0 = piesa originala (0 la „NU apar” = originalul dispare).\n"
                          "Numerotarea: pe randuri, de la baza (coloana 1..N, apoi randul urmator).\n"
                          "Pozitii: ex. 2, 4-6.   Click pe un rand din tabel = apare / nu apare.\n"
                          "Pas negativ = grila spre stanga / in jos.",
                  foreground="#666", justify="left").grid(row=8, column=0, columnspan=3, sticky="w")
        cols = ("poz", "rand", "col", "x", "y", "apare")
        tf = ttk.Frame(f)
        tf.grid(row=9, column=0, columnspan=3, sticky="nsew", pady=4)
        f.rowconfigure(9, weight=1)
        self.tree = ttk.Treeview(tf, columns=cols, show="headings", height=10, selectmode="none")
        for c, t, w in zip(cols, ("Poz.", "Rand", "Coloana", "X baza", "Y baza", "Apare"),
                           (70, 50, 60, 115, 115, 55)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="center")
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.tree.tag_configure("nu", foreground="#999999", background="#f0f0f0")
        self.tree.bind("<ButtonRelease-1>", self.toggle_row)
        self.msg = ttk.Label(f, text="", foreground="#06c", wraplength=480, justify="left")
        self.msg.grid(row=10, column=0, columnspan=3, sticky="w")
        bf = ttk.Frame(f)
        bf.grid(row=11, column=0, columnspan=3, sticky="e", pady=(6, 0))
        ttk.Button(bf, text="Aplica", command=self.apply).pack(side="left", padx=4)
        ttk.Button(bf, text="Renunta", command=self.close).pack(side="left")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        self.refresh()

    # ---------------------------------------------------------------
    def values(self):
        bx, by = calc(self.v["bx"].get()), calc(self.v["by"].get())
        nc, nr = calc(self.v["nc"].get()), calc(self.v["nr"].get())
        for n, t in ((nc, "coloane"), (nr, "randuri")):
            if abs(n - round(n)) > 1e-9 or n < 1 or n > 500:
                raise ValueError(f"numarul de {t}: intreg intre 1 si 500")
        nc, nr = int(round(nc)), int(round(nr))
        if nc * nr > 5000:
            raise ValueError("cel mult 5000 de pozitii")
        px, py = calc(self.v["px"].get()), calc(self.v["py"].get())
        ang = calc(self.v["ang"].get())
        if self.gap.get():                      # distanta intre piese -> pas = gabarit + distanta (cu semn)
            W, H = self.box[2] - self.box[0], self.box[3] - self.box[1]
            px = (W + abs(px)) * (-1 if px < 0 else 1)
            py = (H + abs(py)) * (-1 if py < 0 else 1)
        if nc > 1 and abs(px) < 1e-9 or nr > 1 and abs(py) < 1e-9:
            raise ValueError("pasul este zero")
        skip = parse_positions(self.v["skip"].get())
        n = nc * nr - 1
        bad = sorted(k for k in skip if k > n)
        if bad:
            raise ValueError(f"pozitia {bad[0]} nu exista (pozitii 0..{n})")
        return (bx, by), nc, nr, px, py, ang, skip

    @staticmethod
    def offsets(nc, nr, px, py, ang):
        """[(poz, rand, coloana, dX, dY)] - deplasarea fiecarei pozitii fata de piesa originala."""
        c, s_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        out = []
        for i in range(nr):
            for j in range(nc):
                u, v = j * px, i * py
                out.append((i * nc + j, i + 1, j + 1, u * c - v * s_, u * s_ + v * c))
        return out

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        self.lbl["px"].configure(text=("Distanta intre piese X" if self.gap.get() else "Pas X (centru la centru)") + ":")
        self.lbl["py"].configure(text=("Distanta intre piese Y" if self.gap.get() else "Pas Y (centru la centru)") + ":")
        try:
            b, nc, nr, px, py, ang, skip = self.values()
        except ValueError as ex:
            self.msg.config(text=f"Valoare invalida: {ex}", foreground="#c00")
            self.preview(None)
            return
        offs = self.offsets(nc, nr, px, py, ang)
        nshow = sum(1 for o in offs if o[0] not in skip)
        self.msg.config(text=(f"Grila {nc} x {nr}, pas {px:.4f} / {py:.4f}" + (f", rotita {ang:g}°" if ang else "")
                              + f"; {nshow} piese (din care {nshow - (0 not in skip)} copii noi).")
                        if nshow else "Toate pozitiile sunt omise – nu ramane nimic.",
                        foreground="#06c" if nshow else "#c00")
        for k, i, j, dx, dy in offs:
            ok = k not in skip
            self.tree.insert("", "end", iid=str(k),
                             values=(k if k else "0 (orig.)", i, j, f"{round(b[0] + dx, 4) + 0.0:.4f}",
                                     f"{round(b[1] + dy, 4) + 0.0:.4f}", "da" if ok else "NU"),
                             tags=() if ok else ("nu",))
        self.preview((b, offs, skip))

    def toggle_row(self, ev):
        iid = self.tree.identify_row(ev.y)
        if not iid:
            return
        try:
            skip = parse_positions(self.v["skip"].get())
        except ValueError:
            skip = set()
        skip ^= {int(iid)}
        self.v["skip"].set(fmt_positions(skip))

    def preview(self, data):
        ax = self.app.ax
        for a in self._art:
            try:
                a.remove()
            except Exception:
                pass
        self._art = []
        if data:
            b, offs, skip = data
            base = [prim_xy(P, 40) for P in self.prims]
            big = len(offs) > 400                    # multe pozitii: doar numerele, fara contururi
            for k, i, j, dx, dy in offs:
                ok = k not in skip
                if k and not big:
                    xs, ys = [], []
                    for u, v in base:
                        xs += [p + dx for p in u] + [np.nan]
                        ys += [q + dy for q in v] + [np.nan]
                    (ln,) = ax.plot(xs, ys, "--" if ok else ":", color="#0070ff" if ok else "#bbbbbb",
                                    lw=1.2 if ok else 0.8, zorder=1e6)
                    self._art.append(ln)
                col = "#c00000" if ok else "#999999"
                if len(offs) <= 200:
                    self._art.append(ax.text(b[0] + dx, b[1] + dy, str(k), color=col, fontsize=9, fontweight="bold",
                                             ha="center", va="center", zorder=1e6 + 1,
                                             bbox=dict(boxstyle="circle,pad=0.2", fc="white", ec=col, lw=1)))
            (cm,) = ax.plot([b[0]], [b[1]], "+", ms=14, mew=2, color="#c00000", zorder=1e6 + 2)
            self._art.append(cm)
        self.app.canvas.draw_idle()

    def pick_base(self):
        self.app.set_status("Copiere grila: click pe noul punct de baza (agatarea e activa)")

        def cb(x, y):
            self.v["bx"].set(f"{x:.6f}".rstrip("0").rstrip("."))
            self.v["by"].set(f"{y:.6f}".rstrip("0").rstrip("."))
            self.lift()
        self.app.pick_origin_cb = cb

    def apply(self):
        try:
            b, nc, nr, px, py, ang, skip = self.values()
        except ValueError as ex:
            self.msg.config(text=f"Valoare invalida: {ex}", foreground="#c00")
            return
        offs = self.offsets(nc, nr, px, py, ang)
        if all(o[0] in skip for o in offs):
            self.msg.config(text="Toate pozitiile sunt omise – nu ramane nimic.", foreground="#c00")
            return
        self.app._last_grid = {k: self.v[k].get() for k in ("nc", "nr", "px", "py", "ang")}
        self.app._last_grid["gap"] = self.gap.get()
        self.preview(None)
        self.app.pick_origin_cb = None
        self.app.grid_dialog = None
        self.app.grid_apply(self.piece, self.dims, [(o[3], o[4]) for o in offs if o[0] and o[0] not in skip],
                            0 in skip, f"Copiere grila {nc} x {nr}, pas {px:g} / {py:g}"
                            + (f", unghi {ang:g}°" if ang else ""))
        self.destroy()

    def close(self):
        self.preview(None)
        self.app.pick_origin_cb = None
        self.app.grid_dialog = None
        self.app.set_status(self.app.mode_hint(self.app.mode.get()))
        self.destroy()


class JoinDialog(tk.Toplevel):
    """Unirea segmentelor selectate: elimina suprapunerile, inchide golurile <= toleranta,
    arata rezultatul pe desen inainte de Aplica."""

    def __init__(self, app, ents):
        super().__init__(app)
        self.app, self.ents = app, list(ents)
        self.title("Uneste segmentele")
        self.transient(app)
        self.resizable(False, False)
        self._art, self.res = [], None
        f = ttk.Frame(self, padding=10)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text=f"Selectate: {len(self.ents)} elemente", font=("Segoe UI", 10, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(f, text="Inchide golurile pana la [mm]:").grid(row=1, column=0, sticky="w", pady=(6, 2))
        self.tol = tk.StringVar(value=f"{getattr(app, 'join_tol', 0.01):g}")
        e = ttk.Entry(f, textvariable=self.tol, width=10)
        e.grid(row=1, column=1, sticky="w", padx=4, pady=(6, 2))
        e.bind("<Return>", lambda ev: self.apply())
        ttk.Label(f, text="capetele mai apropiate se lipesc", foreground="#666").grid(row=1, column=2, sticky="w")
        self.ovl = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, text="Elimina segmentele suprapuse / dublate", variable=self.ovl,
                        command=self.refresh).grid(row=2, column=0, columnspan=3, sticky="w", pady=2)
        self.info = ttk.Label(f, text="", justify="left", wraplength=430)
        self.info.grid(row=3, column=0, columnspan=3, sticky="w", pady=(6, 2))
        ttk.Label(f, text="Pe desen: verde = contur inchis, portocaliu = deschis, rosu = ramas neunit\n"
                          "(ramificatie / cerc), cerc albastru = gol inchis, x rosu = ramificatie.",
                  foreground="#666", justify="left").grid(row=4, column=0, columnspan=3, sticky="w")
        bf = ttk.Frame(f)
        bf.grid(row=5, column=0, columnspan=3, sticky="e", pady=(8, 0))
        ttk.Button(bf, text="Aplica", command=self.apply).pack(side="left", padx=4)
        ttk.Button(bf, text="Renunta", command=self.close).pack(side="left")
        self.tol.trace_add("write", lambda *a: self.refresh())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda ev: self.close())
        self.refresh()

    def compute(self):
        tol = calc(self.tol.get())
        if tol < 0 or tol > 50:
            raise ValueError("toleranta intre 0 si 50 mm")
        tol = max(tol, 1e-6)
        prims = []
        for e in self.ents:
            try:
                prims += [P for P in ent_prims(e) if P is not None]
            except Exception:
                pass
        n0 = len(prims)
        removed = 0
        if self.ovl.get():
            prims, removed = clean_overlaps(prims, min(tol, 0.001))
        r = join_many(prims, tol)
        # cel mai mic gol ramas (intre capete libere), ca indiciu pentru toleranta
        ends = []
        for k, (ch, closed) in enumerate(r["chains"]):
            if not closed:
                ends += [(k, ch[0][0]), (k, ch[-1][1])]
        left = min((math.dist(p, q) for i, (a, p) in enumerate(ends) for b, q in ends[i + 1:]
                    if not (a == b and len(r["chains"][a][0]) == 1)), default=None)
        r.update(tol=tol, n0=n0, removed=removed, left=left)
        return r

    def refresh(self):
        try:
            self.res = self.compute()
        except ValueError as ex:
            self.res = None
            self.info.config(text=f"Valoare invalida: {ex}", foreground="#c00")
            self.preview()
            return
        r = self.res
        nc = sum(1 for _, c in r["chains"] if c)
        no = len(r["chains"]) - nc
        txt = [f"{r['n0']} segmente -> {nc} contur(uri) inchis(e), {no} deschis(e)"
               + (f", {len(r['loose'])} elemente raman separate" if r["loose"] else "") + "."]
        txt.append(f"Suprapuneri / dubluri eliminate: {r['removed']}." if self.ovl.get() else
                   "Suprapunerile nu se verifica.")
        if r["gaps"]:
            txt.append(f"Goluri inchise: {len(r['gaps'])}, cel mai mare {max(g for _, g in r['gaps']):.4f} mm.")
        if r["branches"]:
            txt.append(f"Ramificatii (3+ capete intr-un punct): {len(r['branches'])} - acele contururi nu se unesc "
                       "(Trim intai).")
        if r["left"] is not None and no:
            txt.append(f"Cel mai mic gol ramas intre capete: {r['left']:.4f} mm"
                       + (" - mariti toleranta ca sa-l inchideti." if r["left"] > r["tol"] else "."))
        self.info.config(text="\n".join(txt), foreground="#1f4e79")
        self.preview()

    def preview(self):
        ax = self.app.ax
        for a in self._art:
            try:
                a.remove()
            except Exception:
                pass
        self._art = []
        r = self.res
        if r:
            for ch, closed in r["chains"]:
                verts = [(s[0], s[1], b) for s, e, b in ch] + [(ch[-1][1][0], ch[-1][1][1], 0.0)]
                xs, ys = bulge_xy(verts, closed=False)
                (ln,) = ax.plot(xs, ys, color="#1a9e1a" if closed else "#ff8c00", lw=3, alpha=0.75, zorder=1e6)
                self._art.append(ln)
            for P in r["loose"]:
                u, v = prim_xy(P)
                (ln,) = ax.plot(u, v, color="#d00000", lw=3, alpha=0.6, zorder=1e6)
                self._art.append(ln)
            if r["gaps"]:
                (g,) = ax.plot([p[0] for p, _ in r["gaps"]], [p[1] for p, _ in r["gaps"]], "o", ms=12, mfc="none",
                               mec="#0050ff", mew=2, zorder=1e6 + 1)
                self._art.append(g)
            if r["branches"]:
                (b,) = ax.plot([p[0] for p in r["branches"]], [p[1] for p in r["branches"]], "x", ms=14,
                               mew=3, color="#d00000", zorder=1e6 + 1)
                self._art.append(b)
        self.app.canvas.draw_idle()

    def apply(self):
        self.refresh()
        r = self.res
        if not r:
            return
        from collections import Counter
        lay = Counter(e.dxf.get("layer", "0") for e in self.ents).most_common(1)[0][0]
        at = ent_attribs(next(e for e in self.ents if e.dxf.get("layer", "0") == lay))
        items = chain_items([ch for ch, _ in r["chains"]], "LWPOLYLINE", at) + [(P, at) for P in r["loose"]]
        self.app.join_tol = r["tol"]
        self.preview_clear()
        nc = sum(1 for _, c in r["chains"] if c)
        self.app.replace_entities(self.ents, items,
                                  f"Uneste: {r['n0']} segmente -> {len(r['chains'])} contururi ({nc} inchise)"
                                  f"; suprapuneri eliminate {r['removed']}; goluri inchise {len(r['gaps'])}"
                                  + (f"; {len(r['branches'])} ramificatii neunite" if r["branches"] else "")
                                  + ".  Ctrl+Z = anuleaza.  " + MODE_HINT["join"])
        self.app.join_dialog = None
        self.destroy()

    def preview_clear(self):
        self.res, keep = None, self.res
        self.preview()
        self.res = keep

    def close(self):
        self.preview_clear()
        self.app.join_dialog = None
        self.destroy()


class TransDialog(tk.Toplevel):
    """Translatie: deplasare dX, dY (sau din 2 puncte pe desen); 0 copii = mutare, n copii = n pozitii noi."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Translatie")
        self.transient(app)
        self.resizable(False, False)
        self._art = []
        self.sel = list(app.sel)
        self.prims = []
        for e in self.sel:
            if e.dxftype() == "DIMENSION":
                continue
            try:
                self.prims += ent_prims(e)
            except Exception:
                pass
        last = getattr(app, "_last_trans", None) or {}
        f = ttk.Frame(self, padding=8)
        f.pack(fill="both", expand=True)
        self.v = {}
        rows = [("Deplasare dX", "dx", last.get("dx", "0")), ("Deplasare dY", "dy", last.get("dy", "0")),
                ("Numar copii (0 = mutare)", "n", last.get("n", "0"))]
        for i, (lbl, k, val) in enumerate(rows):
            ttk.Label(f, text=lbl + ":").grid(row=i, column=0, sticky="w", pady=2)
            self.v[k] = tk.StringVar(value=val)
            e = ttk.Entry(f, textvariable=self.v[k], width=16)
            e.grid(row=i, column=1, sticky="we", pady=2, padx=4)
            e.bind("<Return>", lambda ev: self.apply())
            self.v[k].trace_add("write", lambda *a: self.refresh())
        ttk.Button(f, text="⌖ Din 2 puncte\npe desen", command=self.pick_points).grid(
            row=0, column=2, rowspan=2, sticky="ns", padx=4)
        ttk.Label(f, text="Copia k este deplasata cu k × (dX; dY). Cu 0 copii obiectele se muta.\n"
                          "Din 2 puncte: click pe punctul de baza, apoi pe punctul de destinatie.",
                  foreground="#666", justify="left").grid(row=3, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.msg = ttk.Label(f, text="", foreground="#06c", wraplength=380, justify="left")
        self.msg.grid(row=4, column=0, columnspan=3, sticky="w", pady=(4, 0))
        bf = ttk.Frame(f)
        bf.grid(row=5, column=0, columnspan=3, sticky="e", pady=(6, 0))
        ttk.Button(bf, text="Aplica", command=self.apply).pack(side="left", padx=4)
        ttk.Button(bf, text="Renunta", command=self.close).pack(side="left")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        self.refresh()

    def values(self):
        dx, dy = calc(self.v["dx"].get()), calc(self.v["dy"].get())
        n = calc(self.v["n"].get())
        if abs(n - round(n)) > 1e-9 or n < 0 or n > 1000:
            raise ValueError("numarul de copii: intreg intre 0 si 1000")
        if abs(dx) < 1e-12 and abs(dy) < 1e-12:
            raise ValueError("deplasarea este zero")
        return dx, dy, int(round(n))

    def refresh(self):
        try:
            dx, dy, n = self.values()
        except ValueError as ex:
            self.msg.config(text=f"Valoare invalida: {ex}", foreground="#c00")
            self.preview(None)
            return
        L = math.hypot(dx, dy)
        self.msg.config(text=f"Distanta {L:.6f}, directia {math.degrees(math.atan2(dy, dx)):.4f}°; "
                             + ("obiectele se muta." if n == 0 else
                                f"{n} copii, ultima la {n * dx:g}; {n * dy:g}."), foreground="#06c")
        self.preview((dx, dy, n))

    def preview(self, data):
        ax = self.app.ax
        for a in self._art:
            try:
                a.remove()
            except Exception:
                pass
        self._art = []
        if data:
            dx, dy, n = data
            xs, ys = [], []
            for k in range(1, max(n, 1) + 1):
                for P in self.prims:
                    px, py = prim_xy(P, 40)
                    xs += [u + k * dx for u in px] + [np.nan]
                    ys += [v + k * dy for v in py] + [np.nan]
            (ln,) = ax.plot(xs, ys, "--", color="#0070ff", lw=1.2, zorder=1e6)
            self._art.append(ln)
        self.app.canvas.draw_idle()

    def pick_points(self):
        self.app.set_status("Translatie: click pe punctul de baza (agatarea e activa)")

        def cb1(x, y):
            self.app.set_status(f"Baza ({x:.6f}; {y:.6f}). Click pe punctul de destinatie")

            def cb2(x2, y2):
                self.v["dx"].set(f"{x2 - x:.6f}".rstrip("0").rstrip("."))
                self.v["dy"].set(f"{y2 - y:.6f}".rstrip("0").rstrip("."))
                self.lift()
            self.app.pick_origin_cb = cb2
        self.app.pick_origin_cb = cb1

    def apply(self):
        try:
            dx, dy, n = self.values()
        except ValueError as ex:
            self.msg.config(text=f"Valoare invalida: {ex}", foreground="#c00")
            return
        self.app._last_trans = {k: self.v[k].get() for k in ("dx", "dy", "n")}
        self.preview(None)
        self.app.pick_origin_cb = None
        self.app.sel = self.sel
        self.app.do_translate(dx, dy, n)
        self.destroy()

    def close(self):
        self.preview(None)
        self.app.pick_origin_cb = None
        self.app.sel, self.app.xphase = [], "select"
        self.app.draw_selection()
        self.app.set_status(MODE_HINT.get(self.app.mode.get(), ""))
        self.destroy()



class DimEditDialog(tk.Toplevel):
    """Editarea unei cote: valoare (recalculeaza desenul), text, tolerante, zecimale, pozitie."""
    TOL = ["fara", "simetrica ±", "abateri (sup / inf)", "ISO 286 (camp H7, g6...)", "ISO 2768 (clasa f/m/c/v)"]

    def __init__(self, app, dim):
        super().__init__(app)
        self.app, self.dim = app, dim
        self.title("Editare cota")
        self.transient(app)
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._marks = []
        F = ("Segoe UI", 10)
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)
        self.head = ttk.Label(frm, font=("Segoe UI", 11, "bold"), foreground="#1f4e79")
        self.head.grid(row=0, column=0, columnspan=3, sticky="w")
        self.sub = ttk.Label(frm, foreground="#555", justify="left")
        self.sub.grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 8))

        r = 2
        ttk.Label(frm, text="Valoare noua:", font=F).grid(row=r, column=0, sticky="w")
        self.val = tk.StringVar()
        e = tk.Entry(frm, textvariable=self.val, font=("Consolas", 12), width=18, relief="solid", bd=1)
        e.grid(row=r, column=1, sticky="w", pady=3)
        e.bind("<Return>", lambda ev: self.apply())
        self.val_res = ttk.Label(frm, foreground="#06c")
        self.val_res.grid(row=r, column=2, sticky="w", padx=4)
        self.val.trace_add("write", lambda *a: CoordDialog.show_result(self.val, self.val_res))
        r += 1
        self.regen = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm, text="Recalculeaza desenul dupa valoarea noua", variable=self.regen).grid(
            row=r, column=0, columnspan=3, sticky="w")
        r += 1
        self.locked = tk.BooleanVar(value=False)
        lk = tk.Checkbutton(frm, text="🔒 Cota impusa (constransa) – ramane neschimbata cand se editeaza alte cote",
                            variable=self.locked, command=self.toggle_lock, font=("Segoe UI", 10, "bold"),
                            foreground="#b00000", activeforeground="#b00000")
        lk.grid(row=r, column=0, columnspan=3, sticky="w", pady=(2, 0))
        Tooltip(lk, "Cota impusa\nBifata: la modificarea oricarei alte cote, programul cauta o solutie care "
                    "pastreaza aceasta cota exact. Daca nu exista, primiti mesaj si desenul nu se schimba.\n"
                    "Cota impusa se poate modifica direct (ramane impusa cu noua valoare).\n"
                    "Pe desen e marcata cu eticheta rosie IMPUSA (doar pe ecran). Se salveaza in DXF.")
        r += 1
        self.side_fr = ttk.Frame(frm)
        self.side_fr.grid(row=r, column=0, columnspan=3, sticky="w", pady=(2, 6))
        ttk.Label(self.side_fr, text="Se muta:", font=F).pack(side="left")
        self.side = tk.StringVar(value="2")
        for t, v in (("capatul 2 (albastru)", "2"), ("capatul 1 (rosu)", "1"), ("simetric", "sym")):
            ttk.Radiobutton(self.side_fr, text=t, value=v, variable=self.side).pack(side="left", padx=4)
        r += 1
        self.rm_fr = ttk.Frame(frm)
        self.rm_fr.grid(row=r, column=0, columnspan=3, sticky="w", pady=(0, 6))
        ttk.Label(self.rm_fr, text="Raza noua:", font=F).pack(side="left")
        self.rmode = tk.StringVar(value="auto")
        for t, v in (("automat", "auto"), ("cerc cu centru fix (tangentele urmeaza)", "cerc"),
                     ("racordare intre laturi", "racordare")):
            ttk.Radiobutton(self.rm_fr, text=t, value=v, variable=self.rmode).pack(side="left", padx=4)
        Tooltip(self.rm_fr, "Cum se aplica raza / diametrul nou\n"
                            "• cerc cu centru fix: cercul/arcul isi pastreaza centrul; liniile tangente la el "
                            "se recalculeaza tangente (constrangere automata).\n"
                            "• racordare: arcul dintre doua laturi se reface tangent la ele (centrul se muta).\n"
                            "• automat: cota Ø sau un arc cu centrul 'legat' (gaura concentrica, cota la centru) "
                            "= cerc; altfel, un arc intre doua laturi = racordare.")
        r += 1
        ttk.Separator(frm).grid(row=r, column=0, columnspan=3, sticky="we", pady=6)
        r += 1
        ttk.Label(frm, text="Text cota:", font=F).grid(row=r, column=0, sticky="w")
        self.text = tk.StringVar(value=dim.dxf.get("text", "") or "<>")
        ttk.Entry(frm, textvariable=self.text, width=24).grid(row=r, column=1, sticky="w", pady=3)
        ttk.Label(frm, text="<> = valoarea;  ex: Ø<> H7   4x Ø<>   <> ±0,02",
                  foreground="#666").grid(row=r, column=2, sticky="w", padx=4)
        r += 1
        ov = dim.override()
        ttk.Label(frm, text="Toleranta:", font=F).grid(row=r, column=0, sticky="w")
        self.tol = tk.StringVar(value=self.TOL[0] if not ov.get("dimtol", 0) else
                                (self.TOL[1] if abs(ov.get("dimtp", 0) - ov.get("dimtm", 0)) < 1e-12 else self.TOL[2]))
        ti = tol_info(dim)
        if ti:
            self.tol.set(self.TOL[3] if ti[0] == "ISO286" else self.TOL[4])
        ttk.Combobox(frm, textvariable=self.tol, values=self.TOL, state="readonly", width=24).grid(
            row=r, column=1, sticky="w", pady=3)
        r += 1
        isf = ttk.Frame(frm)
        isf.grid(row=r, column=0, columnspan=3, sticky="w")
        ttk.Label(isf, text="Camp ISO 286 / clasa ISO 2768:").pack(side="left")
        self._old_spec = ti[1] if ti else ""
        self.spec = tk.StringVar(value=ti[1] if ti else "H7")
        ttk.Entry(isf, textvariable=self.spec, width=8, font=("Consolas", 10)).pack(side="left", padx=(2, 8))
        self.spec_res = ttk.Label(isf, foreground="#06c")
        self.spec_res.pack(side="left")
        for v_ in (self.spec, self.tol, self.val):
            v_.trace_add("write", lambda *a: self.show_spec())
        r += 1
        tf = ttk.Frame(frm)
        tf.grid(row=r, column=0, columnspan=3, sticky="w")
        ttk.Label(tf, text="Abatere superioara:").pack(side="left")
        self.tp = tk.StringVar(value=f"{ov.get('dimtp', 0.0):g}".replace(".", ","))
        ttk.Entry(tf, textvariable=self.tp, width=10).pack(side="left", padx=(2, 12))
        ttk.Label(tf, text="Abatere inferioara:").pack(side="left")
        self.tm = tk.StringVar(value=f"{ov.get('dimtm', 0.0):g}".replace(".", ","))
        ttk.Entry(tf, textvariable=self.tm, width=10).pack(side="left", padx=2)
        ttk.Label(tf, text="(pozitiva = sub cota)", foreground="#666").pack(side="left", padx=4)
        r += 1
        ff = ttk.Frame(frm)
        ff.grid(row=r, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Label(ff, text="Zecimale:").pack(side="left")
        self.dec = tk.IntVar(value=int(ov.get("dimadec" if (dim.dimtype & 7) in (2, 5) else "dimdec",
                                              app.decimals.get())))
        ttk.Spinbox(ff, from_=0, to=8, textvariable=self.dec, width=3).pack(side="left", padx=(2, 12))
        ttk.Label(ff, text="Inaltime text:").pack(side="left")
        self.h = tk.StringVar(value=f"{ov.get('dimtxt', 3.5):g}".replace(".", ","))
        ttk.Entry(ff, textvariable=self.h, width=7).pack(side="left", padx=2)
        r += 1
        b = ttk.Frame(frm)
        b.grid(row=r, column=0, columnspan=3, sticky="we", pady=(12, 0))
        ttk.Button(b, text="✔ Aplica", command=self.apply).pack(side="left")
        self.move_btn = ttk.Button(b, text="↕ Muta linia de cota…", command=self.move)
        self.move_btn.pack(side="left", padx=6)
        ttk.Button(b, text="🗑 Sterge cota", command=self.delete).pack(side="left")
        ttk.Button(b, text="Inchide", command=self.close).pack(side="right")
        self.msg = ttk.Label(frm, foreground="#0a5", wraplength=520)
        self.msg.grid(row=r + 1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.load(dim)

    def load(self, dim):
        self.dim = dim
        g = dim_geom(dim)
        self.g = g
        self._old_spec = (tol_info(dim) or (None, ""))[1]
        if self._old_spec and (dim.dxf.get("text", "") or "") in (f"<> {self._old_spec}", f"<>{self._old_spec}"):
            self.text.set("<>")                        # textul automat al campului ISO nu se mai repeta
        if g.get("center") is not None and not g["linear"]:
            self.rm_fr.grid()
        else:
            self.rm_fr.grid_remove()
        self.head.configure(text=f"Cota {g['kind']}:  {g['value']:.7f}".rstrip("0").rstrip(".").replace(".", ",")
                            + ("°" if g.get("angular") else ""))
        if g.get("angular"):
            for w, t in zip(self.side_fr.winfo_children()[1:], ("latura 2 (albastra)", "latura 1 (rosie)", "ambele")):
                w.configure(text=t)
            if g["vertex"]:
                V = g["vertex"]
                self.sub.configure(text=f"Varf:  X={V[0]:.6f}  Y={V[1]:.6f}\n"
                                        "Valoare noua (grade) → latura aleasa se roteste in jurul varfului;\n"
                                        "linia legata de capatul ei isi pastreaza directia (conturul ramane inchis).")
                self.side_fr.grid()
            else:
                self.sub.configure(text="Cota unghiulara din alt program: se pot modifica textul si formatul.")
                self.side_fr.grid_remove()
            self.move_btn.state(["disabled"])
            self.val.set(f"{g['value']:.7f}".rstrip("0").rstrip(".").replace(".", ","))
            self.locked.set(is_locked(dim))
            self.mark()
            return
        for w, t in zip(self.side_fr.winfo_children()[1:], ("capatul 2 (albastru)", "capatul 1 (rosu)", "simetric")):
            w.configure(text=t)
        if g["linear"]:
            self.sub.configure(text=f"Capatul 1 (rosu):  X={g['p1'][0]:.6f}  Y={g['p1'][1]:.6f}\n"
                                    f"Capatul 2 (albastru):  X={g['p2'][0]:.6f}  Y={g['p2'][1]:.6f}\n"
                                    "Valoare noua → tot ce e dincolo de capatul care se muta se deplaseaza.")
            self.side_fr.grid()
            self.move_btn.state(["!disabled"])
        else:
            c = g.get("center")
            self.sub.configure(text=(f"Centru X={c[0]:.6f}  Y={c[1]:.6f},  R={g['r']:.6f}\n"
                                     "Valoare noua → cercul / arcul isi schimba raza; liniile tangente la el raman "
                                     "tangente (constrangere automata).")
                               if c else "Acest tip de cota nu se poate recalcula.")
            self.side_fr.grid_remove()
            self.move_btn.state(["disabled"])
        ki = key_info(dim)
        if ki and self.app._key_group(ki[0]):
            self.sub.configure(text={"D": "Cota alezajului cu pana: diametrul nou reface tot conturul (pana standard "
                                          "DIN 6885-1 daca a fost generata standard).",
                                     "B": "Cota alezajului cu pana: latimea noua a canalului (simetric fata de axa).",
                                     "T": "Cota alezajului cu pana: fundul canalului se muta pe axa canalului."}
                               .get(ki[1], "") + "\nCelelalte cote ale alezajului urmeaza conturul.")
            self.side_fr.grid_remove()
            self.rm_fr.grid_remove()
        self.val.set(f"{g['value']:.7f}".rstrip("0").rstrip(".").replace(".", ","))
        self.locked.set(is_locked(dim))
        self.mark()

    def toggle_lock(self):
        set_locked(self.app.doc, self.dim, self.locked.get())
        self.app.modified = True
        self.app.render(keep_view=True)
        self._marks = []
        self.mark()
        n = sum(1 for d in self.app.doc.modelspace() if d.dxftype() == "DIMENSION" and is_locked(d))
        self.msg.configure(text=("Cota este acum IMPUSA. " if self.locked.get() else "Cota nu mai este impusa. ")
                           + f"Cote impuse in desen: {n}.", foreground="#b00000" if self.locked.get() else "#0a5")

    def mark(self):
        self.unmark()
        ax = self.app.ax
        if self.g.get("angular"):
            if self.g["vertex"]:
                V = self.g["vertex"]
                for p, c in ((self.g["p1"], "#d00000"), (self.g["p2"], "#0050ff")):
                    self._marks += ax.plot([V[0], p[0]], [V[1], p[1]], "-", color=c, lw=2.5, alpha=0.6, zorder=1e6)
                self._marks += ax.plot([V[0]], [V[1]], "x", ms=10, color="#000", mew=2, zorder=1e6)
        elif self.g["linear"]:
            for p, c in ((self.g["p1"], "#d00000"), (self.g["p2"], "#0050ff")):
                self._marks += ax.plot([p[0]], [p[1]], "o", ms=11, mfc="none", mec=c, mew=2.2, zorder=1e6)
        elif self.g.get("center"):
            c = self.g["center"]
            self._marks += ax.plot([c[0]], [c[1]], "x", ms=10, color="#0050ff", mew=2, zorder=1e6)
        self.app.canvas.draw_idle()

    def unmark(self):
        for a in self._marks:
            try:
                a.remove()
            except Exception:
                pass
        self._marks = []

    def fmt(self):
        num = lambda s: calc(s) if s.strip() else 0.0
        h = num(self.h.get())
        dec = int(self.dec.get())
        vars_ = {"dimdec": dec, "dimtdec": dec, "dimadec": dec, "dimtxt": h, "dimasz": h, "dimgap": h * 0.25}
        t = self.tol.get()
        tol, spec = None, None
        text = self.text.get().strip()
        if self._old_spec and text in (f"<> {self._old_spec}", f"<>{self._old_spec}"):
            text = ""                                  # textul pus automat pentru campul vechi
        if t == self.TOL[1]:
            v = abs(num(self.tp.get()))
            tol = (v, v)
        elif t == self.TOL[2]:
            tol = (num(self.tp.get()), num(self.tm.get()))
        elif t in self.TOL[3:]:
            kind = "ISO286" if t == self.TOL[3] else "ISO2768"
            sp = self.spec.get().strip()
            up, dn = tol_dev(kind, sp, self._spec_size())
            tol, spec = (up, -dn), (kind, sp)
            if kind == "ISO286" and text in ("", "<>"):
                text = f"<> {sp}"
        return {"vars": vars_, "tol": tol, "spec": spec,
                "text": "" if text in ("", "<>") else fara_diacritice(text)}

    def _spec_size(self):
        try:
            v = calc(self.val.get())
        except ValueError:
            v = self.g["value"]
        return v if self.regen.get() else self.g["value"]

    def show_spec(self):
        if not hasattr(self, "spec_res"):
            return
        t = self.tol.get()
        if t not in self.TOL[3:]:
            self.spec_res.configure(text="")
            return
        try:
            up, dn = tol_dev("ISO286" if t == self.TOL[3] else "ISO2768", self.spec.get(), self._spec_size())
            f = lambda v: f"{v:+.4f}".rstrip("0").rstrip(".").replace(".", ",") if abs(v) > 1e-12 else "0"
            self.spec_res.configure(text=f"abateri {f(up)} / {f(dn)}  ->  media "
                                         f"{self._spec_size() + (up + dn) / 2:.4f}".replace(".", ","),
                                    foreground="#06c")
        except ValueError as ex:
            self.spec_res.configure(text=str(ex), foreground="#c00")

    def _run(self, **kw):
        try:
            f = self.fmt()
            new = self.app.edit_dimension(self.dim, fmt=f, **kw)
        except Exception as ex:
            self.msg.configure(text=f"Eroare: {ex}", foreground="#c00")
            return
        self._marks = []                       # desenul a fost redesenat
        self.load(new)
        self.msg.configure(text=self.app.status.cget("text"), foreground="#0a5")

    def apply(self):
        nv = None
        try:
            v = calc(self.val.get())
            if self.regen.get() and abs(v - self.g["value"]) > 1e-7:     # 7 zecimale afisate
                nv = v
        except ValueError as ex:
            self.msg.configure(text=f"Valoare: {ex}", foreground="#c00")
            return
        self._run(new_value=nv, side=self.side.get(), rmode=self.rmode.get())

    def move(self):
        self.msg.configure(text="Click pe desen pentru noua pozitie a liniei de cota…", foreground="#06c")
        self.app.set_status("Click pentru noua pozitie a liniei de cota")
        self.app.pick_origin_cb = lambda x, y: self._run(move_to=(x, y))

    def delete(self):
        self.app.replace_entities([self.dim], [], "Cota stearsa. Ctrl+Z = anuleaza")
        self.close()

    def close(self):
        self.unmark()
        self.app.canvas.draw_idle()
        self.app.dim_dialog = None
        self.destroy()


def _round_img(fill, edge, r=7, size=28, ss=4):
    """Dreptunghi rotunjit (antialiasat) pentru fundalul butoanelor; colturile sunt transparente."""
    from PIL import Image as _Im, ImageDraw as _Dr, ImageTk as _Tk
    big = _Im.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0))
    d = _Dr.Draw(big)
    d.rounded_rectangle((0, 0, size * ss - 1, size * ss - 1), radius=r * ss, fill=fill, outline=edge, width=ss)
    return _Tk.PhotoImage(big.resize((size, size), _Im.LANCZOS))


def install_round_buttons(root):
    """Toate butoanele (ttk) primesc fond bleu deschis si colturi rotunjite.
    Stiluri: TButton (toate ferestrele), Tool.TButton / ToolBold.TButton (bara de sus),
    Tool.TRadiobutton (instrumentele din bara - apasat = instrument activ)."""
    st = ttk.Style(root)
    imgs = {k: _round_img(*v) for k, v in {
        "n": ("#e4f0fc", "#a9c9ea"),       # normal
        "h": ("#d2e6fa", "#7fb0e0"),       # mouse deasupra
        "p": ("#b9d7f5", "#5a97d4"),       # apasat
        "s": ("#a8cdf2", "#3b7fc4"),       # instrument activ (selectat)
        "d": ("#eef2f6", "#cfd8e2"),       # dezactivat
    }.items()}
    root._round_imgs = imgs                # pastreaza referintele (altfel imaginile dispar)
    st.element_create("RoundBtn.border", "image", imgs["n"],
                      ("disabled", imgs["d"]), ("pressed", imgs["p"]), ("active", imgs["h"]),
                      border=8, padding=(3, 2), sticky="nsew")
    st.element_create("RoundTool.border", "image", imgs["n"],
                      ("disabled", imgs["d"]), ("selected", imgs["s"]), ("pressed", imgs["p"]),
                      ("active", imgs["h"]), border=8, padding=(3, 2), sticky="nsew")
    lay = lambda el: [(el, {"sticky": "nswe", "children": [
        ("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]})]
    for name, el in (("TButton", "RoundBtn.border"), ("Tool.TButton", "RoundBtn.border"),
                     ("ToolBold.TButton", "RoundBtn.border"), ("Tool.TRadiobutton", "RoundTool.border")):
        st.layout(name, lay(el))
    st.configure("TButton", padding=(8, 2), foreground="#10243a", anchor="center")
    st.map("TButton", foreground=[("disabled", "#9aa5b1")])
    st.configure("Tool.TButton", padding=(3, 2), width=0, font=("Segoe UI", 10), foreground="#10243a")
    st.configure("ToolBold.TButton", padding=(3, 2), width=0, font=("Segoe UI", 10, "bold"), foreground="#1f4e79")
    st.configure("Tool.TRadiobutton", padding=(3, 2), font=("Segoe UI", 10), foreground="#10243a",
                 anchor="center")
    st.map("Tool.TRadiobutton", foreground=[("selected", "#0b2f57")])


class Tooltip:
    """Explicatie care apare cand mouse-ul sta pe un buton."""
    def __init__(self, widget, text, delay=450):
        self.w, self.text, self.delay = widget, text, delay
        self.tip = self.job = None
        if text:
            widget.bind("<Enter>", self._schedule, add="+")
            widget.bind("<Leave>", self._hide, add="+")
            widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _e=None):
        self._cancel()
        self.job = self.w.after(self.delay, self._show)

    def _cancel(self):
        if self.job:
            self.w.after_cancel(self.job)
            self.job = None

    def _show(self):
        if self.tip or not self.w.winfo_viewable():
            return
        title, _, body = self.text.partition("\n")
        x = self.w.winfo_rootx() + 4
        y = self.w.winfo_rooty() + self.w.winfo_height() + 4
        self.tip = tw = tk.Toplevel(self.w)
        tw.wm_overrideredirect(True)
        tw.attributes("-topmost", True)
        fr = tk.Frame(tw, background="#fffdf0", bd=1, relief="solid", padx=10, pady=7)
        fr.pack()
        tk.Label(fr, text=title, font=("Segoe UI", 10, "bold"), background="#fffdf0",
                 foreground="#1f4e79", justify="left").pack(anchor="w")
        if body:
            tk.Label(fr, text=body, font=("Segoe UI", 9), background="#fffdf0", justify="left",
                     wraplength=420).pack(anchor="w", pady=(3, 0))
        tw.update_idletasks()
        sw = self.w.winfo_screenwidth()
        if x + tw.winfo_width() > sw:
            x = sw - tw.winfo_width() - 8
        tw.wm_geometry(f"+{x}+{y}")

    def _hide(self, _e=None):
        self._cancel()
        if self.tip:
            self.tip.destroy()
            self.tip = None


HELP = {
    "stanta": "Stanta progresiva de decupare plana (max 6 pasi, fara indoire)\nPiesa = elementele selectate sau tot "
              "desenul. Calculeaza jocul la taiere, fortele, centrul de presiune, banda (pas, latime, punti) si "
              "pasii; scrie DXF pentru placa taietoare, placa de ghidare, poansoane, planul benzii si fisa PDF.",
    "dxfcheck": "Verificare DXF\nCauta problemele desenului (de obicei la DXF-uri importate): blocuri, elemente 3D "
                "sau cu extrudare inversata, dubluri, suprapuneri, lungimi zero, goluri mici intre capete, contururi "
                "deschise, spline, hasuri, straturi oprite, unitati. Problema aleasa se coloreaza pe desen.",
    "dxfclean": "Curatare DXF\nRepara automat problemele bifate (descompune blocurile, aduce elementele in XY, "
                "sterge dublurile si elementele de lungime zero, reuneste suprapunerile, inchide golurile mici ...). "
                "O singura operatie: Ctrl+Z o anuleaza.",
    "open": "Deschide un fisier DXF\nAfiseaza desenul; cotele si modificarile se pot salva apoi in baza.",
    "new": "Desen nou\nFoaie goala, in milimetri, cu originea 0,0 marcata.",
    "save": "Salveaza\nSalveaza modificarile desenului deschis din baza (daca nu e in baza, il adauga).",
    "saveas": "Salveaza ca… (sageata ▾ de langa Salveaza)\nSalveaza desenul ca fisier DXF oriunde pe disc.",
    "adddb": "Adauga in baza\nPune desenul curent in baza de date (cod, denumire, destinatie, descriere).",
    "fit": "Incadreaza\nArata tot desenul in fereastra (originea 0,0 ramane vizibila).\n"
           "Zoom: rotita mouse-ului. Deplasare: rotita apasata.",
    "": "Selectare\nClick pe o linie/arc = selecteaza tot conturul legat cap la cap (portocaliu).\n"
        "Ctrl+click = adauga/scoate un singur obiect.  Esc = deselecteaza.\n"
        "Dublu-click pe o cota = editarea cotei.",
    "export_profile": "Export profil DXF pentru masina\nSalveaza DOAR geometria profilului selectat "
                      "(sau a intregului desen, daca nu e nimic selectat): linii, arce, cercuri pe stratul 0.\n"
                      "Fara cote, texte, axe, tabele sau blocuri. DXF R12 implicit - acceptat de orice masina "
                      "(electroeroziune, laser, CNC). Verifica si daca conturul e inchis.",
    "horiz": "Cota orizontala\n1) primul punct  2) al doilea punct  3) pozitia liniei de cota.\n"
             "Masoara doar distanta pe X. Punctele se pot da si tastat (X;Y).\n"
             "Click pe o latura dreapta = capetele ei, direct.",
    "vert": "Cota verticala\n1) primul punct  2) al doilea punct  3) pozitia liniei de cota.\nMasoara doar distanta pe Y.\n"
            "Click pe o latura dreapta = capetele ei, direct.",
    "aligned": "Cota aliniata\nMasoara distanta reala (oblica) dintre doua puncte.\n"
               "1) primul punct  2) al doilea punct  3) pozitia liniei de cota.\n"
               "Click pe o latura dreapta (nu pe un capat) = lungimea ei: capetele se iau automat, "
               "ramane doar pozitia liniei de cota.",
    "diam": "Cota de diametru\nClick pe conturul unui cerc/arc; locul click-ului da directia textului.",
    "rad": "Cota de raza\nClick pe conturul unui cerc/arc.",
    "angle": "Cota unghiulara\n1) click pe prima linie  2) click pe a doua linie  3) click unde sa fie arcul cotei.\n"
             "Locul ultimului click alege unghiul masurat (unghiul ascutit, obtuz sau opus) – se vede in timp real.\n"
             "Merge si pe laturile drepte ale poliliniilor. Valoarea se poate modifica apoi parametric "
             "(dublu-click pe cota): latura 2 se roteste in jurul varfului.",
    "dimedit": "Editeaza cota (parametric)\nClick pe o cota (sau dublu-click oriunde fara instrument): valoarea "
               "devine editabila pe desen. Sageata ◀ ▶ (▲ ▼) = se muta capatul din partea ei; fara sageata = "
               "simetric; Enter = aplica, Esc = renunta, ⋯ = fereastra completa.\n"
               "• Trageti de capatul unei cote liniare = intindere / comprimare cu mouse-ul (valoarea apare si "
               "in caseta de langa cursor); punctele fixe (▾ Puncte fixe) raman pe loc.\n"
               "• Valoare noua → desenul se RECALCULEAZA: la cote liniare geometria de dincolo de capatul "
               "ales se intinde (arcele se muta intregi, conturul ramane inchis); la R pe o racordare "
               "aceasta se reface tangent; la Ø cercul isi schimba raza.\n"
               "• Bifa 'Cota impusa' = cota constransa: programul cauta o solutie care o pastreaza.\n"
               "• Text, tolerante, zecimale, inaltime text, mutarea liniei de cota.",
    "holes": "Tabel gauri\nListeaza centrele si diametrele gaurilor; le numeroteaza in desen si le exporta in Excel.",
    "drill": "Gaurire G8x (postprocesor Fidia)\n1. Bifati pozitiile din tabelul de gauri.\n2. Alegeti ciclul: G82 "
             "gaurire, G83 gaurire adanca, G84 tarodare, G85 / G86 alezare.\n3. Alegeti scula: HSS, HSS-Co sau "
             "Carbura (turatia si avansul se calculeaza).\nOperatia intra in programul din tab-ul Postprocesor.",
    "mill": "Frezare contur / pocket (postprocesor Fidia)\nContur exterior, contur interior sau pocket cu insule: "
            "traseul CENTRULUI frezei se calculeaza din start cu raza frezei (fara G41 / G42), mereu in sensul "
            "avansului (frezare concordanta), cu razele minime posibile.\n1. Alegeti operatia si conturul pe desen."
            "\n2. Freza (Ø, dinti, tip), adancimea si pasul in Z.\n3. Calculati traseul, apoi Adauga in program.",
    "coords": "Desenare prin coordonate\nFereastra cu campuri pentru punct, linie (libera / orizontala / "
              "verticala), cerc, arc, dreptunghi. Campurile accepta calcule (ex. 100-2*7,5).",
    "gear": "Roata dintata (macro)\nGenereaza profilul evolventic centrat in origine, cu alezaj si pana "
            "optional si tabel cu datele rotii.",
    "polygon": "Poligon regulat (macro)\nPoligon cu n laturi pe cercul exterior (varfurile pe cerc) sau pe cercul "
               "interior (laturile tangente).\nSelectati intai un cerc: diametrul si centrul se iau de la el.",
    "cons": "Constructie\nSelectati elemente (Ctrl+click = unul, click = tot conturul), apoi Constructie: devin "
            "elemente de constructie (strat CONSTRUCTIE, albastru, linie-punct): liniile devin infinite, arcele cercuri "
            "intregi (se poate opri din ▾). Selectie numai cu elemente de constructie = inapoi in contur.\n"
            "Elementele de constructie nu intra in profil, in export si in tabelul gaurilor.",
    "consprof": "Profil\nClick intr-o zona inchisa de elementele de constructie: se creeaza conturul ei (polilinie "
                "inchisa cu linii si arce, pe stratul 0), cu insulele din interior. Click in alta zona = alt profil.",
    "thread": "Filet (gaura filetata)\nSelectati gaurile (Selectare, Ctrl+click), apoi Filet: cercul devine "
              "gaura de burghiu, plus 3/4 cerc subtire la diametrul nominal (ISO 6410) si nota M10.\n"
              "Filetul se propune dupa diametrul gaurii. Fereastra are si baza de filete M (pas gros si fin).\n"
              "⌖ Cu mouse-ul = fiecare click pe desen pune o gaura filetata; ⬚ Puncte din fereastra = punctele\n"
              "(Punct) si gaurile cuprinse in fereastra trasa devin gauri filetate. Esc = gata.",
    "tol": "Tolerante\nBaza ISO 286 (H7, g6, ajustaje) si ISO 2768 (f, m, c, v).\n▾ = Copie a desenului la "
           "media tolerantelor: fiecare cota tolerata (dublu click pe cota -> Toleranta) e adusa la mijlocul "
           "tolerantei, pentru CNC / electroeroziune.",
    "key": "Alezaj + canal de pana (macro)\nAlezaj (butuc) sau arbore cu canal de pana paralela; b, t1, t2 "
           "standard DIN 6885-1 dupa diametru.\nSelectati intai un cerc: il inlocuieste, cu acelasi centru si diametru.",
    "tutorials": "Tutoriale (F1)\nPasii pentru fiecare instrument de desenare, modificare, cotare si masina,\n"
                 "cu demonstratie automata pe un desen nou si butonul Incearca singur.",
    "manual": "Manual PDF\nDeschide manualul complet al programului (Manual_DXF_Manager.pdf)\n"
              "cu explicatii, exemple, exercitii si valori de control.",
    "axes": "Axe\nBifat = se deseneaza axele X si Y prin origine (linii punct-linie pe stratul AXE).\n"
            "Se pot folosi la cote (agatare pe intersectii, ex. originea) si la oglindire / tangente,\n"
            "dar NU intra in Export profil DXF, Pocket, Offset si nu taie la Trim. Debifat = axele se sterg.",
    "dimshow": "Cote\nBifat = cotele se vad; debifat = cotele se ascund pe ecran (raman in desen si in PDF).\n"
               "Cand alegeti un instrument de cotare, cotele reapar automat.",
    "perp": "Perpendicular (sageata ▾ de langa Paralel)\n"
            "1) click pe LINIA de rotit (sau selectati-o intai cu Selectare si alegeti Perpendicular);\n"
            "2) click pe dreapta fata de care sa devina perpendiculara (linie, latura, axa, linie de constructie).\n"
            "Linia se roteste cu unghiul cel mai mic in jurul punctului de intersectie al celor doua drepte\n"
            "(si al prelungirilor lor) - punctul de intersectie ramane pe loc.",
    "paral": "Paralel (roteste toata piesa)\n"
             "1) click pe o latura DREAPTA a piesei;\n"
             "2) click pe dreapta de referinta (linie, latura altei piese, axa, linie de constructie).\n"
             "Piesa se roteste cu unghiul cel mai mic (cel mult 90°) in jurul mijlocului laturii, pana latura\n"
             "devine paralela cu dreapta aleasa. Gaurile si cotele piesei se rotesc odata cu ea.",
    "gridcopy": "Copiere in grila (sageata ▾ de langa Coincidenta)\n"
                "Click in interiorul unei piese (contur inchis) sau pe conturul oricarui profil: se alege toata\n"
                "piesa (gauri, cote) si punctul de baza. In fereastra: coloane, randuri, pas sau distanta intre\n"
                "piese, unghiul grilei si tabelul pozitiilor (click pe rand = apare / nu apare).",
    "wincopy": "Copiere cu fereastra (sageata ▾ de langa Coincidenta)\n"
               "1) trageti o fereastra in jurul obiectelor de copiat (stanga->dreapta = doar ce e cuprins complet,\n"
               "   dreapta->stanga = si ce e atins; click simplu = un singur obiect; T + Enter = tot desenul);\n"
               "2) click pe PUNCTUL DE BAZA (agatare: capat, centru, intersectie, mijloc...);\n"
               "3) click pe PUNCTUL TINTA: copia se pune astfel incat punctul de baza sa ajunga in punctul tinta.\n"
               "Fiecare click pe alta tinta pune inca o copie; X;Y, @dX;dY (fata de ultima copie) sau\n"
               "@dX;dY*N = N copii la pas egal. Esc / Enter gol = gata, Ctrl+Z = anuleaza ultima copie.",
    "coinc": "Coincidenta (muta toata piesa; sageata ▾ -> Copiere = copii ale piesei, de mai multe ori)\n"
             "1) click pe un PUNCT al profilului (capat, intersectie...), pe o DREAPTA sau pe un ARC / cerc;\n"
             "2) PUNCT: click pe punctul tinta (sau X;Y + Enter) - piesa se muta acolo;\n"
             "   DREAPTA: click pe alta dreapta (si axele) - piesa se muta (si se roteste daca nu sunt\n"
             "   paralele) pana dreptele devin coliniare;\n"
             "   ARC: centrul lui merge in punctul ales sau in centrul altui arc / cerc (click pe el).\n"
             "Piesa = conturul inchis exterior care contine elementul + tot ce e in el (gauri, trasee, cote).",
    "bisect": "Bisectoare\nClick pe prima linie si pe a doua, langa laturile intre care vreti bisectoarea.\n"
              "Lungimea: click (proiectat pe bisectoare), numar + Enter sau Enter gol = cat linia mai scurta.\n"
              "La doua linii paralele se deseneaza direct linia de mijloc dintre ele.",
    "point": "Punct\nClick sau coordonate X;Y + Enter.",
    "line": "Linie intre 2 puncte\nClick pe 2 puncte sau tastati: X;Y   @dx;dy (relativ)   @L<unghi   "
            "sau doar lungimea (pe directia mouse-ului).",
    "pline": "Polilinie\nPuncte succesive. Enter gol / click dreapta = gata; C = inchide conturul.",
    "rect": "Dreptunghi\nPrimul colt, apoi coltul opus (ex. @100;50).",
    "circle": "Cerc\nCentrul, apoi raza (numar), diametrul (d20) sau un click pe circumferinta.\n"
              "Sageata ▾ de langa buton: cerc tangent la 2 linii + raza, cerc tangent la 3 linii.",
    "circ2t": "Cerc tangent la 2 linii + raza\nClick pe prima linie, click pe a doua (langa locul tangentei),\n"
              "apoi raza in fereastra. Pozitia se alege dupa locurile in care ati dat click.",
    "circ3t": "Cerc tangent la 3 linii\nClick pe cele 3 linii, langa locurile in care cercul trebuie sa le atinga\n"
              "(cerc inscris in triunghi sau exinscris, dupa locul click-urilor).",
    "arc3": "Arc prin 3 puncte\nPunct de start, un punct de pe arc, punct final.",
    "slot": "Canal alungit drept\nCentrul primului capat, centrul celui de-al doilea capat (X;Y, @dx;dy, @L<unghi\n"
            "sau lungimea pe directia mouse-ului), apoi latimea (numar + Enter sau click pe margine).\n"
            "Sageata ▾ de langa buton: canal drept / canal pe cerc.",
    "slotarc": "Canal alungit pe cerc\nCentrul cercului axei, inceputul axei (da raza si unghiul de start),\n"
               "sfarsitul axei (unghiul de sfarsit, sens trigonometric; sau unghiul tastat, ex. <90),\n"
               "apoi latimea (numar + Enter sau click pe margine).",
    "tangent": "Tangenta\nClick pe primul cerc pe partea dorita, apoi pe al doilea.\n"
               "Aceeasi parte = tangenta exterioara, parti opuse = interioara. Se vede in timp real.",
    "trim": "Trim (taiere)\nClick pe portiunea de eliminat; se taie pana la cele mai apropiate intersectii.\n"
            "Merge si pe elementele de constructie: o linie infinita taiata devine segment sau linie\n"
            "semi-infinita. Liniile infinite taie si ele celelalte elemente.",
    "brk": "Separare profil (din ▾ de langa Trim)\nClick pe profil (tot conturul legat se alege), apoi:\n"
           "- click pe un punct al profilului (agatare: capat, mijloc, intersectie) = intrerupere acolo;\n"
           "- click pe o linie, o linie de constructie sau alt profil = intrerupere la toate intersectiile.\n"
           "Poliliniile raman polilinii (deschise in punctele alese); cercul cere minim 2 puncte.\n"
           "Dupa separare, Selectare alege doar bucata pe care se da click.",
    "sepjoin": "Inchidere profil (din ▾ de langa Trim) - inversul Separarii\nClick pe o bucata: toate punctele de "
               "separare ale conturului se desfiinteaza,\nbucatile se reunesc (polilinia redevine una, inchisa daca "
               "inelul se inchide).",
    "troc": "Frezare trocoidala\nClick pe profil (deschis sau inchis). In fereastra: scula, latimea canalului,\n"
            "avansul pe bucla, pozitia canalului (exterior / interior / stanga / dreapta / centrat), adaosul.\n"
            "Rezulta o singura polilinie (bucle) pe stratul TROCOIDAL.",
    "pocket": "Pocket (golire)\nClick pe conturul INCHIS de golit; insulele (contururi inchise din interior)\n"
              "se gasesc singure. In fereastra: diametrul sculei, pasul lateral, adaosul.\n"
              "Rezulta traseul centrului sculei ca polilinie DESCHISA pe stratul POCKET.",
    "extend": "Prelungire pana la un element\nClick pe elementul de prelungit, langa capatul care creste,\n"
              "apoi click pe elementul limita. Daca limita nu e atinsa, se foloseste prelungirea ei.\n"
              "Merge pe linii, arce si capetele poliliniilor deschise. Limita poate fi si un cerc,\n"
              "un element de constructie sau o linie infinita.",
    "extend2": "Prelungire la intersectie\nClick pe primul element langa capatul de prelungit, apoi pe al doilea.\n"
               "Amandoua se prelungesc (sau se scurteaza) pana in punctul lor de intersectie.\n"
               "Daca al doilea e un cerc (sau o polilinie inchisa, o linie infinita), se prelungeste doar primul\n"
               "pana la el.",
    "offset": "Offset (paralela) pe tot conturul\nTastati distanta + Enter: 5 = spre exterior, -5 = spre interior,\n"
              "s5 (sau ±5, +-5) = simetric: o copie de fiecare parte, la 5 mm.\n"
              "Click pe contur (linie, arc, cerc, polilinie) - se ia tot conturul legat.\n"
              "Contur deschis: exteriorul formei inchise imaginar intre capete; linie dreapta: + = sus / dreapta.",
    "join": "Uneste segmentele\nTrageti o fereastra peste segmente (stanga->dreapta = cuprinse complet,\n"
            "dreapta->stanga = si cele atinse), click pe un element (contur legat) sau T + Enter (tot desenul).\n"
            "In fereastra Uneste: toleranta pentru goluri, eliminarea suprapunerilor, rezultatul vazut pe desen.",
    "fillet": "Racordare (fillet)\nClick pe coltul de rotunjit, tastati raza + Enter.\n"
              "Merge intre linii si arce (linie-linie, linie-arc, arc-arc), si in polilinii.\n"
              "La doua linii care se intersecteaza: click in coltul care ramane.\n"
              "Raza 0 = colt ascutit. Raza ramane memorata: click + Enter pentru acelasi R.",
    "chamfer": "Tesire (chamfer)\nTastati distanta (5) sau distantele (5;3) + Enter, apoi click pe cele 2 linii.",
    "mirror": "Oglindire\nClick pe obiecte (T = toate), Enter, apoi click pe o LINIE (axa) sau 2 puncte ale axei.\n"
              "Puteti pastra originalul sau il puteti muta in oglinda.",
    "rotate": "Rotire in jurul unui punct\nSelectati obiectele (T = toate), Enter; in fereastra: centrul X, Y\n"
              "(sau click pe desen) si unghiul. Originalul se muta.",
    "rotcopy": "Rotire-copiere in jurul unui punct\nSelectati obiectele, Enter; in fereastra: centrul, unghiul,\n"
               "numarul de repetari si pozitiile care nu apar (tabel cu toate pozitiile).",
    "move": "Translatie (mutare / copiere)\nSelectati obiectele (T = toate), Enter; in fereastra: dX, dY\n"
            "(sau din 2 puncte pe desen) si numarul de copii (0 = obiectele se muta).",
    "erase": "Sterge\nClick pe obiectul de sters (se evidentiaza inainte de click).\n"
             "Fereastra: trageti cu mouse-ul apasat. Stanga->dreapta = se sterg doar obiectele cuprinse complet;\n"
             "dreapta->stanga = si cele atinse de fereastra (inclusiv liniile infinite de constructie).\n"
             "Tasta Delete sterge obiectele selectate. Ctrl+Z = anuleaza.",
    "undo": "Anuleaza (Ctrl+Z)\nAnuleaza ultima operatie (cote, desenare, trim, editare cota…).",
    "cmd": "Linia de comanda\nCoordonate: 10;20   @50;0   @80<30\nValori: raza, distanta, unghi;copii.\n"
           "Accepta calcule: (100-2*7,5)/2   sqrt(2)*10   cos(30)*40.\nPuteti tasta direct pe desen.",
    "ortho": "Orto (F8)\nLiniile desenate cu mouse-ul sunt doar orizontale/verticale.",
    "snap": "Agatare (F3)\nCursorul se prinde de capete, mijloace, centre, intersectii (patrat verde).",
    "grid": "Grila (F7)\nRetea de linii ajutatoare pe ecran, pornind din originea 0,0 (nu intra in DXF/PDF).\n"
            "Nodurile grilei sunt puncte de agatare: cursorul se prinde de nodul cel mai apropiat "
            "(patrat verde). Punctele desenului (capete, centre...) au prioritate fata de noduri.",
    "gridstep": "Pasul grilei [mm]\nauto = se adapteaza la zoom (1, 2, 5, 10, 20, 50...).\n"
                "Sau alegeti / tastati un pas fix (ex. 2,5) + Enter.",
    "txth": "Inaltimea textului cotelor [mm]\nLa schimbare se actualizeaza toate cotele din desen "
            "(text, sageti, distante).\nCtrl+Z = anuleaza.",
    "dec": "Zecimale\nNumarul de zecimale al cotelor. La schimbare se actualizeaza toate cotele din desen\n"
           "(Ctrl+Z = anuleaza).",
    "zeros": "Fara zerouri finale\nBifat: 290 in loc de 290,0000000. Se aplica imediat tuturor cotelor din desen.",
}


# ============================================================ aplicatia
MODES = [("Fara", None), ("Aliniata", "aligned"), ("Orizontala", "horiz"),
         ("Verticala", "vert"), ("Diametru Ø", "diam"), ("Raza R", "rad")]
MODE_HINT = {
    "aligned": "Cota aliniata: primul punct (sau click pe o latura dreapta = lungimea ei)",
    "consprof": "Profil: click intr-o zona inchisa de elementele de constructie = conturul ei (Esc = gata)",
    "horiz": "Cota orizontala: primul punct",
    "vert": "Cota verticala: primul punct",
    "diam": "Cota diametru: click pe cerc / arc (unghiul da pozitia textului)",
    "rad": "Cota raza: click pe cerc / arc",
    "angle": "Cota unghiulara: click pe prima linie",
    "dimedit": "Editeaza cota: click pe o cota -> valoare noua pe desen, sageata = partea care se muta (fara = "
               "simetric), Enter; trageti capatul unei cote "
               "liniare = intindere / comprimare (punctele fixe raman pe loc)",
    "fixpt": "Puncte fixe: click pe un punct al desenului = punct fix (nu se misca la intindere); click pe un punct "
             "fix = il scoate.  Esc = gata",
    "point": "Punct: click sau coordonate X;Y + Enter",
    "line": "Linie: primul punct (click sau coordonate X;Y + Enter)",
    "tangent": "Tangenta: click pe primul cerc/arc (langa locul tangentei) sau pe un punct",
    "trim": "Trim: click pe portiunea de taiat (se taie pana la cele mai apropiate intersectii)",
    "brk": "Separare profil: click pe profilul de intrerupt",
    "brk2": "Click pe un punct al profilului sau pe o linie / alt profil care il intersecteaza;  Esc = alt profil",
    "sepjoin": "Inchidere profil: click pe o bucata a profilului separat - bucatile se reunesc",
    "extend": "Prelungire: click pe elementul de prelungit, langa capatul care trebuie sa creasca",
    "pocket": "Pocket: click pe conturul inchis de golit (insulele din interior se gasesc singure)",
    "troc": "Frezare trocoidala: click pe profilul de urmarit (linie, arc, polilinie, cerc)",
    "extend2": "Prelungire la intersectie: click pe primul element, langa capatul de prelungit",
    "offset": "Offset: tastati distanta + Enter (5 = spre exterior, -5 = spre interior, s5 = simetric), "
              "apoi click pe contur",
    "join": "Uneste: trageti o fereastra peste segmente, click pe un element sau T + Enter = tot desenul",
    "fillet": "Racordare: click pe coltul de rotunjit (patratul verde arata coltul), apoi raza + Enter",
    "chamfer": "Chamfer: tastati distanta (ex. 5 sau 5;3) + Enter, apoi click pe cele 2 linii",
    "mirror": "Oglindire: click pe obiecte (T = toate), apoi Enter / click dreapta",
    "rotate": "Rotire: click pe obiecte (T = toate), apoi Enter / click dreapta",
    "rotcopy": "Rotire-copiere: click pe obiecte (T = toate), apoi Enter / click dreapta",
    "move": "Translatie: click pe obiecte (T = toate), apoi Enter / click dreapta",
    "pline": "Polilinie: puncte succesive. Click dreapta / Enter gol = gata, C = inchide",
    "rect": "Dreptunghi: primul colt",
    "circle": "Cerc: centrul",
    "circ2t": "Cerc tangent la 2 linii: click pe prima linie (langa locul tangentei)",
    "circ3t": "Cerc tangent la 3 linii: click pe prima linie (langa locul tangentei)",
    "arc3": "Arc prin 3 puncte: punctul de start",
    "slot": "Canal alungit drept: centrul primului capat",
    "bisect": "Bisectoare: click pe prima linie, langa latura unghiului",
    "coinc": "Coincidenta: click pe un punct, o dreapta sau un arc al piesei de mutat (▾ = Copiere)",
    "wincopy": "Copiere cu fereastra: trageti o fereastra in jurul obiectelor de copiat (click = un obiect, "
               "T + Enter = tot), apoi punctul de baza si punctul tinta",
    "gridcopy": "Copiere grila: click in INTERIORUL piesei sau pe conturul ei = piesa + punctul de baza "
                "(capat / centru agatat sau punctul liber); in fereastra: coloane, randuri, pas, tabelul pozitiilor",
    "paral": "Paralel: click pe latura dreapta a piesei care trebuie sa devina paralela, apoi pe dreapta de referinta",
    "perp": "Perpendicular: click pe LINIA de rotit (sau selectati-o inainte), apoi pe dreapta fata de care sa fie "
            "perpendiculara - linia se roteste in jurul punctului de intersectie",
    "slotarc": "Canal pe cerc: centrul cercului axei",
    "erase": "Sterge: click pe obiect sau trageti o fereastra (stanga->dreapta = cuprinse complet, "
             "dreapta->stanga = si cele atinse)",
}
def slot_straight(p1, p2, w):
    """Canal alungit drept: centrele capetelor p1, p2, latimea w -> varfuri LWPOLYLINE (x, y, bulge) sau mesaj."""
    L = math.dist(p1, p2)
    h = w / 2
    if h <= 1e-9:
        return "latimea canalului trebuie > 0"
    if L <= 1e-9:
        return "centrele capetelor coincid"
    u = ((p2[0] - p1[0]) / L, (p2[1] - p1[1]) / L)
    n = (-u[1] * h, u[0] * h)
    return [(p1[0] - n[0], p1[1] - n[1], 0.0), (p2[0] - n[0], p2[1] - n[1], 1.0),
            (p2[0] + n[0], p2[1] + n[1], 0.0), (p1[0] + n[0], p1[1] + n[1], 1.0)]


def slot_arc(c, R, a1, a2, w):
    """Canal alungit pe cerc: axa = arcul de centru c, raza R, de la a1 la a2 (grade, sens trigonometric),
    latimea w -> varfuri LWPOLYLINE (x, y, bulge) sau mesaj."""
    h = w / 2
    s = (a2 - a1) % 360.0
    if h <= 1e-9:
        return "latimea canalului trebuie > 0"
    if s < 1e-6:
        return "unghiul canalului e zero"
    if h >= R - 1e-9:
        return f"latimea ({w:g}) trebuie sa fie mai mica decat diametrul axei ({2 * R:g})"
    if 2 * R * math.sin(math.radians(360.0 - s) / 2) < 2 * h + 1e-9 and s > 180:
        return "capetele canalului se suprapun - micsorati unghiul sau latimea"
    b = math.tan(math.radians(s) / 4)
    e = lambda a, r: (c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)))
    return [(*e(a1, R + h), b), (*e(a2, R + h), 1.0), (*e(a2, R - h), -b), (*e(a1, R - h), 1.0)]


def bulge_xy(verts, closed=True, n=24):
    """Puncte pentru desen (previzualizare) dintr-o lista (x, y, bulge)."""
    xs, ys = [], []
    m = len(verts)
    for i in range(m if closed else m - 1):
        x1, y1, b = verts[i]
        x2, y2 = verts[(i + 1) % m][:2]
        if abs(b) < 1e-12:
            xs += [x1, x2]
            ys += [y1, y2]
            continue
        th = 4 * math.atan(b)                       # unghiul la centru (cu semn)
        d = math.dist((x1, y1), (x2, y2))
        r = d / (2 * math.sin(abs(th) / 2))
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        hh = r * math.cos(th / 2) * (1 if b > 0 else -1)   # distanta coarda - centru (cu semn)
        cx, cy = mx - (y2 - y1) / d * hh, my + (x2 - x1) / d * hh
        a0 = math.atan2(y1 - cy, x1 - cx)
        for k in range(n + 1):
            a = a0 + th * k / n
            xs.append(cx + r * math.cos(a))
            ys.append(cy + r * math.sin(a))
    return xs, ys


DRAW_ROW = [("Punct", "point"), ("Linie", "line"), ("Polilinie", "pline"), ("Dreptunghi", "rect"),
            ("Cerc", "circle"), ("Arc 3p", "arc3"), ("Tangenta", "tangent"), ("Bisectoare", "bisect"),
            ("Canal alungit", "slot"), ("Canal pe cerc", "slotarc")]
EDIT_ROW = [("Trim", "trim"), ("Separare profil", "brk"), ("Inchidere profil", "sepjoin"), ("Prelungire", "extend"), ("Prelungire la intersectie", "extend2"),
            ("Offset", "offset"), ("Uneste", "join"), ("Fillet (racordare)", "fillet"),
            ("Chamfer (tesire)", "chamfer"), ("Oglindire", "mirror"),
            ("Rotire", "rotate"), ("Rotire-copiere", "rotcopy"), ("Translatie", "move"), ("Coincidenta", "coinc"), ("Sterge", "erase")]
DRAW_TOOLS = DRAW_ROW + EDIT_ROW
PICK_TOOLS = ("consprof", "paral", "perp", "erase", "trim", "brk", "sepjoin", "offset", "tangent", "fillet", "chamfer", "mirror", "rotate", "rotcopy", "move",
              "circ2t", "circ3t", "extend", "extend2", "pocket", "troc", "join", "bisect", "coinc", "gridcopy",
              "wincopy")
CIRCLE_KINDS = [("◯ Cerc", "circle", "Centru + raza / diametru"),
                ("◯ Cerc 2T+R", "circ2t", "Tangent la 2 linii + raza"),
                ("◯ Cerc 3T", "circ3t", "Tangent la 3 linii")]
SLOT_KINDS = [("⊂⊃ Canal", "slot", "Canal alungit drept"),
              ("◡ Canal", "slotarc", "Canal alungit pe cerc")]
BAR_LINE = "#1f3a5f"                   # linia subtire albastru inchis dintre grupurile / randurile din bara
SEL_TOOLS = ("mirror", "rotate", "rotcopy", "move")                        # au faza de selectie
DRAW_MODES = {m for _, m in DRAW_TOOLS}
DIM_LINEAR = ("aligned", "horiz", "vert")
NEXT_HINT = {
    ("line", 1): "Linie: al doilea punct (click sau X;Y, @dx;dy, @L<unghi, sau lungime)",
    ("tangent", 1): "Tangenta: click pe al doilea cerc/arc sau punct",
    ("pline", 1): "Polilinie: punctul urmator",
    ("rect", 1): "Dreptunghi: coltul opus (ex. @100;50)",
    ("circle", 1): "Cerc: raza (numar), d+diametru (ex. d20) sau click pe circumferinta",
    ("arc3", 1): "Arc: un punct de pe arc",
    ("arc3", 2): "Arc: punctul final",
    ("slot", 1): "Canal: centrul celui de-al doilea capat (X;Y, @dx;dy, @L<unghi sau lungimea)",
    ("slot", 2): "Canal: latimea (numar + Enter) sau click pe marginea canalului",
    ("slotarc", 1): "Canal pe cerc: inceputul axei (click sau X;Y; @R<unghi fata de centru)",
    ("slotarc", 2): "Canal pe cerc: sfarsitul axei (click, X;Y sau <unghi), sens trigonometric",
    ("slotarc", 3): "Canal pe cerc: latimea (numar + Enter) sau click pe marginea canalului",
}


# ------------------------------------------------------------ modul optional: Stanta (stanta.py)
def load_stanta():
    """Modulul optional stanta.py (stante progresive de decupare) -> modulul sau None.
    Lipseste in varianta portabila "doar DXF" (build_portabil.py --doar-dxf); cu variabila de mediu
    DXF_FARA_STANTA=1 programul se poarta ca acea varianta (pentru verificari). Cand exista, adauga butonul
    Stanta de deasupra desenului si tutorialul lui (stanta.TUTORIAL)."""
    if os.environ.get("DXF_FARA_STANTA"):
        return None
    sys.modules.setdefault("dxf_manager", sys.modules[__name__])
    try:
        import stanta
    except ImportError:
        return None
    if getattr(stanta, "TUTORIAL", None) and stanta.TUTORIAL not in TUTORIALS:
        TUTORIALS.append(stanta.TUTORIAL)
    return stanta


# ------------------------------------------------------------ TUTORIALE (butonul Tutoriale / F1)
# Fiecare tutorial: categorie, titlu, vedere (x0, x1, y0, y1), incearca (actiuni), introducere, pasi, sfat.
# Pas = (text, [actiuni]); actiuni: ("tool", m) ("typ", s) ("click", x, y) ("sel",) = Enter dupa selectie
# ("kind", "circle"/"slot", m) ("set", dialog, cheie, valoare) ("apply", dialog) ("coords",)
_TRI = [("tool", "pline"), ("typ", "0;0"), ("typ", "100;0"), ("typ", "0;70"), ("typ", "C")]
_RECT = [("tool", "rect"), ("typ", "0;0"), ("typ", "@80;50")]
_RECT_SEP = [("tool", "rect"), ("typ", "0;0"), ("typ", "@100;60")]
TUTORIALS = [
    ("Desenare", "Punct", (-20, 100, -20, 60), [("tool", "point")],
     "Un punct marcat (cerc cu cruce). Util ca reper, centru de gaura sau punct de agatare.",
     [("Alegeti Punct din grupul Desenare.", [("tool", "point")]),
      ("Tastati coordonatele: 20, Tab, 10 si Enter (campurile X si Y apar langa cursor).", [("typ", "20;10")]),
      ("Sau dati click direct pe desen (agatarea si grila ajuta la pozitionare).", [("click", 60, 30)])],
     "Coordonatele pot fi si calcule: 100/3;2*7,5."),
    ("Desenare", "Linie", (-20, 120, -20, 80), [("tool", "line")],
     "Linie intre doua puncte. Punctele se dau cu click sau tastate.",
     [("Alegeti Linie.", [("tool", "line")]),
      ("Primul punct: tastati 0;0 + Enter.", [("typ", "0;0")]),
      ("Al doilea punct relativ: @60;0 + Enter (60 mm pe X fata de punctul anterior). Linia e gata.",
       [("typ", "@60;0")]),
      ("Linie noua din 60;0 ...", [("typ", "60;0")]),
      ("... cu lungime si unghi: @40<90 = 40 mm la 90 grade (in sus).", [("typ", "@40<90")]),
      ("Inca una oblica: 0;0 apoi @50<30.", [("typ", "0;0"), ("typ", "@50<30")])],
     "Dupa primul punct puteti tasta doar lungimea: linia merge pe directia mouse-ului. Orto (F8) = doar "
     "orizontal / vertical."),
    ("Desenare", "Caseta de langa cursor", (-20, 120, -20, 80), [("tool", "line")],
     "Langa cursor apare o caseta cu valorile elementului desenat: X si Y pentru un punct, lungimea si unghiul "
     "la linie si polilinie, latimea si inaltimea la dreptunghi, raza si diametrul la cerc. Valorile urmaresc "
     "mouse-ul; ce tastati ramane fixat (camp portocaliu) si mouse-ul mai da doar restul.",
     [("Alegeti Linie. Miscati mouse-ul pe desen: X si Y din caseta il urmaresc.", [("tool", "line")]),
      ("Tastati 10 (intra direct in X), Tab, 20 (in Y), Enter: primul punct este 10;20.", [("di", {"x": "10", "y": "20"})]),
      ("Acum caseta arata L si ∠. Tastati 60, Tab, 30, Enter: linie de 60 mm la 30 de grade.",
       [("di", {"L": "60", "a": "30"})]),
      ("Linie noua: click pe 0;0, tastati doar 40 (L fixat) si dati click in directia dorita - linia are "
       "exact 40 mm.", [("di", {"x": "0", "y": "0"}), ("di", {"L": "40", "a": "90"})]),
      ("Dreptunghi: primul colt 0;0, apoi Latime 50, Tab, Inaltime 30, Enter.",
       [("tool", "rect"), ("di", {"x": "0", "y": "0"}), ("di", {"w": "50", "h": "30"})]),
      ("Cerc: centrul 25;15, apoi Tab pana la Ø, tastati 10 si Enter (R se calculeaza singur).",
       [("tool", "circle"), ("di", {"x": "25", "y": "15"}), ("di", {"d": "10"})])],
     "Semnul latimii / inaltimii dreptunghiului vine din partea in care e mouse-ul; cu + sau - in fata "
     "semnul este cel tastat. In orice camp merge si scrierea clasica: @60;0, @40<90, C (inchide polilinia), "
     "d20 (diametru). Esc = renunta, campurile se elibereaza."),
    ("Desenare", "Polilinie", (-20, 110, -20, 70), [("tool", "pline")],
     "Contur din mai multe segmente legate. C inchide conturul, Enter gol / click dreapta il termina deschis.",
     [("Alegeti Polilinie.", [("tool", "pline")]),
      ("Puncte: 0;0, apoi 80;0.", [("typ", "0;0"), ("typ", "80;0")]),
      ("Relativ: @0;40, apoi @-80;0.", [("typ", "@0;40"), ("typ", "@-80;0")]),
      ("Tastati C + Enter: conturul se inchide.", [("typ", "C")])],
     "Polilinia inchisa se poate folosi direct la Offset, Pocket, Trocoidal sau Export profil."),
    ("Desenare", "Dreptunghi", (-20, 120, -20, 70), [("tool", "rect")],
     "Dreptunghi dat prin doua colturi opuse; rezulta o polilinie inchisa.",
     [("Alegeti Dreptunghi.", [("tool", "rect")]),
      ("Primul colt: 0;0.", [("typ", "0;0")]),
      ("Coltul opus relativ: @100;50 (latime 100, inaltime 50).", [("typ", "@100;50")])],
     "Pentru colturi rotunjite folositi apoi Racordare pe fiecare colt."),
    ("Desenare", "Cerc", (-20, 160, -20, 70), [("kind", "circle", "circle")],
     "Cerc dat prin centru si raza sau diametru.",
     [("Alegeti Cerc.", [("kind", "circle", "circle")]),
      ("Centrul: 40;25.", [("typ", "40;25")]),
      ("Raza: tastati 20 + Enter.", [("typ", "20")]),
      ("Alt cerc: centrul 110;25, diametrul d30 (litera d in fata = diametru).", [("typ", "110;25"), ("typ", "d30")])],
     "Raza se poate da si cu un click pe circumferinta; valoarea se vede in bara de stare."),
    ("Desenare", "Cerc tangent la 2 linii + raza", (-20, 120, -20, 80), [("kind", "circle", "circ2t")],
     "Cerc de raza data care atinge doua linii (racordare libera, fara sa taie liniile).",
     [("Desenam un triunghi: polilinie 0;0  100;0  0;70  C.", _TRI),
      ("Sageata ▾ de langa Cerc → Tangent la 2 linii + raza.", [("kind", "circle", "circ2t")]),
      ("Click pe latura de jos, langa coltul din stanga.", [("click", 20, 0)]),
      ("Click pe latura din stanga, langa acelasi colt.", [("click", 0, 15)]),
      ("In fereastra tastati raza 10 + Enter: cercul are centrul in 10;10.",
       [("set", "tc_dialog", None, "10"), ("apply", "tc_dialog")])],
     "Pozitia cercului se alege dupa locul click-urilor: dati click langa punctele de tangenta dorite."),
    ("Desenare", "Cerc tangent la 3 linii", (-20, 120, -20, 80), [("kind", "circle", "circ3t")],
     "Cerc care atinge trei linii (de ex. cercul inscris intr-un triunghi). Raza se calculeaza singura.",
     [("Triunghiul: polilinie 0;0  100;0  0;70  C.", _TRI),
      ("Sageata ▾ de langa Cerc → Tangent la 3 linii.", [("kind", "circle", "circ3t")]),
      ("Click pe cele trei laturi, la mijlocul lor.", [("click", 50, 0), ("click", 0, 35), ("click", 50, 35)])],
     "Click-urile langa prelungirile laturilor dau cercurile exinscrise."),
    ("Desenare", "Arc prin 3 puncte", (-20, 120, -20, 70), [("tool", "arc3")],
     "Arc dat de punctul de start, un punct oarecare de pe arc si punctul final.",
     [("Alegeti Arc 3p.", [("tool", "arc3")]),
      ("Start: 0;0.", [("typ", "0;0")]),
      ("Un punct de pe arc: 50;25.", [("typ", "50;25")]),
      ("Punctul final: 100;0.", [("typ", "100;0")])],
     "Arcul trece exact prin cele trei puncte; raza se vede in timp real."),
    ("Desenare", "Tangenta la doua cercuri", (-40, 130, -50, 50), [("tool", "tangent")],
     "Linie tangenta la doua cercuri (sau la un cerc dintr-un punct).",
     [("Doua cercuri: 0;0 cu raza 20 si 100;0 cu raza 12.",
       [("tool", "circle"), ("typ", "0;0"), ("typ", "20"), ("typ", "100;0"), ("typ", "12")]),
      ("Alegeti Tangenta.", [("tool", "tangent")]),
      ("Click pe primul cerc sus, apoi pe al doilea tot sus: tangenta exterioara de sus.",
       [("click", 0, 20), ("click", 100, 12)]),
      ("La fel jos: tangenta exterioara de jos.", [("click", 0, -20), ("click", 100, -12)])],
     "Parti opuse (sus pe primul, jos pe al doilea) = tangenta interioara (in cruce)."),
    ("Desenare", "Bisectoare (linia de la jumatatea unghiului)", (-30, 130, -20, 100), [("tool", "bisect")],
     "Linie care imparte in doua unghiul dintre doua linii; la linii paralele, linia de mijloc dintre ele.",
     [("Doua linii din origine: 0;0-100;0 si 0;0 la 60 grade (@80<60).",
       [("tool", "line"), ("typ", "0;0"), ("typ", "100;0"), ("typ", "0;0"), ("typ", "@80<60")]),
      ("Alegeti Bisectoare; click pe linia orizontala, apoi pe cea inclinata (langa laturile unghiului).",
       [("tool", "bisect"), ("click", 50, 0), ("click", 20, 34.64)]),
      ("Lungimea: tastati 50 + Enter (sau click, sau Enter gol). Bisectoarea iese la 30 grade.", [("typ", "50")]),
      ("Paralele: linii 0;60-100;60 si 20;80-120;80, apoi Bisectoare pe amandoua: linia de mijloc la y = 70.",
       [("tool", "line"), ("typ", "0;60"), ("typ", "100;60"), ("typ", "20;80"), ("typ", "120;80"),
        ("tool", "bisect"), ("click", 50, 60), ("click", 50, 80)])],
     "Laturile unghiului se aleg dupa locul click-urilor; click dincolo de varf = unghiul suplementar."),
    ("Desenare", "Canal alungit drept", (-20, 90, -30, 40), [("kind", "slot", "slot")],
     "Canal cu capete semicirculare (gaura alungita), dat prin centrele capetelor si latime.",
     [("Alegeti Canal (sageata ▾ → Canal alungit drept).", [("kind", "slot", "slot")]),
      ("Centrul primului capat: 0;0.", [("typ", "0;0")]),
      ("Centrul celui de-al doilea: @60<0 (60 mm spre dreapta).", [("typ", "@60<0")]),
      ("Latimea: 12 + Enter.", [("typ", "12")])],
     "Latimea se poate da si cu un click pe marginea dorita a canalului."),
    ("Desenare", "Canal pe cerc", (-70, 70, -20, 70), [("kind", "slot", "slotarc")],
     "Canal curbat, a carui axa este un arc de cerc.",
     [("Sageata ▾ de langa Canal → Canal alungit pe cerc.", [("kind", "slot", "slotarc")]),
      ("Centrul cercului axei: 0;0.", [("typ", "0;0")]),
      ("Inceputul axei: @50<30 (raza 50, unghiul 30 grade).", [("typ", "@50<30")]),
      ("Sfarsitul axei: <150 (unghiul absolut 150 grade, sens trigonometric).", [("typ", "<150")]),
      ("Latimea: 10 + Enter.", [("typ", "10")])],
     "In loc de <150 puteti tasta 120 = cate grade parcurge canalul de la inceput."),
    ("Desenare", "Fereastra Coordonate", (-20, 120, -20, 70), [("coords",)],
     "Desenare doar din valori: punct, linie, cerc, arc, dreptunghi, canale. In campuri merg calcule.",
     [("Butonul Coordonate... din grupul Macro deschide fereastra.", [("coords",)]),
      ("Alegeti tabul (ex. Cerc), completati campurile si apasati Deseneaza.", [])],
     "Util cand aveti toate cotele din desenul de executie."),
    ("Modificare", "Trim (taiere)", (-20, 120, -40, 40), [("tool", "trim")],
     "Sterge portiunea unui element pana la cele mai apropiate intersectii.",
     [("Doua linii in cruce: 0;0 - 100;0 si 50;-30 - 50;30.",
       [("tool", "line"), ("typ", "0;0"), ("typ", "100;0"), ("typ", "50;-30"), ("typ", "50;30")]),
      ("Alegeti Trim.", [("tool", "trim")]),
      ("Click pe portiunea de eliminat: partea dreapta a liniei orizontale.", [("click", 80, 0)]),
      ("Click pe partea de sus a liniei verticale.", [("click", 50, 20)])],
     "Un element netaiat de nimic se sterge intreg."),
    ("Modificare", "Separare profil", (-20, 120, -30, 90), [("call", "set_trim_kind_brk")],
     "Intrerupe un profil intr-un punct sau la intersectiile cu o linie / alt profil (fara sa stearga nimic).",
     [("Un dreptunghi 0;0 - 100;60 si o linie verticala 50;-20 - 50;80.",
       _RECT_SEP + [("tool", "line"), ("typ", "50;-20"), ("typ", "50;80"), ("typ", "")]),
      ("Alegeti Separare profil din sageata ▾ de langa Trim.", [("call", "set_trim_kind_brk")]),
      ("Click pe profil: latura din dreapta a dreptunghiului (tot conturul se alege).", [("click", 100, 30)]),
      ("Click pe linia verticala: dreptunghiul se intrerupe in cele 2 intersectii -> 2 polilinii deschise.",
       [("click", 50, 30)])],
     "Click pe un punct al profilului (agatare: capat, mijloc, intersectie) il intrerupe chiar acolo. Dupa "
     "separare, Selectare alege doar bucata pe care se da click."),
    ("Modificare", "Inchidere profil", (-20, 120, -30, 90), [("call", "set_trim_kind_sepjoin")],
     "Inversul Separarii: bucatile unui profil separat se reunesc intr-un singur contur.",
     [("Un dreptunghi separat in 2 bucati de linia verticala 50;-20 - 50;80.",
       _RECT_SEP + [("tool", "line"), ("typ", "50;-20"), ("typ", "50;80"), ("typ", ""),
                    ("call", "set_trim_kind_brk"), ("click", 100, 30), ("click", 50, 30)]),
      ("Alegeti Inchidere profil din sageata ▾ de langa Trim.", [("call", "set_trim_kind_sepjoin")]),
      ("Click pe una din bucati: dreptunghiul redevine o polilinie inchisa.", [("click", 100, 30)])],
     "Liniile de pe aceeasi dreapta si arcele de pe acelasi cerc se contopesc; Ctrl+Z anuleaza."),
    ("Modificare", "Prelungire", (-20, 120, -30, 50), [("tool", "extend")],
     "Lungeste un element pana la alt element (limita).",
     [("Linie 0;0 - 50;0 si limita verticala 100;-20 - 100;40.",
       [("tool", "line"), ("typ", "0;0"), ("typ", "50;0"), ("typ", "100;-20"), ("typ", "100;40")]),
      ("Alegeti Prelungire.", [("tool", "extend")]),
      ("Click pe linia de prelungit, langa capatul care creste.", [("click", 45, 0)]),
      ("Click pe limita: linia ajunge la 100;0.", [("click", 100, 30)])],
     "La intersectie: click pe doua elemente - amandoua se prelungesc pana la coltul lor."),
    ("Modificare", "Offset (copie paralela)", (-20, 100, -20, 70), [("tool", "offset")],
     "Copie paralela a unui contur: + = spre exterior, - = spre interior.",
     [("Dreptunghi 0;0  @80;50.", _RECT),
      ("Alegeti Offset si tastati 5 + Enter.", [("tool", "offset"), ("typ", "5")]),
      ("Click pe contur: copia exterioara la 5 mm.", [("click", 40, 0)]),
      ("Tastati -5 + Enter si click din nou pe dreptunghiul initial: copia interioara.",
       [("typ", "-5"), ("click", 40, 0)]),
      ("Simetric: tastati s3 + Enter si click pe conturul exterior (cel de la +5): apar doua copii, la 3 mm "
       "de o parte si de alta.", [("typ", "s3"), ("click", 40, -5)])],
     "Copia se vede in timp real inainte de click. s3 se poate scrie si ±3 sau +-3."),
    ("Modificare", "Uneste segmentele", (-20, 100, -20, 70), [("tool", "join")],
     "Transforma liniile si arcele legate cap la cap intr-o singura polilinie (necesar la Offset, Pocket, "
     "Export pe un contur desenat din bucati).",
     [("Linii ca la un desen importat: 0;0-80;0 de doua ori (dublura), 80;0-80;50, 80;50-0,3;50 (nu ajunge "
       "in colt) si 0;49,8-0;0.",
       [("tool", "line"), ("typ", "0;0"), ("typ", "80;0"), ("typ", "0;0"), ("typ", "80;0"),
        ("typ", "80;0"), ("typ", "80;50"), ("typ", "80;50"), ("typ", "0,3;50"),
        ("typ", "0;49,8"), ("typ", "0;0")]),
      ("Alegeti Uneste si trageti o fereastra de la stanga-jos la dreapta-sus peste tot dreptunghiul "
       "(stanga->dreapta = doar ce e cuprins complet).", [("tool", "join"), ("drag", -10, -10, 90, 60)]),
      ("Fereastra Uneste arata rezultatul: dublura se elimina, dar golul de 0,36 mm din coltul stanga-sus "
       "ramane (portocaliu = contur deschis).", []),
      ("Toleranta 0,5: golul se inchide (cerc albastru), conturul devine verde = inchis.",
       [("set", "join_dialog", "tol", "0.5")]),
      ("Aplica: o singura polilinie inchisa, cu coltul refacut exact.", [("apply", "join_dialog")])],
     "Click simplu pe un element = tot conturul legat de el; T + Enter = tot desenul; fereastra trasa de la "
     "dreapta la stanga ia si elementele doar atinse."),
    ("Modificare", "Racordare", (-20, 100, -20, 70), [("tool", "fillet")],
     "Rotunjeste un colt cu raza data.",
     [("Dreptunghi 0;0  @80;50.", _RECT),
      ("Alegeti Racordare si dati click in coltul din dreapta-sus.", [("tool", "fillet"), ("click", 79.5, 49.5)]),
      ("Tastati raza 10 + Enter.", [("typ", "10")]),
      ("Click in coltul din stanga-jos si raza 5.", [("click", 0.5, 0.5), ("typ", "5")])],
     "Enter gol = aceeasi raza ca data trecuta; R0 = colt ascutit."),
    ("Modificare", "Tesire", (-20, 100, -20, 70), [("tool", "chamfer")],
     "Teseste un colt cu una sau doua distante.",
     [("Dreptunghi 0;0  @80;50.", _RECT),
      ("Alegeti Tesire si tastati 8 + Enter.", [("tool", "chamfer"), ("typ", "8")]),
      ("Click pe latura de jos langa coltul din dreapta, apoi pe latura din dreapta.",
       [("click", 70, 0), ("click", 80, 10)])],
     "Doua distante diferite: 8;4."),
    ("Modificare", "Oglindire", (-10, 110, -20, 60), [("tool", "mirror")],
     "Copie (sau mutare) in oglinda fata de o axa.",
     [("Un cerc 20;20 R8 si o linie verticala 50;-10 - 50;50 (axa).",
       [("tool", "circle"), ("typ", "20;20"), ("typ", "8"),
        ("tool", "line"), ("typ", "50;-10"), ("typ", "50;50")]),
      ("Alegeti Oglindire, click pe cerc, apoi Enter (sau click dreapta).",
       [("tool", "mirror"), ("click", 20, 28), ("sel",)]),
      ("Click pe linia verticala: ea este axa. Raspundeti Da = pastrez originalul.", [("click", 50, 32)])],
     "Pentru o axa oarecare dati click pe un punct (capat, intersectie) si apoi pe al doilea."),
    ("Modificare", "Rotire-copiere", (-60, 60, -50, 50), [("tool", "rotcopy")],
     "Copii rotite in jurul unui centru (gauri pe cerc etc.).",
     [("Un cerc 40;0 R6.", [("tool", "circle"), ("typ", "40;0"), ("typ", "6")]),
      ("Alegeti Rotire-copiere, click pe cerc, Enter.", [("tool", "rotcopy"), ("click", 40, 6), ("sel",)]),
      ("In fereastra: centrul 0;0, unghiul 60, 5 repetari, apoi Aplica.",
       [("set", "rot_dialog", "cx", "0"), ("set", "rot_dialog", "cy", "0"), ("set", "rot_dialog", "ang", "60"),
        ("set", "rot_dialog", "n", "5"), ("set", "rot_dialog", "skip", ""), ("apply", "rot_dialog")])],
     "In tabel puteti scoate pozitii (click pe rand) - ex. gauri lipsa."),
    ("Modificare", "Translatie", (-20, 100, -20, 80), [("tool", "move")],
     "Mutare sau copii multiple la o deplasare dX, dY.",
     [("Un canal: 0;0, @40<0, latime 10.", [("kind", "slot", "slot"), ("typ", "0;0"), ("typ", "@40<0"),
                                            ("typ", "10")]),
      ("Alegeti Translatie, click pe canal, Enter.", [("tool", "move"), ("click", 20, 5), ("sel",)]),
      ("In fereastra: dX 0, dY 20, 3 copii, apoi Aplica.",
       [("set", "trans_dialog", "dx", "0"), ("set", "trans_dialog", "dy", "20"), ("set", "trans_dialog", "n", "3"),
        ("apply", "trans_dialog")])],
     "0 copii = obiectele se muta. Butonul Din 2 puncte ia deplasarea de pe desen."),
    ("Modificare", "Paralel (roteste toata piesa)", (-80, 180, -60, 120), [],
     "O latura dreapta a piesei devine paralela cu o dreapta aleasa: piesa se roteste in jurul mijlocului laturii.",
     [("O placa 100 x 60 cu o gaura, rotita cu 20°, si o linie orizontala sub ea.",
       [("tool", "pline"), ("typ", "0,000000;0,000000"), ("typ", "93,969262;34,202014"), ("typ", "73,448053;90,583572"),
        ("typ", "-20,521209;56,381557"), ("typ", "C"), ("tool", "circle"), ("typ", "8,533248;35,031181"), ("typ", "5"),
        ("tool", "line"), ("typ", "-60;-25"), ("typ", "160;-25")]),
      ("Paralel (grupul Pozitionare): click pe latura de jos a placii...",
       [("tool", "paral"), ("click", 46.98, 17.10)]),
      ("...apoi pe linia orizontala: placa se roteste inapoi cu -20°, latura de jos e acum orizontala.",
       [("click", 120, -25)])],
     "Se poate alege ca referinta si o latura a altei piese, o axa (caseta Axe) sau o linie de constructie. "
     "Rotirea este cea mai mica posibila (cel mult 90°)."),
    ("Modificare", "Perpendicular (roteste o linie)", (-20, 140, -40, 80), [("call", "perp_on")],
     "O linie se roteste in jurul punctului in care intersecteaza alta dreapta, pana devine perpendiculara pe ea.",
     [("O linie orizontala 0;0 - 100;0 si o linie inclinata 30;-10 - 60;40 care o taie in 36;0.",
       [("tool", "line"), ("typ", "0;0"), ("typ", "100;0"), ("typ", ""), ("typ", "30;-10"), ("typ", "60;40"),
        ("typ", "")]),
      ("Sageata ▾ de langa Paralel -> Perpendicular; click pe linia inclinata (linia de rotit)...",
       [("call", "perp_on"), ("click", 45, 15)]),
      ("...apoi pe linia orizontala: linia inclinata devine verticala, tot prin 36;0.",
       [("click", 80, 0)])],
     "Linia se poate selecta si inainte (Selectare, Ctrl+click), apoi Perpendicular. Daca dreptele nu se "
     "ating, se ia intersectia prelungirilor lor. Mouse-ul langa o linie arata capetele, unghiul fata de OX "
     "si lungimea."),
    ("Modificare", "Coincidenta (muta toata piesa)", (-40, 290, -70, 140), [("tool", "coinc")],
     "Muta o piesa intreaga (contur + gauri + cote) astfel incat un punct, o dreapta sau centrul unui arc "
     "al ei sa coincida cu un punct / o dreapta / un centru din desen.",
     [("O placa 20;10 @80;40 cu gaura R8 in 60;30, o piesa fixa 150;0 @40;30 si un cerc R5 in 170;80.",
       [("tool", "rect"), ("typ", "20;10"), ("typ", "@80;40"), ("tool", "circle"), ("typ", "60;30"), ("typ", "8"),
        ("tool", "rect"), ("typ", "150;0"), ("typ", "@40;30"), ("tool", "circle"), ("typ", "170;80"),
        ("typ", "5")]),
      ("PUNCT: Coincidenta, click pe coltul 20;10 al placii, apoi pe coltul 150;30: placa vine cu gaura cu tot.",
       [("tool", "coinc"), ("click", 20, 10), ("click", 150, 30)]),
      ("DREAPTA: click pe latura din stanga a placii, apoi pe latura din dreapta a piesei fixe: devin coliniare.",
       [("click", 150, 55), ("click", 190, 15)]),
      ("ARC: click pe gaura (pe cerc), apoi pe cercul R5: centrul gaurii ajunge in centrul lui (170;80).",
       [("click", 238, 50), ("click", 175, 80)])],
     "Dreptele neparalele: piesa se roteste intai cu unghiul cel mai mic. Ctrl+Z anuleaza o mutare."),
    ("Modificare", "Copiere prin coincidenta (mai multe copii)", (-40, 560, -60, 140), [("call", "coinc_copy_on")],
     "Sageata ▾ de langa Coincidenta -> Copiere: piesa ramane pe loc si fiecare click pe o tinta pune o copie a ei "
     "(contur + gauri + cote), pana la Esc.",
     [("O placa 0;0 @100;60 cu o gaura R5 in 30;30.",
       [("tool", "rect"), ("typ", "0;0"), ("typ", "@100;60"), ("tool", "circle"), ("typ", "30;30"), ("typ", "5")]),
      ("▾ -> Copiere, click pe coltul 0;0 al placii, apoi 150;0 + Enter: prima copie.",
       [("call", "coinc_copy_on"), ("click", 0, 0), ("typ", "150;0")]),
      ("@150;0*2 + Enter: inca 2 copii la pas de 150. Esc = gata.",
       [("typ", "@150;0*2")])],
     "@dX;dY se masoara fata de ultima copie. Ctrl+Z anuleaza ultima copie. Inapoi la mutare: ▾ -> Coincidenta."),
    ("Modificare", "Copiere in grila (cu tabel)", (-40, 400, -40, 220), [("call", "set_grid_copy")],
     "Sageata ▾ de langa Coincidenta -> Copiere grila: click in interiorul piesei (sau pe contur) = piesa + punctul "
     "de baza; in fereastra coloane, randuri, pas sau distanta intre piese si tabelul pozitiilor.",
     [("O placa 0;0 @100;60 cu o gaura R5 in 30;30.",
       [("tool", "rect"), ("typ", "0;0"), ("typ", "@100;60"), ("tool", "circle"), ("typ", "30;30"), ("typ", "5")]),
      ("▾ -> Copiere grila, click in interiorul placii (70;45): se deschide fereastra cu tabelul.",
       [("call", "set_grid_copy"), ("click", 70, 45)]),
      ("3 coloane x 2 randuri, 10 / 20 mm intre piese (caseta bifata), Aplica.",
       [("set", "grid_dialog", "gap", True), ("set", "grid_dialog", "nc", "3"), ("set", "grid_dialog", "nr", "2"), ("set", "grid_dialog", "px", "10"),
        ("set", "grid_dialog", "py", "20"), ("apply", "grid_dialog")])],
     "Click pe un rand din tabel = pozitia nu apare. Pas negativ = spre stanga / in jos. Ctrl+Z anuleaza grila."),
    ("Modificare", "Copiere cu fereastra (punct de baza -> punct tinta)", (-40, 560, -140, 230), [("call", "set_win_copy")],
     "Sageata ▾ de langa Coincidenta -> Copiere cu fereastra: obiectele prinse in fereastra se copiaza astfel incat "
     "punctul de baza ales sa ajunga in punctul tinta.",
     [("O placa 0;0 @100;60 cu o gaura R5 in 30;30.",
       [("tool", "rect"), ("typ", "0;0"), ("typ", "@100;60"), ("tool", "circle"), ("typ", "30;30"), ("typ", "5")]),
      ("▾ -> Copiere cu fereastra, trageti o fereastra in jurul placii (stanga -> dreapta).",
       [("call", "set_win_copy"), ("drag", -10, -10, 110, 70)]),
      ("Click pe coltul 0;0 al placii = punctul de baza, apoi click pe 120;0 = punctul tinta: coltul copiei "
       "ajunge in 120;0 (copia e intre 120 si 220).",
       [("click", 0, 0), ("click", 120, 0)]),
      ("@120;0*2 + Enter: inca 2 copii la pas de 120 (fata de ultima copie). Esc = gata.", [("typ", "@120;0*2")])],
     "Click simplu in loc de fereastra = un singur obiect. Fereastra dreapta -> stanga prinde si ce e doar atins. "
     "Ctrl+Z anuleaza ultima copie."),
    ("Cotare", "Cote orizontale si verticale", (-30, 130, -40, 70), [("tool", "horiz")],
     "Cota intre doua puncte; al treilea click da pozitia liniei de cota.",
     [("Dreptunghi 0;0  @100;50.", [("tool", "rect"), ("typ", "0;0"), ("typ", "@100;50")]),
      ("Cota orizontala: punctele 0;0 si 100;0, pozitia 50;-15.",
       [("tool", "horiz"), ("typ", "0;0"), ("typ", "100;0"), ("typ", "50;-15")]),
      ("Cota verticala: 100;0 si 100;50, pozitia 115;25.",
       [("tool", "vert"), ("typ", "100;0"), ("typ", "100;50"), ("typ", "115;25")])],
     "Dublu click pe o cota = o editati, iar desenul se recalculeaza."),
    ("Cotare", "Axe si cote fata de axe", (-30, 120, -30, 70), [("check", "show_axes", True, "toggle_axes")],
     "Caseta Axe pune axele X si Y prin origine (linii punct-linie, strat AXE). Cotele se pot lega de ele, dar "
     "axele nu intra in Export profil DXF. Caseta Cote ascunde / arata cotele pe ecran.",
     [("O placa 20;10 @80;40 cu o gaura: cerc 60;30 R8.",
       [("tool", "rect"), ("typ", "20;10"), ("typ", "@80;40"), ("tool", "circle"), ("typ", "60;30"), ("typ", "8")]),
      ("Bifati Axe (in randul de jos, langa Grila): apar axele X si Y.", [("check", "show_axes", True, "toggle_axes")]),
      ("Cota orizontala de la axa Y la centrul gaurii: punctele 0;0 (originea = intersectia axelor) si 60;30.",
       [("tool", "horiz"), ("typ", "0;0"), ("typ", "60;30"), ("typ", "30;-15")]),
      ("Cota verticala de la axa X la centrul gaurii.",
       [("tool", "vert"), ("typ", "0;0"), ("typ", "60;30"), ("typ", "-15;15")]),
      ("Debifati Cote: cotele dispar de pe ecran (raman in desen).", [("check", "show_dims", False, "toggle_dims")]),
      ("Bifati Cote din nou: cotele reapar.", [("check", "show_dims", True, "toggle_dims")])],
     "Debifati Axe cand nu mai aveti nevoie de ele: liniile axelor se sterg, cotele raman."),
    ("Cotare", "Diametru si raza", (-20, 120, -20, 70), [("tool", "diam")],
     "Cota de diametru / raza cu un singur click pe cerc sau arc.",
     [("Doua cercuri: 30;25 R15 si 90;25 R10.",
       [("tool", "circle"), ("typ", "30;25"), ("typ", "15"), ("typ", "90;25"), ("typ", "10")]),
      ("Diametru: click pe primul cerc (locul click-ului da directia cotei).",
       [("tool", "diam"), ("click", 30 + 15 * 0.7071, 25 + 15 * 0.7071)]),
      ("Raza: click pe al doilea cerc.", [("tool", "rad"), ("click", 100, 25)])],
     ""),
    ("Cotare", "Editarea cotei pe desen", (-40, 160, -40, 80), [("tool", "dimedit")],
     "Dublu-click pe o cota (sau Editeaza cota + click): valoarea devine editabila chiar pe desen, intre doua "
     "sageti. Sageata aleasa = se muta capatul din partea ei; fara sageata cota se modifica simetric.",
     [("O placa de 100 pe 50 cu o cota orizontala de 100.",
       [("tool", "rect"), ("typ", "0;0"), ("typ", "@100;50"), ("tool", "horiz"), ("typ", "0;0"), ("typ", "100;0"),
        ("typ", "50;-20")]),
      ("Editeaza cota, click pe textul cotei: apar valoarea si sagetile stanga si dreapta.",
       [("tool", "dimedit"), ("click", 50, -20)]),
      ("Fara sageata: tastati 120 si Enter - placa creste simetric, 10 in fiecare parte.", [("dimin", "120")]),
      ("Ctrl+Z, apoi din nou click pe cota.", [("call", "undo_dim"), ("click", 50, -20)]),
      ("Click pe sageata dreapta: se va muta doar capatul din dreapta. Tastati 140 si Enter.",
       [("dimin", "pos"), ("dimin", "140")])],
     "La cotele verticale sagetile sunt sus si jos. Tab schimba partea, Esc renunta, ⋯ deschide fereastra cu "
     "toleranta, textul si formatul cotei."),
    ("Cotare", "Intindere cu puncte fixe", (-40, 160, -40, 80), [("call", "set_dimedit_kind_edit")],
     "Cu Editeaza cota activ, trageti cu mouse-ul de capatul unei cote liniare: piesa se intinde sau se comprima. "
     "Punctele fixe (sageata de langa Editeaza cota) raman pe loc - programul muta partea cealalta a piesei.",
     [("O placa de 100 pe 50 cu o cota orizontala de 100.",
       [("tool", "rect"), ("typ", "0;0"), ("typ", "@100;50"), ("tool", "horiz"), ("typ", "0;0"), ("typ", "100;0"),
        ("typ", "50;-20")]),
      ("Alegeti Editeaza cota si trageti capatul din dreapta al cotei pana la 130: placa se intinde spre dreapta.",
       [("call", "set_dimedit_kind_edit"), ("drag", 100, 0, 130, 0)]),
      ("Ctrl+Z o readuce la 100.", [("call", "undo_dim")]),
      ("Sageata de langa Editeaza cota -> Puncte fixe: click pe coltul din dreapta-jos, apare triunghiul portocaliu.",
       [("call", "set_dimedit_kind_fix"), ("click", 100, 0)]),
      ("Editeaza cota din nou: trageti acelasi capat la 70. Coltul fix ramane, se muta latura din stanga.",
       [("call", "set_dimedit_kind_edit"), ("drag", 100, 0, 70, 0)])],
     "Click simplu pe capatul cotei = capatul urmeaza mouse-ul pana la al doilea click; valoarea exacta se poate "
     "tasta in caseta de langa cursor. Click pe un punct fix (in Puncte fixe) il scoate."),
    ("Desenare", "Constructie si Profil", (-20, 120, -20, 80), [],
     "Elementele de constructie (linii infinite, cercuri) ajuta la desen; Profil face conturul unei zone inchise "
     "de ele, din intersectiile lor.",
     [("Un dreptunghi 100 x 60 si un cerc R15 in mijloc.",
       [("tool", "rect"), ("typ", "0;0"), ("typ", "@100;60"), ("tool", "circle"), ("typ", "50;30"), ("typ", "15")]),
      ("Selectare: click pe dreptunghi, apoi Constructie (randul 4): laturile devin linii infinite.",
       [("tool", ""), ("click", 0, 30), ("call", "cons_toggle")]),
      ("Ctrl+click pe cerc si Constructie: si cercul devine element de constructie.",
       [("click", 65, 30, "control"), ("call", "cons_toggle")]),
      ("Profil + click intre dreptunghi si cerc: placa cu gaura (polilinie + cerc, stratul 0).",
       [("tool", "consprof"), ("click", 10, 50)])],
     "Elementele de constructie nu intra in Export profil, in tabelul gaurilor si in profil. Liniile infinite au "
     "agatare pe intersectii. Constructie pe o selectie de elemente de constructie = le face din nou contur."),
    ("Modificare", "Sterge cu fereastra", (-20, 120, -20, 80), [("tool", "erase")],
     "Sterge un obiect cu click sau mai multe deodata cu o fereastra trasa cu mouse-ul.",
     [("Un dreptunghi 100 x 60, un cerc R10 in 25;30 si unul in 75;30.",
       [("tool", "rect"), ("typ", "0;0"), ("typ", "@100;60"), ("tool", "circle"), ("typ", "25;30"), ("typ", "10"),
        ("typ", "75;30"), ("typ", "10")]),
      ("Alegeti Sterge si trageti de la stanga la dreapta in jurul cercului din stanga: se sterge doar "
       "cercul (dreptunghiul nu e cuprins complet).", [("tool", "erase"), ("drag", 10, 15, 40, 45)]),
      ("Trageti de la dreapta la stanga peste cercul din dreapta si latura dreapta: se sterg si cercul, si "
       "dreptunghiul (amandoua sunt atinse de fereastra).", [("drag", 110, 25, 70, 35)]),
      ("Ctrl+Z = anuleaza ultima stergere (cercul si dreptunghiul revin).", [("call", "undo_dim")])],
     "Click simplu = obiectul atins (evidentiat inainte de click). Fereastra dreapta->stanga prinde si liniile "
     "infinite de constructie."),
    ("Tehnologie", "Gaura filetata (Filet)", (-15, 115, -15, 75), [],
     "Transforma gaurile selectate in gauri filetate: cercul burghiului + 3/4 cerc subtire la diametrul nominal.",
     [("Placa 100 x 60 cu doua gauri Ø8,5 (burghiul pentru M10).",
       [("tool", "rect"), ("typ", "0;0"), ("typ", "@100;60"), ("tool", "circle"), ("typ", "20;30"),
        ("typ", "d8,5"), ("typ", "80;30"), ("typ", "d8,5")]),
      ("Selectare: click pe prima gaura, Ctrl+click pe a doua.",
       [("tool", ""), ("click", 24.25, 30), ("click", 84.25, 30, "control")]),
      ("Butonul Filet (grupul Tehnologie): programul propune M10 dupa diametrul gaurilor. Transforma.",
       [("call", "open_thread"), ("apply", "thread_dialog")]),
      ("Fara gauri selectate se deseneaza o gaura noua: M6 in 50;45.",
       [("set", "thread_dialog", "th", "M6"), ("set", "thread_dialog", "cx", "50"),
        ("set", "thread_dialog", "cy", "45"), ("apply", "thread_dialog")]),
      ("Doua puncte (Punct) in 20;10 si 40;10, apoi M5 si ⬚ Puncte din fereastra: o fereastra peste ele "
       "le face gauri filetate.",
       [("tool", "point"), ("typ", "20;10"), ("typ", "40;10"), ("set", "thread_dialog", "th", "M5"),
        ("call", "thread_place_box"), ("drag", 10, 3, 50, 17)]),
      ("⌖ Cu mouse-ul: fiecare click pune o gaura (aici in 65;10). Esc = gata.",
       [("call", "thread_place_click"), ("click", 65, 10)])],
     "Arcul 3/4 este pe stratul FILET: nu intra in profilul pentru masina. In tabelul ferestrei: d2, d3, D1, "
     "burghiul si gaurile de trecere pentru fiecare filet M."),
    ("Tehnologie", "Tolerante ISO si media tolerantelor", (-20, 110, -30, 60), [],
     "Baza ISO 286 (H7, g6, ajustaje) si ISO 2768. Pe cote: dublu click -> Toleranta ISO 286 / ISO 2768.",
     [("Placa 80 x 40 cu o gaura Ø25 pentru un bolt.",
       [("tool", "rect"), ("typ", "0;0"), ("typ", "@80;40"), ("tool", "circle"), ("typ", "40;20"),
        ("typ", "d25")]),
      ("Butonul Tolerante: Ø25 cu ajustajul H7/g6 - abaterile, media si jocul.",
       [("call", "open_tolerances"), ("set", "tol_dialog", "size", "25"), ("set", "tol_dialog", "fit", "H7/g6")]),
      ("Ajustaj cu strangere: H7/p6.", [("set", "tol_dialog", "fit", "H7/p6")]),
      ("Dimensiune 80, arbore h9 si clasa generala ISO 2768-m.",
       [("set", "tol_dialog", "size", "80"), ("set", "tol_dialog", "fit", "h9"), ("set", "tol_dialog", "cls", "m")])],
     "Dupa ce puneti tolerantele pe cote, Tolerante ▾ -> Copie a desenului la media tolerantelor face un desen "
     "nou cu fiecare cota adusa la mijlocul tolerantei (pentru CNC). Originalul ramane neschimbat."),
    ("Macro", "Poligon regulat", (-60, 120, -75, 60), [("call", "open_polygon")],
     "Poligon cu n laturi: varfurile pe un cerc (cerc exterior) sau laturile tangente la un cerc (cerc interior).",
     [("Butonul Poligon (grupul Desenare): hexagon (n = 6) pe cercul exterior Ø50, centrul 0;0.",
       [("call", "open_polygon"), ("set", "poly_dialog", "n", "6"), ("set", "poly_dialog", "dia", "50"),
        ("apply", "poly_dialog")]),
      ("Acelasi cerc Ø50 ca cerc interior, n = 6, cu cercul desenat: hexagonul cu cheia 50.",
       [("set", "poly_dialog", "cx", "70"), ("set", "poly_dialog", "inner", True),
        ("set", "poly_dialog", "circ", True), ("apply", "poly_dialog")]),
      ("Triunghi echilateral: n = 3, cerc exterior Ø40, centrul 35;-45, rotire 180 (varful in jos).",
       [("set", "poly_dialog", "n", "3"), ("set", "poly_dialog", "dia", "40"), ("set", "poly_dialog", "cx", "35"),
        ("set", "poly_dialog", "cy", "-45"), ("set", "poly_dialog", "inner", False),
        ("set", "poly_dialog", "circ", False), ("set", "poly_dialog", "rot", "180"), ("apply", "poly_dialog")])],
     "In dreapta ferestrei: latura, razele, aria, unghiul interior si cota intre fete / intre colturi."),
    ("Macro", "Alezaj + canal de pana", (-30, 150, -50, 110), [("call", "open_key")],
     "Alezaj (butuc) sau arbore cu canal de pana paralela. Dimensiunile canalului b, t1, t2 se completeaza "
     "singure dupa diametru (DIN 6885-1); se pot schimba de mana.",
     [("O placa 0;0 @120;80 si un cerc Ø40 (R20) in 60;40.",
       [("tool", "rect"), ("typ", "0;0"), ("typ", "@120;80"), ("tool", "circle"), ("typ", "60;40"), ("typ", "20")]),
      ("Selectare: click pe cerc (il selecteaza).", [("tool", ""), ("click", 80, 40)]),
      ("Butonul Alezaj+pana (grupul Macro): diametrul 40 si centrul 60;40 vin de la cerc; standard: b = 12, "
       "t2 = 3,3.", [("call", "open_key")]),
      ("Genereaza in desen: cercul devine alezaj cu canal, cu cotele Ø40, 12 si 43,3.",
       [("apply", "key_dialog")])],
     "Pozitia canalului: 90° = sus, 0° = dreapta. Pentru arbore alegeti Arbore (canalul t1 e taiat in arbore)."),
    ("Masina", "Pocket (golire)", (-20, 120, -20, 80), [("tool", "pocket")],
     "Traseu de golire pentru un contur inchis, ocolind insulele.",
     [("Dreptunghi 0;0 @100;60 si o insula: cerc 50;30 R10.",
       [("tool", "rect"), ("typ", "0;0"), ("typ", "@100;60"), ("tool", "circle"), ("typ", "50;30"), ("typ", "10")]),
      ("Alegeti Pocket si dati click pe dreptunghi.", [("tool", "pocket"), ("click", 50, 0)]),
      ("Scula 10, pas 5, apoi Aplica: traseul apare pe stratul POCKET.",
       [("set", "pocket_dialog", "D", "10"), ("set", "pocket_dialog", "step", "5"), ("apply", "pocket_dialog")])],
     "Intrarea e marcata cu cerc verde, iesirea cu patrat rosu."),
    ("Masina", "Frezare trocoidala", (-30, 110, -30, 80), [("tool", "troc")],
     "Bucle trocoidale de-a lungul unui profil.",
     [("Dreptunghi 0;0  @80;50.", _RECT),
      ("Alegeti Trocoidal si dati click pe profil.", [("tool", "troc"), ("click", 40, 0)]),
      ("Scula 10, latime canal 16, avans 1,5, apoi Aplica.",
       [("set", "troc_dialog", "D", "10"), ("set", "troc_dialog", "W", "16"), ("set", "troc_dialog", "pitch", "1.5"),
        ("apply", "troc_dialog")])],
     "Pozitia (exterior / interior / stanga / dreapta / centrat) se alege in fereastra."),
    ("Masina", "Gaurire G8x (postprocesor Fidia)", (-20, 120, -20, 80), [("call", "open_drill")],
     "Programul CNC de gaurire pentru Fidia (centru vertical): pozitiile se bifeaza din tabelul de gauri, apoi "
     "ciclul G82-G86 (cu explicatii) si scula HSS / HSS-Co / Carbura; turatia S si avansul F se calculeaza.",
     [("Placa 100 x 60 cu patru gauri Ø8,5.",
       [("tool", "rect"), ("typ", "0;0"), ("typ", "@100;60"), ("tool", "circle"), ("typ", "15;15"), ("typ", "d8,5"),
        ("typ", "85;15"), ("typ", "d8,5"), ("typ", "85;45"), ("typ", "d8,5"), ("typ", "15;45"), ("typ", "d8,5")]),
      ("Tab-ul Postprocesor (stanga) -> Gaurire G8x: gaurile apar numerotate ca in Tabel gauri. Program nou = "
       "operatiile vechi se sterg.", [("tool", ""), ("call", "post_new_program"), ("call", "open_drill")]),
      ("Bifati pozitiile 1-4 (click pe randuri sau tastati 1-4).", [("set", "drill_dialog", "pos", "1-4")]),
      ("Ciclul G83 gaurire adanca, scula HSS-Co, adancime 25: S si F se calculeaza singure.",
       [("set", "drill_dialog", "cycle", "G83"), ("set", "drill_dialog", "tool", "HSS-Co"),
        ("set", "drill_dialog", "depth", "25")]),
      ("Adauga operatia in program: blocurile apar in tab-ul Postprocesor.", [("apply", "drill_dialog")]),
      ("Operatia 2: tarodare M10 pe aceleasi gauri - ciclul G84, scula T2, adancime 18, Adauga.",
       [("set", "drill_dialog", "cycle", "G84"), ("set", "drill_dialog", "T", "2"),
        ("set", "drill_dialog", "depth", "18"), ("apply", "drill_dialog")])],
     "Salveaza programul... scrie fisierul .nc (implicit in folderul export). Bifa R/E incrementale numai daca "
     "masina are parametrul CLFINCR = ON."),
    ("Fisier", "Verificare si curatare DXF", (-20, 130, -20, 80), [("call", "open_dxf_check")],
     "DXF-urile primite din alte programe au adesea probleme ascunse: blocuri, elemente 3D sau 'cu fata in jos', "
     "linii dublate, goluri foarte mici intre capete. Verificare DXF le arata, Curatare DXF le repara.",
     [("Un desen 'importat' cu probleme: dreptunghi cu un gol de 0,005 mm si o latura dublata, linii suprapuse, "
       "o linie la Z = 3, un arc cu extrudare inversata si un bloc.", [("call", "demo_bad_dxf")]),
      ("Verificare DXF (deasupra desenului, dreapta): lista problemelor; click pe o problema = se coloreaza pe "
       "desen.", [("call", "open_dxf_check")]),
      ("Curatare DXF: problemele care se pot repara sunt bifate (click in coloana Repara = bifeaza / debifeaza).",
       [("call", "open_dxf_clean")]),
      ("Curata problemele bifate: raman doar cele care nu se repara automat (capete libere).",
       [("apply", "dxf_dialog")])],
     "Toata curatarea este o singura operatie: Ctrl+Z o anuleaza. Golul maxim (implicit 0,01 mm) se poate "
     "schimba in fereastra."),
    ("Fisier", "Desene PLD (Kovoprog / AGIEVision)", (-20, 260, -20, 130), [("call", "demo_pld")],
     "Fisierele .pld ale programului de electroeroziune (Kovoprog / AGIEVision) se deschid direct cu Deschide: "
     "contururile se convertesc in linii si arce DXF, cu valorile exacte din fisier.",
     [("Exemplul exemplu_kovoprog.pld: dreptunghi cu colt R10, canal cu semicerc, contur deschis, triunghi. "
       "Cercul si arcul desenate ca auxiliare in Kovoprog apar punctat pe stratul AUXILIAR.",
       [("call", "demo_pld")])],
     "Pentru multe fisiere: sageata ▾ de langa Salveaza -> Conversie PLD -> DXF: toate .pld-urile dintr-un folder "
     "(si subfoldere) primesc un DXF alaturi. Nimic existent nu se suprascrie; raportul arata ce trebuie verificat."),
]


# ------------------------------------------------------------ VOCE pentru tutoriale (fisiere mp3 in voce\)
# Fisierele se fac o data cu tutoriale_voce.py (voce neuronala romaneasca); programul doar le reda (Windows MCI),
# fara internet si fara biblioteci in plus. Numele fisierului = amprenta textului: text schimbat = fisier nou.
VOICE_DIR = os.path.join(BASE, "voce")
_DIACR = {
    "si": "și", "in": "în", "inca": "încă", "intai": "întâi", "inainte": "înainte", "inapoi": "înapoi",
    "inchide": "închide", "inchis": "închis", "inchisa": "închisă", "inchidere": "închidere",
    "intr": "într", "intre": "între", "inseamna": "înseamnă", "inaltime": "înălțime", "inaltimea": "înălțimea",
    "latime": "lățime", "latimea": "lățimea", "alegeti": "alegeți", "tastati": "tastați", "apasati": "apăsați",
    "dati": "dați", "miscati": "mișcați", "puneti": "puneți", "trageti": "trageți", "faceti": "faceți",
    "folositi": "folosiți", "puteti": "puteți", "porniti": "porniți", "selectati": "selectați",
    "introduceti": "introduceți", "verificati": "verificați", "deschideti": "deschideți", "pastrati": "păstrați",
    "mutati": "mutați", "stergeti": "ștergeți", "adaugati": "adăugați", "urmariti": "urmăriți",
    "ramane": "rămâne", "raman": "rămân", "apare": "apare", "sageata": "săgeata", "sageti": "săgeți",
    "linie": "linie", "polilinie": "polilinie", "desenati": "desenați", "desenul": "desenul",
    "fata": "față", "fiecare": "fiecare", "dupa": "după", "pana": "până", "cand": "când", "cat": "cât",
    "catre": "către", "asa": "așa", "aceeasi": "aceeași", "acelasi": "același", "doua": "două",
    "dreapta": "dreapta", "stanga": "stânga", "jos": "jos", "sus": "sus", "fara": "fără", "functie": "funcție",
    "pozitia": "poziția", "pozitie": "poziție", "directia": "direcția", "directie": "direcție",
    "unghiul": "unghiul", "lungimea": "lungimea", "valoarea": "valoarea", "campul": "câmpul", "campuri": "câmpuri",
    "campurile": "câmpurile", "camp": "câmp", "gaura": "gaură", "gauri": "găuri", "gaurile": "găurile",
    "masina": "mașina", "piesa": "piesa", "sfarsit": "sfârșit", "sfarsitul": "sfârșitul", "inceput": "început",
    "inceputul": "începutul", "insa": "însă", "daca": "dacă", "tasta": "tasta", "apoi": "apoi", "mai": "mai",
    "decat": "decât", "toata": "toată", "toate": "toate", "tot": "tot", "fereastra": "fereastra",
    "ferestrei": "ferestrei", "racordare": "racordare", "tesire": "teșire", "translatie": "translație",
    "oglindire": "oglindire", "coincidenta": "coincidență", "intersectie": "intersecție",
    "intersectii": "intersecții", "tangenta": "tangenta", "constructie": "construcție", "zecimala": "zecimală",
    "cota": "cota", "cote": "cote", "cotei": "cotei", "exact": "exact", "singur": "singur", "gata": "gata",
    "renunta": "renunță", "urmatorul": "următorul", "urmator": "următor", "urmatoare": "următoare",
    "pasul": "pasul", "pasi": "pași", "pasii": "pașii", "aici": "aici", "acum": "acum", "calculeaza": "calculează",
    "deseneaza": "desenează", "urmeaza": "urmează", "urmaresc": "urmăresc", "arata": "arată", "taie": "taie",
    "mutare": "mutare", "rotita": "rotița", "apasata": "apăsată", "portocaliu": "portocaliu",
    "langa": "lângă", "noua": "nouă", "nou": "nou", "acelasi": "același", "sterge": "șterge", "sters": "șters",
    "gaurire": "găurire", "filet": "filet", "unealta": "unealtă", "scula": "sculă", "adancime": "adâncime",
}


def vorbire(text):
    """Textul unui pas de tutorial pregatit pentru citire: semnele (@, ;, <, Ø...) devin cuvinte,
    cuvintele uzuale primesc diacritice (vocea le pronunta corect)."""
    t = text
    t = re.sub(r"@(-?[\d.,]+)<(-?[\d.,]+)", r"relativ \1 la \2 de grade", t)
    t = re.sub(r"@(-?[\d.,]+);(-?[\d.,]+)", r"relativ \1, \2", t)
    t = re.sub(r"(-?[\d.,]+);(-?[\d.,]+)", r"\1, \2", t)
    t = re.sub(r"<(-?[\d.,]+)", r"la \1 de grade", t)
    t = re.sub(r"\bR(\d)", r"raza \1", t)
    t = re.sub(r"[ØD](\d)", r"diametru \1", t)
    t = re.sub(r"(\d)\s*mm\b", r"\1 milimetri", t)
    t = re.sub(r"(\d)\s*[x×]\s*(\d)", r"\1 pe \2", t)
    for a_, b_ in (("Ctrl+", "Control "), ("Shift+", "Shift "), ("Esc", "Escape"), ("→", ", apoi "),
                   ("->", ", apoi "), ("Ø", "diametru "), ("∠", "unghi "), ("±", "plus minus "), ("°", " de grade"),
                   (" = ", " înseamnă "), (" + ", " și "), ("▾", "săgeata"), ("...", ", "), ("/", " sau "), ("✋", ""), ("▶", "")):
        t = t.replace(a_, b_)
    t = re.sub(r"^[\s,.]+", "", t)
    t = re.sub(r"\s+([,.])", r"", t)
    t = re.sub(r"\s+", " ", t).strip()

    def dia(m_):
        w_ = m_.group(0)
        r_ = _DIACR.get(w_.lower())
        if r_ is None:
            return w_
        return r_[:1].upper() + r_[1:] if w_[:1].isupper() else r_
    return re.sub(r"[A-Za-z]+", dia, t)


def voice_file(text):
    """Fisierul mp3 al unui text de tutorial (exista doar daca a fost generat cu tutoriale_voce.py)."""
    import hashlib
    return os.path.join(VOICE_DIR, hashlib.sha1(text.strip().encode("utf-8")).hexdigest()[:16] + ".mp3")


class VoicePlayer:
    """Reda un mp3 prin Windows MCI (winmm.dll); pe alte sisteme sau fara fisier = nimic, fara eroare."""

    def __init__(self):
        self.open_ = False
        try:
            import ctypes
            self._mci = ctypes.windll.winmm.mciSendStringW
            self._buf = ctypes.create_unicode_buffer(64)
        except Exception:
            self._mci = None

    def _cmd(self, c):
        if self._mci is None:
            return ""
        self._mci(c, self._buf, 64, 0)
        return self._buf.value

    def play(self, text):
        """Porneste citirea textului; intoarce durata in ms (0 = nu exista voce pentru el)."""
        self.stop()
        p = voice_file(text)
        if self._mci is None or not os.path.isfile(p):
            return 0
        self._cmd(f'open "{p}" type mpegvideo alias dxfvoce')
        self.open_ = True
        self._cmd("set dxfvoce time format milliseconds")
        try:
            n = int(self._cmd("status dxfvoce length") or 0)
        except ValueError:
            n = 0
        self._cmd("play dxfvoce")
        return n

    def stop(self):
        if self.open_:
            self._cmd("stop dxfvoce")
            self._cmd("close dxfvoce")
            self.open_ = False


def tutorial_texts(t):
    """Textele citite dintr-un tutorial: titlu + introducere, fiecare pas, sfatul."""
    _cat, title, _v, _t, intro, steps, tip = t
    out = [f"{title}. {intro}"] + [s_ for s_, _a in steps]
    if tip:
        out.append("Sfat: " + tip)
    return out


class TutorialDialog(tk.Toplevel):
    """Tutoriale scurte: pasii pentru fiecare instrument si demonstratia lor pe un desen nou."""
    SPEEDS = {"lenta": 2200, "normala": 1300, "rapida": 600}

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Tutoriale - cum se deseneaza")
        self.transient(app)
        self.geometry("900x540")
        self.minsize(760, 420)
        self._job, self._mark, self.cur = None, None, 0
        self.voice = VoicePlayer()
        self.voice_on = tk.BooleanVar(value=os.path.isdir(VOICE_DIR))
        pw = ttk.PanedWindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True, padx=6, pady=6)
        left = ttk.Frame(pw)
        self.tree = ttk.Treeview(left, show="tree", selectmode="browse")
        self.tree.column("#0", width=230)
        self.tree.pack(fill="both", expand=True)
        cats = {}
        for i, t in enumerate(TUTORIALS):
            if t[0] not in cats:
                cats[t[0]] = self.tree.insert("", "end", text=t[0], open=True)
            self.tree.insert(cats[t[0]], "end", iid=f"t{i}", text=t[1])
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show_sel())
        pw.add(left, weight=0)
        right = ttk.Frame(pw)
        self.txt = tk.Text(right, wrap="word", font=("Segoe UI", 10), padx=12, pady=10, relief="flat",
                           background="#fbfcfe", cursor="arrow")
        sb = ttk.Scrollbar(right, orient="vertical", command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        self.txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.txt.tag_configure("h", font=("Segoe UI", 14, "bold"), foreground="#1f4e79", spacing3=6)
        self.txt.tag_configure("p", spacing3=8)
        self.txt.tag_configure("sh", font=("Segoe UI", 10, "bold"), spacing1=4, spacing3=4)
        self.txt.tag_configure("step", lmargin1=8, lmargin2=30, spacing3=5)
        self.txt.tag_configure("now", background="#ffe9a8")
        self.txt.tag_configure("done", foreground="#2a7a2a")
        self.txt.tag_configure("tip", foreground="#555", font=("Segoe UI", 10, "italic"), spacing1=8)
        pw.add(right, weight=1)
        bf = ttk.Frame(self, padding=(6, 0, 6, 6))
        bf.pack(fill="x")
        self.b_demo = ttk.Button(bf, text="▶ Demonstratie pe desen nou", command=self.demo)
        self.b_demo.pack(side="left")
        self.b_stop = ttk.Button(bf, text="■ Opreste", command=self.stop, state="disabled")
        self.b_stop.pack(side="left", padx=4)
        ttk.Label(bf, text="Viteza:").pack(side="left", padx=(10, 2))
        self.speed = tk.StringVar(value="normala")
        ttk.Combobox(bf, textvariable=self.speed, values=list(self.SPEEDS), width=8, state="readonly").pack(side="left")
        ttk.Checkbutton(bf, text="🔊 Voce", variable=self.voice_on,
                        command=lambda: None if self.voice_on.get() else self.voice.stop()).pack(side="left", padx=(10, 0))
        ttk.Button(bf, text="Inchide", command=self.close).pack(side="right")
        ttk.Button(bf, text="✋ Incearca singur", command=self.try_it).pack(side="right", padx=4)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        self.tree.selection_set("t0")
        self.show(0)

    # ---------------------------------------------------------------
    def show_sel(self):
        s = self.tree.selection()
        if s and s[0].startswith("t"):
            self.stop()
            self.show(int(s[0][1:]))
            self.say(tutorial_texts(TUTORIALS[self.cur])[0])     # titlul si introducerea

    def show(self, i, step=-1):
        self.cur = i
        cat, title, _v, _t, intro, steps, tip = TUTORIALS[i]
        t = self.txt
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", title + "\n", "h")
        t.insert("end", intro + "\n", "p")
        t.insert("end", "Pasi:\n", "sh")
        for k, (s, _a) in enumerate(steps):
            tags = ("step", "now") if k == step else ("step", "done") if k < step else ("step",)
            t.insert("end", f"{k + 1}.  {s}\n", tags)
        if tip:
            t.insert("end", "Sfat: " + tip + "\n", "tip")
        t.insert("end", "\nApasati Demonstratie pentru a vedea pasii executati pe un desen nou, sau Incearca singur "
                        "pentru a porni instrumentul.", "tip")
        t.configure(state="disabled")

    # ---------------------------------------------------------------
    def _do(self, act):
        a = self.app
        k = act[0]
        if k == "tool":
            a.mode.set(act[1])
            a.on_mode()
        elif k == "kind":
            (a.set_circle_kind if act[1] == "circle" else a.set_slot_kind)(act[2])
        elif k == "typ":
            a.cmd.set(act[1])
            a.on_input()
        elif k == "di":                        # ("di", {camp: text}) = tastat in caseta de langa cursor + Enter
            a.di.sync()
            for f_ in a.di.fields:
                if f_["k"] in act[1]:
                    f_["var"].set(act[1][f_["k"]])
            a.di.commit()
        elif k == "dimin":                     # ("dimin", "pos"/"neg") = sageata; ("dimin", "130") = valoare + Enter
            if a.dim_inline.visible:
                if act[1] in ("pos", "neg"):
                    a.dim_inline.toggle(act[1])
                else:
                    a.dim_inline.var.set(act[1])
                    a.dim_inline.apply()
        elif k == "click":
            from matplotlib.backend_bases import MouseEvent
            px, py = a.ax.transData.transform((act[1], act[2]))
            key_ = act[3] if len(act) > 3 else None   # ("click", x, y, "control") = Ctrl+click
            for ev in ("motion_notify_event", "button_press_event", "button_release_event"):
                a.canvas.callbacks.process(ev, MouseEvent(ev, a.canvas, px, py, button=1,
                                                          key=key_ if ev == "button_press_event" else None))
            self._show_click(act[1], act[2])
        elif k == "sel":
            a.finish_selection()
        elif k == "check":                     # caseta cu bifa: ("check", variabila, valoare, metoda)
            getattr(a, act[1]).set(act[2])
            getattr(a, act[3])()
        elif k == "coords":
            a.open_coords()
        elif k == "call":                      # ("call", metoda App)
            getattr(a, act[1])()
        elif k in ("set", "apply"):
            d = getattr(a, act[1], None)
            if d is None or not d.winfo_exists():
                return
            if k == "apply":
                d.apply()
            elif act[2] is None:
                d.v.set(act[3])
            elif isinstance(getattr(d, "v", None), dict) and act[2] in d.v:
                d.v[act[2]].set(act[3])
            else:
                getattr(d, act[2]).set(act[3])
        elif k == "drag":
            from matplotlib.backend_bases import MouseEvent
            (x0, y0), (x1, y1) = a.ax.transData.transform((act[1], act[2])), a.ax.transData.transform((act[3], act[4]))
            for ev, px, py in (("motion_notify_event", x0, y0), ("button_press_event", x0, y0),
                               ("motion_notify_event", x1, y1), ("button_release_event", x1, y1)):
                a.canvas.callbacks.process(ev, MouseEvent(ev, a.canvas, px, py, button=1))
            self._show_click(act[3], act[4])

    def _show_click(self, x, y):
        a = self.app
        self._clear_mark()
        (self._mark,) = a.ax.plot([x], [y], "o", ms=16, mfc="none", mec="#e00000", mew=2.2, zorder=2e6)
        a.canvas.draw_idle()

    def _clear_mark(self):
        if self._mark is not None:
            try:
                self._mark.remove()
            except Exception:
                pass
            self._mark = None

    def say(self, text):
        """Citeste textul (daca Voce e bifat si fisierul exista); intoarce durata in ms."""
        if not self.voice_on.get():
            return 0
        try:
            return self.voice.play(text)
        except Exception:
            return 0

    def demo(self, wait=None):
        """Desen nou + pasii tutorialului executati pe rand (wait = ms intre pasi)."""
        self.stop()
        a = self.app
        if not a.confirm_discard():
            return
        a.modified = False
        a.show_axes.set(False)                 # demonstratia porneste de la un desen curat
        a.show_dims.set(True)
        a.new_drawing()
        if a.doc is None:
            return
        x0, x1, y0, y1 = TUTORIALS[self.cur][2]
        a.ax.set_xlim(x0, x1)
        a.ax.set_ylim(y0, y1)
        a.canvas.draw()
        a.update()
        self.b_stop.configure(state="normal")
        self._wait = self.SPEEDS.get(self.speed.get(), 1300) if wait is None else wait
        self._run(0)

    def _run(self, k):
        self._job = None
        steps = TUTORIALS[self.cur][5]
        if k >= len(steps):
            self.show(self.cur, len(steps))
            self.b_stop.configure(state="disabled")
            tip_ = TUTORIALS[self.cur][6]
            if tip_ and self._wait > 0:
                self.say("Sfat: " + tip_)
            self.app.set_status("Demonstratie terminata. Ctrl+Z anuleaza pasii; Incearca singur = porniti instrumentul.")
            return
        self.show(self.cur, k)
        dur = self.say(steps[k][0]) if self._wait > 0 else 0     # pasul este si citit
        try:
            for act in steps[k][1]:
                self._do(act)
                self.app.update()
        except Exception as ex:
            self.app.set_status(f"Demonstratie oprita: {ex}")
            self.stop()
            return
        self.lift()
        if self._wait <= 0:
            self._run(k + 1)
        else:
            self._job = self.after(max(self._wait, dur + 500), lambda: self._run(k + 1))

    def stop(self):
        if getattr(self, "voice", None) is not None:
            self.voice.stop()
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        self._clear_mark()
        self.b_stop.configure(state="disabled")

    def try_it(self):
        self.stop()
        for act in TUTORIALS[self.cur][3]:
            self._do(act)
        self.app.lift()
        self.app.canvas.get_tk_widget().focus_set()

    def close(self):
        self.stop()
        self.app.canvas.draw_idle()
        self.destroy()


# ------------------------------------------------------------ INTRODUCERE DINAMICA (caseta de langa cursor)
# Campurile elementului desenat stau langa cursor, pe desen: valorile urmaresc mouse-ul; ce se tasteaza
# intr-un camp ramane fixat (camp portocaliu), Tab = campul urmator, Enter = punctul se pune, Esc = renunta.
DI_FIELDS = {
    "xy": [("x", "X"), ("y", "Y")],
    "la": [("L", "L"), ("a", "∠")],
    "wh": [("w", "Latime"), ("h", "Inaltime")],
    "r": [("r", "R"), ("d", "Ø")],
    "w": [("w", "Latime")],
    "s": [("s", "∠ parcurs")],
    "v": [("v", "Valoare")],
}
DI_GENERIC = ("fillet", "chamfer", "offset", "join", "bisect", "coinc", "wincopy")
DI_TITLE = {"point": "Punct", "line": "Linie", "pline": "Polilinie", "rect": "Dreptunghi", "circle": "Cerc",
            "arc3": "Arc 3p", "slot": "Canal", "slotarc": "Canal pe cerc", "aligned": "Cota aliniata",
            "horiz": "Cota orizontala", "vert": "Cota verticala", "fillet": "Racordare", "chamfer": "Tesire",
            "offset": "Offset", "join": "Uneste", "bisect": "Bisectoare", "coinc": "Coincidenta",
            "wincopy": "Copiere cu fereastra", "mirror": "Oglindire", "rotate": "Rotire",
            "rotcopy": "Rotire-copiere", "move": "Translatie"}


def di_spec(m, n, xphase=None):
    """(titlu, tip campuri) pentru instrumentul m cu n puncte date; tip = cheie DI_FIELDS, "gen" (un camp
    liber, ca linia de comanda) sau None (instrumentul lucreaza doar prin click -> caseta nu se arata)."""
    t = DI_TITLE.get(m, "")
    if not m:
        return None
    if m in DI_GENERIC or m in SEL_TOOLS:
        return t, "gen"
    if m in DIM_LINEAR:
        return f"{t}: " + ("primul punct" if n == 0 else "al doilea punct" if n == 1 else "pozitia cotei"), "xy"
    if m == "point":
        return t, "xy"
    if m in ("line", "pline"):
        return (f"{t}: primul punct", "xy") if n == 0 else (f"{t}: punctul urmator", "la")
    if m == "rect":
        return (f"{t}: primul colt", "xy") if n == 0 else (f"{t}: coltul opus", "wh")
    if m == "circle":
        return (f"{t}: centrul", "xy") if n == 0 else (f"{t}: raza sau diametrul", "r")
    if m == "arc3":
        return f"{t}: " + ("primul punct", "un punct de pe arc", "punctul final")[min(n, 2)], "xy"
    if m == "slot":
        return [(f"{t}: centrul primului capat", "xy"), (f"{t}: al doilea capat", "la"),
                (f"{t}: latimea", "w")][min(n, 2)]
    if m == "slotarc":
        return [(f"{t}: centrul cercului", "xy"), (f"{t}: inceputul axei", "xy"),
                (f"{t}: sfarsitul axei (sens trigonometric)", "s"), (f"{t}: latimea", "w")][min(n, 3)]
    return None


def _di_num(v, nd=4):
    s = f"{v:.{nd}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


class DynInput:
    """Caseta de introducere dinamica, pusa peste desen langa cursor (panou inchis, accente cyan;
    campurile fixate = chihlimbar)."""
    BG, ACC, EDGE = "#0e1624", "#00c8ff", "#2b3d57"           # fond, accent, contur camp
    ENT, FG, LBL, DIM = "#16233a", "#e6f7ff", "#8fb4d4", "#5f7894"
    LOCK_BG, LOCK_FG = "#3b2a00", "#ffc23d"

    def _entry(self, master, **kw):
        return tk.Entry(master, font=("Consolas", 11), relief="flat", bd=2, background=self.ENT,
                        foreground=self.FG, insertbackground=self.ACC, selectbackground="#0b5f80",
                        selectforeground="#ffffff", highlightthickness=1, highlightbackground=self.EDGE,
                        highlightcolor=self.ACC, **kw)

    def _paint(self, f_):
        if f_["lock"]:
            f_["e"].configure(background=self.LOCK_BG, foreground=self.LOCK_FG, highlightbackground=self.LOCK_FG)
            f_["l"].configure(foreground=self.LOCK_FG)
        else:
            f_["e"].configure(background=self.ENT, foreground=self.FG, highlightbackground=self.EDGE)
            f_["l"].configure(foreground=self.LBL)

    def __init__(self, app, parent):
        self.app = app
        self.parent = parent
        self.f = tk.Frame(parent, background=self.BG, highlightthickness=1, highlightbackground=self.ACC)
        tk.Frame(self.f, background=self.ACC, width=3).grid(row=0, column=0, rowspan=3, sticky="ns")
        self.title = tk.Label(self.f, text="", font=("Segoe UI Semibold", 9), background=self.BG,
                              foreground=self.ACC, anchor="w", padx=6)
        self.title.grid(row=0, column=1, sticky="w", pady=(3, 1))
        self.row = tk.Frame(self.f, background=self.BG, padx=6)
        self.row.grid(row=1, column=1, sticky="w")
        self.gen_lbl = tk.Label(self.row, text="VALOARE", font=("Segoe UI", 8, "bold"), background=self.BG,
                                foreground=self.LBL)
        self.gen = self._entry(self.row, textvariable=app.cmd, width=18)
        self.gen.bind("<Return>", lambda e: (self.commit(), "break")[1])
        self.gen.bind("<KP_Enter>", lambda e: (self.commit(), "break")[1])
        self.hint = tk.Label(self.f, text="", font=("Segoe UI", 8), background=self.BG, foreground=self.DIM,
                             anchor="w", padx=6)
        self.hint.grid(row=2, column=1, sticky="w", pady=(2, 3))
        self.kind, self.key, self.cur = None, None, 0
        self.fields = []          # [{"k", "lbl", "e", "var", "lock"}]
        self.visible = False
        self._px = (40, 40)
        self._setting = False

    # ---- stare
    def has_focus(self):
        w = self.app.focus_get()
        return w is not None and (w is self.gen or any(w is f_["e"] for f_ in self.fields))

    def spec(self):
        a = self.app
        if a.doc is None or getattr(a, "thread_place", None):
            return None
        m = a.mode.get()
        if getattr(a, "_sd", None):
            return "Intindere: valoarea cotei", "v"
        if m in SEL_TOOLS and a.xphase == "angle":
            return DI_TITLE[m] + ": unghi;copii", "gen"
        return di_spec(m, len(a.picks), a.xphase)

    def sync(self, force=False):
        """Reface campurile cand s-a schimbat instrumentul sau pasul (numarul de puncte date)."""
        sp = self.spec()
        key = (self.app.mode.get(), len(self.app.picks), self.app.xphase, sp, id(getattr(self.app, "_sd", None)))
        if key == self.key and not force:
            return
        had = self.has_focus()
        self.key = key
        self._build(sp)
        if had:
            self.app.canvas.get_tk_widget().focus_set()

    def reset(self):
        self.sync(force=True)

    def _build(self, sp):
        for f_ in self.fields:
            f_["e"].destroy()
            f_["l"].destroy()
        self.fields, self.cur = [], 0
        self.gen_lbl.pack_forget()
        self.gen.pack_forget()
        if sp is None:
            self.kind = None
            self.hide()
            return
        title, kind = sp
        self.kind = kind
        self.title.configure(text=title)
        if kind == "gen":
            self.gen_lbl.pack(side="left")
            self.gen.pack(side="left", padx=(3, 0))
            self.hint.configure(text="ENTER gata  ·  ESC renunta  ·  indicatia completa in bara de jos")
        else:
            for k, lbl in DI_FIELDS[kind]:
                l_ = tk.Label(self.row, text=lbl.upper(), font=("Segoe UI", 8, "bold"), background=self.BG,
                              foreground=self.LBL)
                l_.pack(side="left", padx=(8 if self.fields else 0, 3))
                var = tk.StringVar()
                e = self._entry(self.row, textvariable=var, width=10)
                e.pack(side="left")
                f_ = {"k": k, "lbl": lbl, "e": e, "l": l_, "var": var, "lock": False}
                var.trace_add("write", lambda *_a, f_=f_: self._edited(f_))
                e.bind("<Tab>", lambda ev: self.next_field(1))
                e.bind("<Shift-Tab>", lambda ev: self.next_field(-1))
                e.bind("<ISO_Left_Tab>", lambda ev: self.next_field(-1))
                e.bind("<Return>", lambda ev: (self.commit(), "break")[1])
                e.bind("<KP_Enter>", lambda ev: (self.commit(), "break")[1])
                e.bind("<FocusIn>", lambda ev, i=len(self.fields): self._focus_in(i))
                self.fields.append(f_)
            self.hint.configure(text="TAB campul urmator  ·  ENTER gata  ·  ESC renunta")
        self.show()
        self.update_live(*self.app._cursor)

    def show(self):
        if not self.visible:
            self.visible = True
        self.place()

    def hide(self):
        if self.visible:
            self.visible = False
            self.f.place_forget()

    def place(self, px=None):
        if not self.visible:
            return
        if px is not None:
            self._px = px
        x, y = self._px
        cw = self.parent
        W, H = max(cw.winfo_width(), 50), max(cw.winfo_height(), 50)
        self.f.update_idletasks()
        fw, fh = self.f.winfo_reqwidth(), self.f.winfo_reqheight()
        X, Y = x + 22, y + 22
        if X + fw > W - 4:
            X = max(4, x - 22 - fw)
        if Y + fh > H - 4:
            Y = max(4, y - 22 - fh)
        self.f.place(x=X, y=Y)
        self.f.lift()

    def follow_mouse(self, ev=None):
        """Caseta se muta langa cursor (pozitia din evenimentul de mouse, in pixelii ferestrei desenului)."""
        if not self.visible:
            return
        cw = self.parent
        try:
            ge = getattr(ev, "guiEvent", None)
            if ge is not None and getattr(ge, "x", None) is not None and getattr(ge, "widget", None) is cw:
                px = (ge.x, ge.y)
            elif ev is not None and ev.x is not None:
                fb = self.app.fig.bbox
                W, H = cw.winfo_width(), cw.winfo_height()
                px = (ev.x * W / max(fb.width, 1), H - ev.y * H / max(fb.height, 1))
            else:
                px = (cw.winfo_pointerx() - cw.winfo_rootx(), cw.winfo_pointery() - cw.winfo_rooty())
        except Exception:
            return
        self.place(px)

    # ---- campuri
    def _edited(self, f_):
        if self._setting:
            return
        f_["lock"] = bool(f_["var"].get().strip())
        self._paint(f_)
        if self.kind == "r" and f_["lock"]:              # R si Ø sunt legate: se fixeaza unul singur
            for g_ in self.fields:
                if g_ is not f_ and g_["lock"]:
                    g_["lock"] = False
                    self._paint(g_)
        self.app.di_preview()

    def _focus_in(self, i):
        self.cur = i
        e = self.fields[i]["e"]
        if getattr(self, "_no_sel", False):
            self._no_sel = False
            e.select_clear()
        else:
            e.select_range(0, "end")
        e.icursor("end")

    def focus(self, idx=None):
        """Cursorul de tastatura in caseta (campul curent); daca nu se arata -> desenul."""
        self.sync()
        if not self.visible:
            self.app.canvas.get_tk_widget().focus_set()
            return None
        if self.kind == "gen":
            self.gen.focus_set()
            return self.gen
        if not self.fields:
            return None
        if idx is not None:
            self.cur = idx % len(self.fields)
        e = self.fields[self.cur]["e"]
        e.focus_set()
        e.select_range(0, "end")
        e.icursor("end")
        return e

    def next_field(self, step):
        if not self.fields:
            return "break"
        f_ = self.fields[self.cur]
        f_["lock"] = bool(f_["var"].get().strip())        # Tab dupa tastare = valoarea ramane fixata
        self._paint(f_)
        self.focus(self.cur + step)
        return "break"

    def type_char(self, ch):
        """Tasta apasata pe desen -> campul curent al casetei (inlocuieste valoarea afisata)."""
        self.sync()
        if not self.visible:
            return False
        self._no_sel = True                  # intrarea in camp nu mai selecteaza (urmatoarele taste se adauga)
        if self.kind == "gen":
            e = self.gen
            if e.selection_present():
                e.delete("sel.first", "sel.last")
            e.focus_set()
            e.insert("insert", ch)
            return True
        if not self.fields:
            return False
        f_ = self.fields[self.cur]
        e = f_["e"]
        if not f_["lock"]:
            f_["var"].set("")
        e.focus_set()
        e.select_clear()
        e.insert("end", ch)
        e.icursor("end")
        return True

    def locked(self):
        """{cheie: valoare} pentru campurile fixate cu numere valide; None = un camp are text de comanda."""
        out = {}
        for f_ in self.fields:
            if not f_["lock"]:
                continue
            s = f_["var"].get().strip()
            if any(c in s for c in "@;<") or s[:1].lower() == "d" and self.kind == "r" and f_["k"] == "r":
                return None
            try:
                out[f_["k"]] = (calc(s), s[:1] in "+-")
            except ValueError:
                return None
        return out

    def update_live(self, x, y):
        """Campurile nefixate arata valorile date de pozitia mouse-ului."""
        if not self.visible or self.kind in (None, "gen"):
            return
        a = self.app
        p = a.picks
        vals = {}
        if self.kind == "xy":
            vals = {"x": x, "y": y}
        elif self.kind == "v" and getattr(a, "_sd", None):
            vals = {"v": a._sd["cur"]}
        elif self.kind == "la" and p:
            lx, ly = p[-1]
            vals = {"L": math.hypot(x - lx, y - ly), "a": math.degrees(math.atan2(y - ly, x - lx)) % 360}
        elif self.kind == "wh" and p:
            vals = {"w": x - p[0][0], "h": y - p[0][1]}
        elif self.kind == "r" and p:
            r = math.dist(p[0], (x, y))
            vals = {"r": r, "d": 2 * r}
        elif self.kind == "w" and p:
            try:
                vals = {"w": a.slot_width_from(a.mode.get(), p, (x, y))}
            except Exception:
                vals = {}
        elif self.kind == "s" and len(p) >= 2:
            c, st = p[0], p[1]
            vals = {"s": (math.degrees(math.atan2(y - c[1], x - c[0]) - math.atan2(st[1] - c[1], st[0] - c[0]))) % 360}
        lk = self.locked() or {}
        if self.kind == "r" and lk:                     # valoarea pereche a campului fixat
            if "r" in lk:
                vals["d"] = 2 * lk["r"][0]
            if "d" in lk:
                vals["r"] = lk["d"][0] / 2
        self._setting = True
        try:
            for f_ in self.fields:
                if f_["lock"] or f_["k"] not in vals:
                    continue
                nd = 2 if f_["k"] in ("a", "s") else 4
                f_["var"].set(_di_num(vals[f_["k"]], nd))
        finally:
            self._setting = False

    def apply(self, x, y):
        """Punctul (x, y) al mouse-ului ajustat cu valorile fixate (pentru previzualizare si click)."""
        if not self.visible or self.kind in (None, "gen", "w", "v"):
            return x, y
        lk = self.locked()
        if not lk:
            return x, y
        p = self.app.picks
        if self.kind == "xy":
            return (lk["x"][0] if "x" in lk else x), (lk["y"][0] if "y" in lk else y)
        if self.kind == "la" and p:
            lx, ly = p[-1]
            L = lk["L"][0] if "L" in lk else math.hypot(x - lx, y - ly)
            ang = lk["a"][0] if "a" in lk else math.degrees(math.atan2(y - ly, x - lx))
            return polar(lx, ly, L, ang)
        if self.kind == "wh" and p:
            x1, y1 = p[0]

            def side(key, d):
                if key not in lk:
                    return d
                v, signed = lk[key]
                return v if signed else abs(v) * (-1 if d < 0 else 1)
            return x1 + side("w", x - x1), y1 + side("h", y - y1)
        if self.kind == "r" and p:
            r = lk["r"][0] if "r" in lk else lk["d"][0] / 2 if "d" in lk else None
            if r is None:
                return x, y
            cx, cy = p[0]
            d = math.hypot(x - cx, y - cy)
            ux, uy = ((x - cx) / d, (y - cy) / d) if d > 1e-12 else (1.0, 0.0)
            return cx + r * ux, cy + r * uy
        if self.kind == "s" and len(p) >= 2 and "s" in lk:
            c, st = p[0], p[1]
            a0 = math.degrees(math.atan2(st[1] - c[1], st[0] - c[0]))
            return polar(c[0], c[1], math.dist(c, st), a0 + lk["s"][0])
        return x, y

    def commit(self):
        """Enter in caseta: punctul / valoarea se aplica instrumentului."""
        a = self.app
        if self.kind == "gen" or self.kind is None:
            a.on_input()
            return
        m = a.mode.get()
        if self.kind == "v":                            # intindere: valoarea tastata (sau cea de acum)
            lk = self.locked() or {}
            sd = getattr(a, "_sd", None)
            if sd:
                v = lk["v"][0] if "v" in lk else sd["cur"]
                if v > 0:
                    a.stretch_finish(v)
                else:
                    a.set_status("Intindere: valoarea trebuie > 0")
            return
        edited = [f_ for f_ in self.fields if f_["lock"]]
        raw = next((f_["var"].get().strip() for f_ in edited if self._is_raw(f_)), None)
        if raw is not None or not edited:               # text de comanda (@dx;dy, C, d20...) sau Enter gol
            a.cmd.set(raw or "")
            a.on_input()
            self.reset()
            return
        lk = self.locked()
        if self.kind == "w":
            a.cmd.set(_di_num(lk["w"][0], 10))
            a.on_input()
        elif self.kind == "s":
            a.cmd.set(_di_num(lk["s"][0], 10))
            a.on_input()
        else:
            x, y = self.apply(*a._cursor)
            a.add_point(m, x, y)
        self.reset()
        a.update_preview()

    def _is_raw(self, f_):
        s = f_["var"].get().strip()
        if any(c in s for c in "@;<"):
            return True
        if self.kind == "r" and s[:1].lower() == "d":
            return True
        try:
            calc(s)
            return False
        except ValueError:
            return True


class DimInline:
    """Editarea cotei direct pe desen: valoarea apare editabila peste textul cotei, cu cate o sageata pe fiecare
    parte (stanga / dreapta sau sus / jos). Sageata apasata = capatul din partea ei se muta; nicio sageata =
    se modifica simetric. Enter = aplica, Esc = renunta, ⋯ = fereastra completa (toleranta, text, format)."""
    BG, ACC, EDGE, ENT, FG = DynInput.BG, DynInput.ACC, DynInput.EDGE, DynInput.ENT, DynInput.FG
    ON_BG, ON_FG = DynInput.LOCK_BG, DynInput.LOCK_FG

    def __init__(self, app, parent):
        self.app, self.parent = app, parent
        self.dim, self.g, self.side, self.vert = None, None, "sym", False
        self.visible = False
        self.f = tk.Frame(parent, background=self.BG, highlightthickness=1, highlightbackground=self.ACC)
        self.var = tk.StringVar()
        self.e = tk.Entry(self.f, textvariable=self.var, width=11, font=("Consolas", 12, "bold"), relief="flat",
                          bd=2, justify="center", background=self.ENT, foreground=self.FG,
                          insertbackground=self.ACC, selectbackground="#0b5f80", selectforeground="#ffffff",
                          highlightthickness=1, highlightbackground=self.EDGE, highlightcolor=self.ACC)
        self.e.bind("<Return>", lambda ev: (self.apply(), "break")[1])
        self.e.bind("<KP_Enter>", lambda ev: (self.apply(), "break")[1])
        self.e.bind("<Escape>", lambda ev: (self.close(), "break")[1])
        self.e.bind("<Tab>", lambda ev: (self.cycle(), "break")[1])
        mk = lambda: tk.Label(self.f, text="", font=("Segoe UI Symbol", 12), background=self.BG, foreground=self.ACC,
                              padx=4, cursor="hand2")
        self.a_neg, self.a_pos = mk(), mk()         # stanga / jos  si  dreapta / sus
        self.a_neg.bind("<Button-1>", lambda ev: self.toggle("neg"))
        self.a_pos.bind("<Button-1>", lambda ev: self.toggle("pos"))
        self.more = tk.Label(self.f, text="⋯", font=("Segoe UI", 11, "bold"), background=self.BG,
                             foreground="#8fb4d4", padx=3, cursor="hand2")
        self.more.bind("<Button-1>", lambda ev: self.full())
        self.hint = tk.Label(self.f, text="", font=("Segoe UI", 8), background=self.BG, foreground="#5f7894")
        self.ends = {}                              # "neg"/"pos" -> "1"/"2"
        self.art = None                             # capetele care se muta (cercuri portocalii)

    def open(self, dim):
        """Arata editorul peste textul cotei `dim`."""
        self.dim, self.g = dim, dim_geom(dim)
        g = self.g
        for w in (self.e, self.a_neg, self.a_pos, self.more, self.hint):
            w.grid_forget()
        try:
            dec = int(dim.override().get("dimdec", None) or self.app.decimals.get())
        except Exception:
            dec = 7
        v = f"{g['value']:.{max(dec, 0)}f}"
        v = v.rstrip("0").rstrip(".") if "." in v else v
        self.var.set(v.replace(".", ","))
        self.side = "sym"
        self.ends = {}
        if g.get("linear"):
            ux, uy = g["u"]
            self.vert = abs(uy) > abs(ux)
            k = 1 if self.vert else 0
            p1, p2 = g["p1"], g["p2"]
            hi, lo = ("2", "1") if p2[k] >= p1[k] else ("1", "2")
            self.ends = {"pos": hi, "neg": lo}
            if self.vert:
                self.a_pos.configure(text="▲")
                self.a_neg.configure(text="▼")
                self.a_pos.grid(row=0, column=0, columnspan=2)
                self.e.grid(row=1, column=0, padx=4)
                self.more.grid(row=1, column=1)
                self.a_neg.grid(row=2, column=0, columnspan=2)
                self.hint.grid(row=3, column=0, columnspan=2, padx=4)
            else:
                self.a_neg.configure(text="◀")
                self.a_pos.configure(text="▶")
                self.a_neg.grid(row=0, column=0)
                self.e.grid(row=0, column=1, pady=3)
                self.a_pos.grid(row=0, column=2)
                self.more.grid(row=0, column=3)
                self.hint.grid(row=1, column=0, columnspan=4, padx=4)
        elif g.get("angular") and g.get("vertex"):
            self.ends = {"neg": "1", "pos": "2"}
            self.vert = False
            self.a_neg.configure(text="↺")
            self.a_pos.configure(text="↻")
            self.a_neg.grid(row=0, column=0)
            self.e.grid(row=0, column=1, pady=3)
            self.a_pos.grid(row=0, column=2)
            self.more.grid(row=0, column=3)
            self.hint.grid(row=1, column=0, columnspan=4, padx=4)
        else:
            self.e.grid(row=0, column=0, padx=4, pady=3)
            self.more.grid(row=0, column=1)
            self.hint.grid(row=1, column=0, columnspan=2, padx=4)
        self.visible = True
        self.paint()
        self.place()
        self.e.focus_set()
        self.e.select_range(0, "end")
        self.e.icursor("end")
        self.mark()

    def paint(self):
        for k, w in (("neg", self.a_neg), ("pos", self.a_pos)):
            on = self.ends.get(k) is not None and self.ends[k] == self.side
            w.configure(background=self.ON_BG if on else self.BG, foreground=self.ON_FG if on else self.ACC)
        if not self.ends:
            t = "ENTER aplica · ESC renunta · ⋯ toate optiunile"
        elif self.side == "sym":
            t = "SIMETRIC · sageata = se muta doar partea ei · ENTER"
        else:
            k = next(k for k, v in self.ends.items() if v == self.side)
            nm = {(False, "neg"): "stanga", (False, "pos"): "dreapta", (True, "neg"): "jos", (True, "pos"): "sus"}
            t = ("se muta latura " + ("1" if self.side == "1" else "2")) if self.g.get("angular") else \
                f"se muta capatul din {nm[(self.vert, k)]} · ENTER"
        self.hint.configure(text=t)

    def toggle(self, k):
        """Click pe o sageata: alege partea ei; al doilea click pe aceeasi = inapoi la simetric."""
        s_ = self.ends.get(k)
        if s_ is None:
            return
        self.side = "sym" if self.side == s_ else s_
        self.paint()
        self.mark()
        self.e.focus_set()

    def cycle(self):
        """Tab: simetric -> o parte -> cealalta parte -> simetric."""
        if not self.ends:
            return
        order = ["sym", self.ends["neg"], self.ends["pos"]]
        self.side = order[(order.index(self.side) + 1) % 3]
        self.paint()
        self.mark()

    def mark(self):
        """Capatul (capetele) care se muta, marcat pe desen."""
        a = self.app
        pts = []
        g = self.g
        if self.visible and g and g.get("linear"):
            pts = [g["p1"], g["p2"]] if self.side == "sym" else [g["p1"] if self.side == "1" else g["p2"]]
        if self.art is None or self.art.axes is None:
            (self.art,) = a.ax.plot([], [], "o", ms=11, mfc="none", mec="#ff8a00", mew=2.2, zorder=1e6,
                                    scalex=False, scaley=False)
        self.art.set_data([p[0] for p in pts], [p[1] for p in pts])
        a.canvas.draw_idle()

    def place(self):
        a = self.app
        d = self.dim
        p = d.dxf.get("text_midpoint") or d.dxf.get("defpoint")
        cw = self.parent
        W, H = max(cw.winfo_width(), 50), max(cw.winfo_height(), 50)
        fb = a.fig.bbox
        X, Y = a.ax.transData.transform((p[0], p[1]))
        x, y = X * W / max(fb.width, 1), H - Y * H / max(fb.height, 1)
        self.f.update_idletasks()
        fw, fh = self.f.winfo_reqwidth(), self.f.winfo_reqheight()
        self.f.place(x=min(max(4, x - fw / 2), W - fw - 4), y=min(max(4, y - fh / 2), H - fh - 4))
        self.f.lift()

    def apply(self):
        """Enter: valoarea noua (accepta calcule) -> desenul se recalculeaza pe partea aleasa."""
        a = self.app
        try:
            v = calc(self.var.get())
        except ValueError as ex:
            a.set_status(f"Cota: valoare gresita ({ex})")
            return False
        if abs(v - self.g["value"]) <= 1e-7:
            self.close()
            return True
        try:
            a.edit_dimension(self.dim, v, side=self.side)
        except ValueError as ex:
            a.set_status(f"Cota nemodificata: {ex}")
            self.e.configure(highlightbackground="#ff4d4d")
            return False
        self.close(redraw=False)
        return True

    def full(self):
        """⋯ : fereastra completa de editare a cotei (toleranta, text, format, cota impusa)."""
        d = self.dim
        self.close()
        self.app.open_dim_editor(d)

    def close(self, redraw=True):
        if not self.visible:
            return
        self.visible = False
        self.f.place_forget()
        self.e.configure(highlightbackground=self.EDGE)
        a = self.app
        if self.art is not None and self.art.axes is not None:
            self.art.set_data([], [])
        self.dim = None
        a.canvas.get_tk_widget().focus_set()
        if redraw:
            a.canvas.draw_idle()


class UndoList(list):
    """Lista operatiilor anulabile; la fiecare operatie ("replace", scoase, adaugate) App verifica punctele fixe."""

    def __init__(self, it=(), app=None):
        super().__init__(it)
        self.app = app

    def append(self, item):
        super().append(item)
        if self.app is not None and isinstance(item, tuple) and item and item[0] == "replace":
            self.app._fix_watch(item)


class App(tk.Tk):
    @property
    def added_dims(self):
        return self._undo

    @added_dims.setter
    def added_dims(self, v):
        self._undo = UndoList(v, self)

    def __init__(self):
        super().__init__()
        self.title("DXF Manager")
        self.geometry("1400x850")
        try:
            self.state("zoomed")
        except tk.TclError:
            pass
        self.db = DB(DB_PATH)

        self.doc = None
        self.doc_path = None
        self.current_id = None
        self.modified = False
        self.snap_pts = np.zeros((0, 2))
        self.circles = []
        self.picks = []
        self.added_dims = []
        self._marker = self._preview = None
        self._tc, self._tc_job = {}, None          # centre temporare de cerc
        self._pan = None
        self.pick_origin_cb = None
        self.hole_dialog = None
        self.drill_dialog = None                     # postprocesor: fereastra Gaurire G8x
        self.mill_dialog = None                      # postprocesor: fereastra Frezare contur / pocket
        self.post_ops = []                           # postprocesor: operatiile programului CNC

        self.mode = tk.StringVar(value="")
        self.snap = tk.BooleanVar(value=True)
        self.grid_on = tk.BooleanVar(value=True)
        self.grid_step_var = tk.StringVar(value="auto")
        self._grid_art, self._grid_cids, self._grid_s = [], [], None
        self.txt_h = tk.StringVar(value="3.5")
        self.decimals = tk.IntVar(value=7)
        self.strip_zeros = tk.BooleanVar(value=False)
        self.ortho = tk.BooleanVar(value=False)
        self.show_axes = tk.BooleanVar(value=False)       # axele X / Y ca linii pe stratul AXE
        self.show_dims = tk.BooleanVar(value=True)        # cotele vizibile / ascunse (doar pe ecran)
        self.cmd = tk.StringVar()
        self._cursor = (0.0, 0.0)
        self._line_start = None
        self.sel, self._sel_art = [], []
        self.xphase, self.xcenter = "select", None
        self.fillet_r = None
        self.chamfer_d = None
        self.fcorner = None
        self.offset_sel = None
        self.co = None                               # coincidenta: piesa aleasa si elementul ei
        self.pp = None                               # perpendicular: linia aleasa
        self.wc = None                               # copiere cu fereastra: obiecte, punct de baza, ultima tinta
        self.co_copy = False                         # coincidenta: True = copiere (de mai multe ori)
        self.grid_dialog = None                      # copiere in grila: fereastra deschisa
        self.thread_place = None                     # filet pus pe desen: {"kind": "click"/"box", "dlg": ThreadDialog}
        self._tdrag = None                           # tabel mutat cu mouse-ul
        self.bis = None                              # bisectoare: (varf, directie, lungime implicita)
        self._sd = None                              # intindere: cota trasa de capat (dict) sau None

        self._build_ui()
        self.cmd.trace_add("write", self._fillet_live)
        self.refresh_list()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
            self.after(200, lambda: self.load_file(sys.argv[1]))

    # ------------------------------------------------------------ UI
    def _build_ui(self):
        style = ttk.Style(self)
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass

        import tkinter.font as tkfont
        for fn in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
            try:
                tkfont.nametofont(fn).configure(size=10)
            except tk.TclError:
                pass
        style.configure("Treeview", rowheight=24)
        style.configure("Group.TLabelframe.Label", font=("Segoe UI", 9, "bold"), foreground="#1f4e79")
        style.configure("Group.TLabelframe", padding=(4, 0, 4, 3))
        self.tool_font = ("Segoe UI", 10)
        self._tips = []

        def group(parent, title):
            if parent.winfo_children():          # linie verticala subtire intre grupuri
                tk.Frame(parent, width=1, background=BAR_LINE).pack(side="left", fill="y", padx=(0, 5), pady=3)
            g = ttk.LabelFrame(parent, text=title, style="Group.TLabelframe")
            g.pack(side="left", padx=(0, 6), pady=2, fill="y")
            return g

        def hline():                             # linie orizontala subtire intre randuri
            tk.Frame(bar, height=1, background=BAR_LINE).pack(side="top", fill="x", padx=6)

        install_round_buttons(self)

        def tool(parent, text, mode):
            b = ttk.Radiobutton(parent, text=text, value=mode, variable=self.mode, command=self.on_mode,
                                style="Tool.TRadiobutton", cursor="hand2", takefocus=False)
            b.pack(side="left", padx=2, pady=2)
            self._tips.append(Tooltip(b, HELP.get(mode, "")))
            return b

        def action(parent, text, cmd, key, bold=False):
            b = ttk.Button(parent, text=text, command=cmd, style="ToolBold.TButton" if bold else "Tool.TButton",
                           cursor="hand2", takefocus=False)
            b.pack(side="left", padx=2, pady=2)
            self._tips.append(Tooltip(b, HELP.get(key, "")))
            return b

        bar = tk.Frame(self, background="#eef1f5")
        self.tool_bar = bar
        bar.pack(side="top", fill="x")
        r1 = tk.Frame(bar, background="#eef1f5", padx=6, pady=2)
        r1.pack(side="top", fill="x")
        g = group(r1, "Fisier")
        action(g, "📂 Deschide", self.open_dxf, "open")
        action(g, "🗋 Nou", self.new_drawing, "new")
        action(g, "💾 Salveaza", self.save_changes, "save")
        mb = ttk.Button(g, text="▾", width=2, style="Tool.TButton", cursor="hand2", takefocus=False)
        mb.pack(side="left", padx=(0, 2), pady=2)
        mb.configure(command=lambda w=mb: self.save_menu(w))
        self._tips.append(Tooltip(mb, HELP["saveas"]))
        action(g, "➕ In baza", self.add_to_db, "adddb")
        g = group(r1, "Vizualizare")
        action(g, "⛶ Incadreaza", self.fit_view, "fit")
        tool(g, "⬚ Selectare", "")
        g = group(r1, "Masina")
        action(g, "⬇ Export profil", self.export_profile, "export_profile", bold=True)
        tool(g, "▦ Pocket", "pocket")
        tool(g, "◎ Trocoidal", "troc")
        g = group(r1, "Macro")
        action(g, "⌨ Coordonate", self.open_coords, "coords")
        action(g, "⚙ Roata", self.open_gear, "gear")
        action(g, "Alezaj+pana", self.open_key, "key")
        action(g, "⊕ Tabel gauri", self.open_holes, "holes")
        g = group(r1, "Pozitionare")
        self.coinc_btn = tool(g, "⊜ Coincidenta", "coinc")
        mb = ttk.Button(g, text="▾", width=2, style="Tool.TButton", cursor="hand2", takefocus=False)
        mb.pack(side="left", padx=(0, 2), pady=2)
        mb.configure(command=lambda w=mb: self.coinc_menu(w))
        self._tips.append(Tooltip(mb, "Coincidenta: muta piesa sau o COPIAZA de mai multe ori"))
        self.paral_btn = tool(g, "∥ Paralel", "paral")
        mb = ttk.Button(g, text="▾", width=2, style="Tool.TButton", cursor="hand2", takefocus=False)
        mb.pack(side="left", padx=(0, 2), pady=2)
        mb.configure(command=lambda w=mb: self.paral_menu(w))
        self._tips.append(Tooltip(mb, "Paralel / Perpendicular"))

        hline()
        r2 = tk.Frame(bar, background="#eef1f5", padx=6, pady=2)
        r2.pack(side="top", fill="x")
        g = group(r2, "Desenare")
        for lbl, m in (("• Punct", "point"), ("╱ Linie", "line"), ("⌇ Polilinie", "pline"),
                       ("▭ Dreptunghi", "rect"), ("◯ Cerc", "circle"), ("◠ Arc 3p", "arc3"),
                       ("⟋◯ Tangenta", "tangent"), ("∠ Bisectoare", "bisect"), ("⊂⊃ Canal", "slot")):
            b = tool(g, lbl, m)
            if m in ("circle", "slot"):
                mb = ttk.Button(g, text="▾", width=2, style="Tool.TButton", cursor="hand2", takefocus=False)
                mb.pack(side="left", padx=(0, 2), pady=2)
            if m == "circle":
                self.circ_btn = b
                mb.configure(command=lambda w=mb: self.circle_menu(w))
                self._tips.append(Tooltip(mb, "Alte cercuri: tangent la 2 linii + raza, tangent la 3 linii"))
            elif m == "slot":
                self.slot_btn = b
                mb.configure(command=lambda w=mb: self.slot_menu(w))
                self._tips.append(Tooltip(mb, "Canal alungit: drept sau pe cerc"))
        action(g, "⬡ Poligon", self.open_polygon, "polygon")
        g = group(r2, "Cotare")
        for lbl, m in (("↔ Orizontala", "horiz"), ("↕ Verticala", "vert"), ("⤢ Aliniata", "aligned"),
                       ("Ø Diametru", "diam"), ("R Raza", "rad"), ("∠ Unghiulara", "angle")):
            tool(g, lbl, m)
        self.dimedit_btn = tool(g, "✎ Editeaza cota", "dimedit")
        mb = ttk.Button(g, text="▾", width=2, style="Tool.TButton", cursor="hand2", takefocus=False)
        mb.pack(side="left", padx=(0, 2), pady=2)
        mb.configure(command=lambda w=mb: self.dimedit_menu(w))
        self._tips.append(Tooltip(mb, "Editeaza cota (si intindere: trageti capatul cotei) sau Puncte fixe"))

        hline()
        r2b = tk.Frame(bar, background="#eef1f5", padx=6, pady=2)
        r2b.pack(side="top", fill="x")
        g = group(r2b, "Modificare")
        self.trim_btn = tool(g, "✂ Trim", "trim")
        mb = ttk.Button(g, text="▾", width=2, style="Tool.TButton", cursor="hand2", takefocus=False)
        mb.pack(side="left", padx=(0, 2), pady=2)
        mb.configure(command=lambda w=mb: self.trim_menu(w))
        self._tips.append(Tooltip(mb, "Trim sau Separare profil (intrerupe profilul intr-un punct / la intersectii)"))
        for lbl, m in (("⟼ Prelungire", "extend"), ("⟼⟻ Intersectie", "extend2"),
                       ("⇉ Offset", "offset"), ("⛓ Uneste", "join"), ("◜ Racordare", "fillet"),
                       ("◸ Tesire", "chamfer"), ("⇋ Oglindire", "mirror"), ("↻ Rotire", "rotate"),
                       ("⟳ Rotire-copiere", "rotcopy"), ("✥ Translatie", "move"), ("🗑 Sterge", "erase")):
            tool(g, lbl, m)
        action(g, "↶", self.undo_dim, "undo")             # doar pictograma (loc pentru Separare); Ctrl+Z
        g = group(r2b, "Tehnologie")
        action(g, "⊘ Filet", self.open_thread, "thread")
        mb = action(g, "± Tolerante ▾", None, "tol")
        mb.configure(command=lambda w=mb: self.tol_menu(w))
        g = group(r2b, "Ajutor")
        action(g, "❓ Tutoriale", self.open_tutorials, "tutorials", bold=True)
        action(g, "📖 Manual", self.open_manual, "manual")

        hline()
        r3 = tk.Frame(bar, background="#eef1f5", padx=8, pady=4)
        r3.pack(side="top", fill="x")
        for txt, var, key in (("Orto (F8)", self.ortho, "ortho"), ("Agatare (F3)", self.snap, "snap")):
            c = tk.Checkbutton(r3, text=txt, variable=var, font=self.tool_font, background="#eef1f5",
                               activebackground="#eef1f5")
            c.pack(side="left", padx=4)
            self._tips.append(Tooltip(c, HELP[key]))
        c = tk.Checkbutton(r3, text="Grila (F7)", variable=self.grid_on, command=self.update_grid,
                           font=self.tool_font, background="#eef1f5", activebackground="#eef1f5")
        c.pack(side="left", padx=(4, 2))
        self._tips.append(Tooltip(c, HELP["grid"]))
        tk.Label(r3, text="pas:", font=self.tool_font, background="#eef1f5").pack(side="left")
        gcb = ttk.Combobox(r3, textvariable=self.grid_step_var, width=5,
                           values=["auto", "0,1", "0,5", "1", "2", "5", "10", "20", "50", "100"])
        gcb.pack(side="left", padx=(2, 2))
        gcb.bind("<<ComboboxSelected>>", lambda e: self.update_grid())
        gcb.bind("<Return>", lambda e: self.update_grid())
        gcb.bind("<FocusOut>", lambda e: self.update_grid())
        self._tips.append(Tooltip(gcb, HELP["gridstep"]))
        self.grid_lbl = tk.Label(r3, text="", font=("Segoe UI", 9), foreground="#557", background="#eef1f5",
                                 width=9, anchor="w")
        self.grid_lbl.pack(side="left")
        c = tk.Checkbutton(r3, text="Axe", variable=self.show_axes, command=self.toggle_axes,
                           font=self.tool_font, background="#eef1f5", activebackground="#eef1f5")
        c.pack(side="left", padx=(6, 2))
        self._tips.append(Tooltip(c, HELP["axes"]))
        c = tk.Checkbutton(r3, text="Cote", variable=self.show_dims, command=self.toggle_dims,
                           font=self.tool_font, background="#eef1f5", activebackground="#eef1f5")
        c.pack(side="left", padx=(2, 2))
        self._tips.append(Tooltip(c, HELP["dimshow"]))
        ttk.Separator(r3, orient="vertical").pack(side="left", fill="y", padx=8)
        self.cons_inf = tk.BooleanVar(value=True)
        b = ttk.Button(r3, text="┄ Constructie", command=self.cons_toggle, style="Tool.TButton", cursor="hand2",
                       takefocus=False)
        b.pack(side="left", padx=(0, 0))
        self._tips.append(Tooltip(b, HELP["cons"]))
        mb = ttk.Button(r3, text="▾", width=2, style="Tool.TButton", cursor="hand2", takefocus=False)
        mb.pack(side="left", padx=(0, 2))
        mb.configure(command=lambda w=mb: self.cons_menu(w))
        self._tips.append(Tooltip(mb, "Optiuni: linii infinite; selecteaza / sterge toate elementele de constructie"))
        b = ttk.Radiobutton(r3, text="⬠ Profil", value="consprof", variable=self.mode, command=self.on_mode,
                            style="Tool.TRadiobutton", cursor="hand2", takefocus=False)
        b.pack(side="left", padx=2)
        self._tips.append(Tooltip(b, HELP["consprof"]))
        ttk.Separator(r3, orient="vertical").pack(side="left", fill="y", padx=10)
        tk.Label(r3, text="Text cote:", font=self.tool_font, background="#eef1f5").pack(side="left")
        cb = ttk.Combobox(r3, textvariable=self.txt_h, values=[f"{h:g}" for h in TEXT_HEIGHTS], width=5)
        cb.pack(side="left", padx=(2, 8))
        self._tips.append(Tooltip(cb, HELP["txth"]))
        tk.Label(r3, text="Zecimale:", font=self.tool_font, background="#eef1f5").pack(side="left")
        sp = ttk.Spinbox(r3, from_=0, to=8, textvariable=self.decimals, width=3)
        sp.pack(side="left", padx=(2, 8))
        self._tips.append(Tooltip(sp, HELP["dec"]))
        c = tk.Checkbutton(r3, text="Fara zerouri finale", variable=self.strip_zeros, font=self.tool_font,
                           background="#eef1f5", activebackground="#eef1f5")
        c.pack(side="left")
        self._tips.append(Tooltip(c, HELP["zeros"]))
        self._fmt_job = None
        self.decimals.trace_add("write", lambda *a: self._schedule_dim_format())
        self.strip_zeros.trace_add("write", lambda *a: self._schedule_dim_format())
        self._fmt_quiet = False
        self.txt_h.trace_add("write", lambda *a: self._schedule_dim_format())
        self.bind("<F1>", lambda e: self.open_tutorials())
        self.bind("<F8>", lambda e: self.ortho.set(not self.ortho.get()))
        self.bind("<F3>", lambda e: self.snap.set(not self.snap.get()))
        self.bind("<F7>", lambda e: (self.grid_on.set(not self.grid_on.get()), self.update_grid()))

        hline()
        pw = ttk.PanedWindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True)
        self.pw = pw

        # ---- stanga: taburile Baza desene / Postprocesor
        self.left_nb = ttk.Notebook(pw)
        pw.add(self.left_nb, weight=0)
        left = ttk.Frame(self.left_nb, padding=4)
        self.left_nb.add(left, text="🗄 Baza desene")
        self.post_tab = PostTab(self.left_nb, self)
        self.left_nb.add(self.post_tab, text="⚙ Postprocesor")
        sf = ttk.LabelFrame(left, text="Cautare in baza", padding=4)
        sf.pack(fill="x")
        self.s_field = tk.StringVar(value="Toate campurile")
        ttk.Combobox(sf, textvariable=self.s_field, state="readonly", width=15,
                     values=["Toate campurile"] + [l for _, l in FIELDS]).grid(row=0, column=0, padx=2)
        self.s_value = tk.StringVar()
        e = ttk.Entry(sf, textvariable=self.s_value, width=24)
        e.grid(row=0, column=1, padx=2, sticky="we")
        e.bind("<Return>", lambda ev: self.refresh_list())
        ttk.Button(sf, text="Cauta", command=self.refresh_list).grid(row=0, column=2, padx=2)
        ttk.Button(sf, text="Toate", command=self.clear_search).grid(row=0, column=3, padx=2)
        sf.columnconfigure(1, weight=1)

        tf = ttk.Frame(left)
        tf.pack(fill="both", expand=True, pady=4)
        cols = [f for f, _ in FIELDS]
        self.tree = ttk.Treeview(tf, columns=cols, show="headings", selectmode="extended")
        widths = {"cod": 90, "denumire": 150, "destinatie": 110, "descriere": 170}
        for f, lbl in FIELDS:
            self.tree.heading(f, text=lbl)
            self.tree.column(f, width=widths[f], anchor="w")
        ys = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=ys.set)
        self.tree.pack(side="left", fill="both", expand=True)
        ys.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.open_selected())

        bf = ttk.Frame(left)
        bf.pack(fill="x")
        for i, (t, c) in enumerate([("Deschide", self.open_selected), ("Editeaza date", self.edit_selected),
                                    ("Sterge", self.delete_selected), ("Selecteaza tot", self.select_all)]):
            ttk.Button(bf, text=t, command=c).grid(row=0, column=i, sticky="we", padx=1, pady=1)
        ttk.Button(bf, text="📄 Export PDF", command=self.export_pdf).grid(
            row=1, column=0, columnspan=2, sticky="we", padx=1, pady=1)
        ttk.Button(bf, text="🧾 Nota de comanda", command=self.make_order).grid(
            row=1, column=2, columnspan=2, sticky="we", padx=1, pady=1)
        for i in range(4):
            bf.columnconfigure(i, weight=1)
        ttk.Label(left, text="Export / nota: randurile selectate; daca nu e nimic selectat,\n"
                             "toate randurile afisate (rezultatul cautarii).",
                  foreground="#555").pack(anchor="w", pady=(4, 0))

        # ---- dreapta: vizualizare
        right = ttk.Frame(pw)
        pw.add(right, weight=1)
        hdr = ttk.Frame(right)
        hdr.pack(fill="x")
        self.panel_btns = {}
        for key_, txt_, tip_ in (("db", "🗄 Baza desene", "Arata / ascunde panoul Baza desene (din stanga)"),
                                 ("post", "⚙ Postprocesor", "Arata / ascunde panoul Postprocesor (din stanga)")):
            b_ = ttk.Button(hdr, text=txt_, style="Tool.TButton", cursor="hand2", takefocus=False,
                            command=lambda k_=key_: self.toggle_panel(k_))
            b_.pack(side="left", padx=(4, 0), pady=2)
            self._tips.append(Tooltip(b_, tip_))
            self.panel_btns[key_] = b_
        self.stanta_mod = load_stanta()           # None in varianta portabila "doar DXF"
        hdr_btns_ = [("🔍 Verificare DXF", self.open_dxf_check, "dxfcheck"),
                     ("✔ Curatare DXF", self.open_dxf_clean, "dxfclean")]
        if self.stanta_mod is not None:
            hdr_btns_.append(("⚒ Stanta", self.open_stanta, "stanta"))
        for txt_, cmd_, key_ in hdr_btns_:
            b_ = ttk.Button(hdr, text=txt_, style="Tool.TButton", cursor="hand2", takefocus=False, command=cmd_)
            b_.pack(side="right", padx=(0, 4), pady=2)
            self._tips.append(Tooltip(b_, HELP[key_]))
        self.left_nb.bind("<<NotebookTabChanged>>", lambda e: self._panel_btn_style(), add="+")
        self._panel_btn_style()
        self.info = ttk.Label(hdr, text="Niciun desen deschis", font=("Segoe UI", 10, "bold"), padding=4)
        self.info.pack(side="left", anchor="w")
        self.fig = Figure(facecolor="white")
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.axis("off")
        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        self.toolbar = NavigationToolbar2Tk(self.canvas, right, pack_toolbar=False)
        self.toolbar.update()
        self.toolbar.pack(side="bottom", fill="x")
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.mpl_connect("scroll_event", self.on_scroll)
        self.canvas.mpl_connect("button_press_event", self.on_press)
        self.canvas.mpl_connect("button_release_event", self.on_release)
        self.canvas.mpl_connect("motion_notify_event", self.on_motion)
        self.canvas.mpl_connect("draw_event", self._on_full_draw)
        self._bg = None
        self.canvas.mpl_connect("resize_event", lambda e: self.update_grid())
        cw = self.canvas.get_tk_widget()
        # caseta de introducere dinamica (langa cursor); campul ei liber tine locul liniei de comanda
        self.di = DynInput(self, cw)
        self.dim_inline = DimInline(self, cw)
        self.cmd_entry = self.di.gen
        cw.bind("<Enter>", lambda e: None if self.di.has_focus() else cw.focus_set(), add="+")
        cw.bind("<Key>", self._forward_key, add="+")
        cw.bind("<Tab>", lambda e: (self.di.focus(), "break")[1])

        self.status = tk.Label(self, text="", relief="sunken", anchor="w", padx=8, pady=4,
                               font=("Segoe UI", 11), background="#fff8e1", foreground="#1f2d3d")
        self.status.pack(side="bottom", fill="x")
        self.bind("<Escape>", lambda e: self.cancel_pick())
        self.bind("<Control-z>", lambda e: self.undo_dim())
        self.bind("<Delete>", self.on_delete_key)

    def _forward_key(self, ev):
        """Tastare direct pe desen -> campul curent al casetei de langa cursor."""
        if ev.keysym in ("Return", "KP_Enter"):
            self.di.sync()
            if self.di.visible:
                self.di.commit()
            else:
                self.on_input()
            return "break"
        if ev.char and ev.char.isprintable() and not ev.char.isspace():
            self.di.sync()
            if self.di.visible and self.di.type_char(ev.char):
                return "break"

    def di_preview(self):
        """Valoare tastata in caseta: forma provizorie se reface imediat (fara miscarea mouse-ului)."""
        if self.doc is None or not hasattr(self, "di"):
            return
        fx, fy = getattr(self, "_cursor_free", self._cursor)
        self.di.update_live(fx, fy)
        self._cursor = self.di.apply(fx, fy)
        try:
            self.update_preview(draw=False)
            self._blit_overlay()
        except Exception:
            pass

    def on_delete_key(self, ev=None):
        """Tasta Delete: sterge obiectele selectate pe desen (nu cand se scrie intr-un camp / tabel)."""
        w = self.focus_get()
        cmd_empty = w is self.cmd_entry and not self.cmd.get()     # campul Comanda gol: Delete = desenul
        if not cmd_empty and isinstance(w, (tk.Entry, ttk.Entry, tk.Text, ttk.Treeview, ttk.Combobox,
                                            tk.Spinbox, ttk.Spinbox)):
            return None
        if self.doc is None:
            return None
        sel = [e for e in self.sel if e.is_alive]
        if not sel:
            self.set_status("Delete: nu e nimic selectat. Selectati obiectele (Selectare) sau folositi Sterge "
                            "(click pe obiect sau fereastra trasa cu mouse-ul).")
            return "break"
        self.sel = []
        self.replace_entities(sel, [], f"Sterse {len(sel)} obiecte selectate (Delete).  Ctrl+Z = anuleaza")
        self.draw_selection()
        return "break"

    def set_status(self, t):
        self.status.configure(text=t)

    def update_info(self):
        if not self.doc:
            self.info.configure(text="Niciun desen deschis")
            return
        if self.current_id:
            r = self.db.get(self.current_id)
            t = f"[{r['cod']}] {r['denumire']}  —  {r['destinatie'] or ''}"
        else:
            t = f"{os.path.basename(self.doc_path or 'nou')}  (nu este in baza)"
        if self.modified:
            t += "   ● modificat"
        self.info.configure(text=t)

    # ------------------------------------------------------------ lista
    def clear_search(self):
        self.s_value.set("")
        self.refresh_list()

    def refresh_list(self):
        field = FIELD_BY_LABEL.get(self.s_field.get())
        rows = self.db.search(field, self.s_value.get())
        self.tree.delete(*self.tree.get_children())
        for r in rows:
            self.tree.insert("", "end", iid=str(r["id"]),
                             values=(r["cod"], r["denumire"], r["destinatie"] or "",
                                     (r["descriere"] or "").replace("\n", " ")))
        self.set_status(f"{len(rows)} desen(e) in lista")

    def select_all(self):
        self.tree.selection_set(self.tree.get_children())

    def target_records(self):
        ids = self.tree.selection() or self.tree.get_children()
        return [self.db.get(int(i)) for i in ids]

    # ------------------------------------------------------------ fisiere
    def confirm_discard(self):
        if not self.modified:
            return True
        a = messagebox.askyesnocancel("Modificari nesalvate",
                                      "Desenul curent are modificari nesalvate. Le salvez?")
        if a is None:
            return False
        if a:
            return self.save_changes()
        return True

    def open_dxf(self):
        if not self.confirm_discard():
            return
        p = filedialog.askopenfilename(title="Deschide DXF", filetypes=[
            ("DXF si PLD", "*.dxf *.pld"), ("DXF", "*.dxf"), ("PLD (Kovoprog / AGIEVision)", "*.pld"), ("Toate", "*.*")])
        if p:
            self.load_file(p)

    def load_file(self, path, rid=None):
        self._cancel_fmt()
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            self.doc = read_dxf(path)
        except Exception as ex:
            messagebox.showerror("Eroare", f"Nu pot citi fisierul:\n{path}\n\n{ex}")
            return
        finally:
            self.config(cursor="")
        self.doc_path, self.current_id = path, rid
        if path.lower().endswith(".pld"):          # numele DXF-ului rezultat (fisierul .pld nu se scrie niciodata)
            self.doc_path = os.path.splitext(path)[0] + ".dxf"
        self.modified = False
        self.show_axes.set(bool(self.axes_ents()))
        self.added_dims = []
        self.picks = []
        self.collect_geometry()
        self.auto_text_height()
        self.render(keep_view=False)
        self.toolbar.update()
        self.update_info()
        self._post_doc_changed()
        if path.lower().endswith(".pld"):
            self.set_status(f"Convertit din PLD: {path}  - Salveaza ca... pentru DXF")
        else:
            self.set_status(f"Deschis: {path}")

    def _post_doc_changed(self):
        """Alt desen: fereastra Gaurire (pozitiile desenului vechi) se inchide; antetul programului se reface."""
        if self.drill_dialog is not None and self.drill_dialog.winfo_exists():
            self.drill_dialog.close()
        if self.mill_dialog is not None and self.mill_dialog.winfo_exists():
            self.mill_dialog.close()
        self.post_tab.refresh_program()
        if getattr(self, "dxf_dialog", None) is not None and self.dxf_dialog.winfo_exists():
            self.dxf_dialog.close()

    def save_as(self):
        if not self.doc:
            return
        ini = {}
        if self.doc_path and not self.current_id:      # ex. desen PLD: se propune nume.dxf langa el
            ini = dict(initialdir=os.path.dirname(self.doc_path), initialfile=os.path.basename(self.doc_path))
        p = filedialog.asksaveasfilename(defaultextension=".dxf", filetypes=[("DXF", "*.dxf")], **ini)
        if p:
            self.doc.saveas(p)
            if not self.current_id:
                self.doc_path, self.modified = p, False
                self.update_info()
            self.set_status(f"Salvat: {p}")

    # ---- axele X / Y (strat AXE) si afisarea cotelor
    def axes_ents(self):
        return [e for e in self.doc.modelspace()
                if e.dxftype() == "LINE" and e.dxf.get("layer", "0").upper() == AXES_LAYER]

    def add_axes(self):
        """Axele X si Y prin origine, putin mai lungi decat desenul (linie punct-linie)."""
        doc, msp = self.doc, self.doc.modelspace()
        ext = bbox.extents([e for e in msp if is_profile_entity(e)])
        if ext.has_data:
            x0, y0, x1, y1 = min(ext.extmin.x, 0), min(ext.extmin.y, 0), max(ext.extmax.x, 0), max(ext.extmax.y, 0)
        else:
            x0, y0, x1, y1 = -40.0, -40.0, 40.0, 40.0
        m = 0.3 * max(x1 - x0, y1 - y0) + 25
        x0, y0, x1, y1 = x0 - m, y0 - m, x1 + m, y1 + m
        lt = "CENTER" if "CENTER" in doc.linetypes else "CONTINUOUS"
        if AXES_LAYER not in doc.layers:
            doc.layers.add(AXES_LAYER, color=AXES_COLOR, linetype=lt)
        else:
            doc.layers.get(AXES_LAYER).color = AXES_COLOR
        L = max(x1 - x0, y1 - y0)
        at = {"layer": AXES_LAYER, "linetype": lt, "ltscale": max(L / 350.0, 0.02), "color": AXES_COLOR,
              "lineweight": 35}
        msp.add_line((x0, 0), (x1, 0), dxfattribs=at)
        msp.add_line((0, y0), (0, y1), dxfattribs=at)

    def remove_axes(self):
        msp = self.doc.modelspace()
        for e in self.axes_ents():
            msp.delete_entity(e)

    def toggle_axes(self):
        if self.doc is None:
            return
        self.remove_axes()
        if self.show_axes.get():
            self.add_axes()
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.set_status("Axe puse: X si Y prin origine (strat AXE) - se pot folosi la cote, nu intra in profil."
                        if self.show_axes.get() else "Axe luate din desen.")

    def toggle_dims(self):
        if self.doc is None:
            return
        self.render(keep_view=True)
        n = sum(1 for e in self.doc.modelspace() if e.dxftype() == "DIMENSION")
        self.set_status(f"Cote afisate ({n})." if self.show_dims.get() else
                        f"Cote ascunse pe ecran ({n} raman in desen).")

    def new_drawing(self):
        """Desen nou, gol, in mm, cu originea 0,0 pe ecran."""
        if not self.confirm_discard():
            return
        self._cancel_fmt()
        self.doc = new_doc()
        if self.show_axes.get():
            self.add_axes()
        self.doc_path, self.current_id, self.modified = None, None, False
        self.added_dims, self.picks = [], []
        self.collect_geometry()
        self._quiet_txt_h("3.5")
        self.render(keep_view=False)
        self.toolbar.update()
        self.mode.set("line")
        self.on_mode()
        self.update_info()
        self._post_doc_changed()
        self.canvas.get_tk_widget().focus_set()

    def add_to_db(self):
        if not self.doc:
            messagebox.showinfo("DXF Manager", "Deschideti intai un fisier DXF.")
            return
        d = RecordDialog(self, self.db, "Adauga desen in baza").result
        if not d:
            return
        fname = safe_name(d["cod"]) + ".dxf"
        k = 1
        while os.path.exists(os.path.join(STORE, fname)):
            fname = f"{safe_name(d['cod'])}_{k}.dxf"
            k += 1
        dest = os.path.join(STORE, fname)
        self.doc.saveas(dest)
        rid = self.db.add(d["cod"], d["denumire"], d["destinatie"], d["descriere"], fname)
        self.current_id, self.doc_path, self.modified = rid, dest, False
        self.refresh_list()
        if self.tree.exists(str(rid)):
            self.tree.selection_set(str(rid))
            self.tree.see(str(rid))
        self.update_info()
        self.set_status(f"Adaugat in baza: {d['cod']}")

    def save_changes(self):
        if not self.doc:
            return False
        if not self.current_id:
            if messagebox.askyesno("Salvare", "Desenul nu este in baza. Il adaug acum?"):
                self.add_to_db()
                return not self.modified
            return False
        self.doc.saveas(self.doc_path)
        self.db.update(self.current_id)
        self.modified = False
        self.update_info()
        self.set_status(f"Salvat: {self.doc_path}")
        return True

    def open_selected(self):
        sel = self.tree.selection()
        if not sel or not self.confirm_discard():
            return
        r = self.db.get(int(sel[0]))
        p = os.path.join(STORE, r["fisier"])
        if not os.path.exists(p):
            messagebox.showerror("Lipsa fisier", f"Fisierul nu exista:\n{p}")
            return
        self.load_file(p, rid=r["id"])

    def edit_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        r = self.db.get(int(sel[0]))
        d = RecordDialog(self, self.db, "Editeaza date desen", rec=r, exclude_id=r["id"]).result
        if not d:
            return
        self.db.update(r["id"], cod=d["cod"], denumire=d["denumire"],
                       destinatie=d["destinatie"], descriere=d["descriere"])
        self.refresh_list()
        self.update_info()

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        recs = [self.db.get(int(i)) for i in sel]
        names = "\n".join(f"  {r['cod']} – {r['denumire']}" for r in recs[:15])
        if not messagebox.askyesno("Stergere", f"Stergeti din baza {len(recs)} desen(e)?\n{names}\n\n"
                                               "Fisierele DXF se muta in folderul desene\\_sterse."):
            return
        trash = os.path.join(STORE, "_sterse")
        os.makedirs(trash, exist_ok=True)
        for r in recs:
            src = os.path.join(STORE, r["fisier"])
            if os.path.exists(src):
                shutil.move(src, os.path.join(trash, f"{datetime.datetime.now():%Y%m%d_%H%M%S}_{r['fisier']}"))
            self.db.delete(r["id"])
            if r["id"] == self.current_id:
                self.current_id = None
        self.refresh_list()
        self.update_info()

    # ------------------------------------------------------------ randare
    def collect_geometry(self):
        pts, circles, extra = [], [], []
        try:
            ents = disassemble.recursive_decompose(self.doc.modelspace())
            for e in ents:
                t = e.dxftype()
                try:
                    if t == "LINE":
                        s, en = e.dxf.start, e.dxf.end
                        pts += [(s.x, s.y), (en.x, en.y), ((s.x + en.x) / 2, (s.y + en.y) / 2)]
                    elif t == "LWPOLYLINE":
                        self._poly_geom([(x, y, b) for x, y, b in e.get_points("xyb")],
                                        e.closed, pts, circles)
                    elif t == "POLYLINE":
                        self._poly_geom([(v.dxf.location.x, v.dxf.location.y, v.dxf.get("bulge", 0))
                                         for v in e.vertices], e.is_closed, pts, circles)
                    elif t in ("CIRCLE", "ARC"):
                        c, r = e.dxf.center, e.dxf.radius
                        circles.append((c.x, c.y, r))
                        pts.append((c.x, c.y))
                        if t == "ARC":
                            pts += [(e.start_point.x, e.start_point.y), (e.end_point.x, e.end_point.y)]
                        else:
                            pts += [(c.x + r, c.y), (c.x - r, c.y), (c.x, c.y + r), (c.x, c.y - r)]
                    elif t == "POINT":
                        extra.append((e.dxf.location.x, e.dxf.location.y, "Nod"))
                    elif t == "ELLIPSE":
                        extra.append((e.dxf.center.x, e.dxf.center.y, "Cen"))
                    elif t == "SPLINE":
                        cp = list(e.control_points)
                        if cp:
                            extra += [(cp[0][0], cp[0][1], "End"), (cp[-1][0], cp[-1][1], "End")]
                except Exception:
                    continue
        except Exception:
            pass
        # puncte de intersectie (pentru agatare) – doar la desene de marime rezonabila
        prims = []
        try:
            for e in disassemble.recursive_decompose(self.doc.modelspace()):
                try:
                    prims += ent_prims(e)
                except Exception:
                    pass
        except Exception:
            pass
        try:
            xls = [e for e in self.doc.modelspace() if e.dxftype() in INF_TYPES]
            if xls:
                box_ = cons_box(self.doc)
                xp = [P for P in (inf_prim(e, box_) for e in xls) if P]
                for e in xls:
                    if e.dxftype() == "RAY":                  # capatul liniei semi-infinite
                        p_ = xline_pd(e)[0]
                        extra.append((p_[0], p_[1], "End"))
                for i_, P in enumerate(xp):
                    for Q in xp[i_ + 1:] + prims[:3000]:
                        for q in inter_prims(P, Q):
                            extra.append((q[0], q[1], "Int"))
        except Exception:
            pass
        typed = typed_snap_points(prims, extra)
        self.snap_kinds = [t for _, _, t in typed]
        self.snap_pts = np.array([(x_, y_) for x_, y_, _ in typed], dtype=float) if typed else np.zeros((0, 2))
        uniq = {}
        for cx, cy, r in circles:
            uniq.setdefault((round(cx, 4), round(cy, 4), round(r, 4)), (cx, cy, r))
        self.circles = list(uniq.values())
        arcs = [p for p in prims if p[0] == "A"]            # cercuri / arce reale (pentru proprietati la mouse)
        self.hover_arcs = arcs
        self._ha = np.array([(p[1][0], p[1][1], p[2]) for p in arcs], dtype=float) if arcs else np.zeros((0, 3))
        lines = [p for p in prims if p[0] == "L" and math.dist(p[1][:2], p[2][:2]) > 1e-9]
        self.hover_lines = lines
        self._hl = np.array([(p[1][0], p[1][1], p[2][0], p[2][1]) for p in lines], dtype=float) if lines \
            else np.zeros((0, 4))

    @staticmethod
    def _poly_geom(verts, closed, pts, circles):
        """Varfuri + arce din polilinii cu bulge (gaurile sunt adesea 2 semicercuri)."""
        from ezdxf.math import bulge_to_arc
        n = len(verts)
        for i, (x, y, b) in enumerate(verts):
            pts.append((x, y))
            if b and (i < n - 1 or closed) and n > 1:
                x2, y2, _ = verts[(i + 1) % n]
                if (x, y) == (x2, y2):
                    continue
                c, _sa, _ea, r = bulge_to_arc((x, y), (x2, y2), b)
                circles.append((c.x, c.y, r))
                pts.append((c.x, c.y))
            elif i < n - 1 or closed:
                x2, y2, _ = verts[(i + 1) % n]
                pts.append(((x + x2) / 2, (y + y2) / 2))

    def auto_text_height(self):
        ext = bbox.extents(self.doc.modelspace(), fast=True)
        if not ext.has_data:
            return
        diag = math.hypot(ext.size.x, ext.size.y)
        target = diag / 70
        h = min(TEXT_HEIGHTS, key=lambda v: abs(math.log(v / target)) if target > 0 else 0)
        self._quiet_txt_h(f"{h:g}")

    def draw_origin(self):
        """Simbolul de origine ca la masinile unelte (punct zero piesa): cerc cu doua cadrane pline,
        cruce si sagetile axelor X / Y. Marime constanta pe ecran; nu intra in DXF / PDF."""
        from matplotlib.path import Path as _P
        z, col = 1e5, "#1a1a1a"
        quads = _P.make_compound_path(_P.wedge(0, 90), _P.wedge(180, 270))
        ax = self.ax
        ax.plot([0], [0], marker="o", ms=17, mfc="white", mec=col, mew=1.4, zorder=z)
        ax.plot([0], [0], marker=quads, ms=17, mfc=col, mec=col, mew=0.6, linestyle="none", zorder=z + 1)
        ax.plot([0], [0], marker="o", ms=17, mfc="none", mec=col, mew=1.4, zorder=z + 2)
        ax.plot([0], [0], marker="+", ms=27, mew=1.1, color=col, zorder=z + 2)
        arrow = dict(arrowstyle="<|-", color="#c00000", lw=1.4, shrinkA=4, shrinkB=9, mutation_scale=11)
        for lbl, dx, dy in (("X", 46, 0), ("Y", 0, 46)):
            ax.annotate(lbl, (0, 0), xytext=(dx, dy), textcoords="offset points", color="#c00000",
                        fontsize=9, fontweight="bold", ha="left" if dx else "center",
                        va="center" if dx else "bottom", arrowprops=arrow, zorder=z + 3)
        ax.annotate("0,0", (0, 0), xytext=(8, -16), textcoords="offset points",
                    color="#c00000", fontsize=8, zorder=z + 3)

    CONS_COLOR = "#2f6fb0"                               # albastru: se deosebeste de contur (negru) si de grila

    def draw_cons(self):
        """Elementele de constructie pe ecran: linie-punct albastra; liniile infinite taiate la un dreptunghi
        foarte mare in jurul desenului (se vad la orice zoom / deplasare). Nu se schimba nimic in DXF."""
        ents = [e for e in self.doc.modelspace() if is_cons_entity(e)]
        if not ents:
            return
        box = cons_box(self.doc)
        xs, ys = [], []
        for e in ents:
            try:
                if e.dxftype() in INF_TYPES:
                    P = inf_prim(e, box)
                    prims = [P] if P else []
                else:
                    prims = ent_prims(e)
                for P in prims:
                    u, v = prim_xy(P)
                    xs += list(u) + [np.nan]
                    ys += list(v) + [np.nan]
            except Exception:
                continue
        if xs:
            self.ax.plot(xs, ys, color=self.CONS_COLOR, lw=0.9, linestyle=(0, (10, 3, 2, 3)), zorder=0.5,
                         scalex=False, scaley=False)

    def render(self, keep_view=True):
        if self.doc is not None:                         # cote cu textul intors (dupa rotire / oglindire)
            for d_ in list(self.doc.modelspace().query("DIMENSION")):
                if dim_upright(d_):
                    try:
                        d_.override().render()
                    except Exception:
                        pass
        xl, yl = self.ax.get_xlim(), self.ax.get_ylim()
        self.ax.clear()
        self._marker = self._preview = None
        if self._tc:
            self._draw_tc()
        self._sel_art = []
        self._grid_art = []
        if self.doc is None:
            self.canvas.draw_idle()
            return
        cfg = Configuration(background_policy=BackgroundPolicy.WHITE)
        try:
            show_d = self.show_dims.get()
            # elementele de constructie se deseneaza separat (draw_cons): ezdxf arata o linie infinita
            # (XLINE) doar ca un segment scurt langa punctul ei, deci practic nu se vedea
            # viteza: matplotlib calculeaza limitele fiecarei curbe adaugate (pentru autoscalare) - inutil aici,
            # vederea e fixata; limitele datelor se pun o singura data, din gabaritul desenului
            self.ax._update_patch_limits = lambda patch: None
            try:
                Frontend(RenderContext(self.doc), MatplotlibBackend(self.ax, adjust_figure=False),
                         config=cfg).draw_layout(
                    self.doc.modelspace(), finalize=True,
                    filter_func=lambda e: not is_cons_entity(e) and not is_fix_point(e)
                    and (show_d or e.dxftype() != "DIMENSION"))
            finally:
                del self.ax._update_patch_limits
            try:
                ext_ = bbox.extents(self.doc.modelspace(), fast=True)
                if ext_.has_data:
                    self.ax.update_datalim([(ext_.extmin.x, ext_.extmin.y), (ext_.extmax.x, ext_.extmax.y)])
            except Exception:
                pass
        except Exception as ex:
            messagebox.showerror("Eroare randare", str(ex))
        self.ax.set_axis_off()
        self.ax.set_aspect("equal", adjustable="datalim")
        self.ax.set_autoscale_on(False)
        self.draw_cons()
        self.draw_fixed()
        # originea 0,0 – marcata permanent pe ecran (nu intra in DXF)
        self.draw_origin()
        # cotele impuse – eticheta rosie (doar pe ecran)
        for d in self.doc.modelspace():
            if d.dxftype() == "DIMENSION" and is_locked(d) and self.show_dims.get():
                p = d.dxf.get("text_midpoint") or d.dxf.get("defpoint")
                if p is not None:
                    self.ax.annotate("IMPUSA", (p[0], p[1]), xytext=(0, 9), textcoords="offset points",
                                     ha="center", fontsize=7, fontweight="bold", color="white", zorder=1e5,
                                     bbox=dict(boxstyle="round,pad=0.15", fc="#c00000", ec="none"))
        if keep_view:
            self.ax.set_xlim(xl)
            self.ax.set_ylim(yl)
        else:
            self.fit_view(draw=False)
        if self.sel:
            self.sel = [e for e in self.sel if e.is_alive]
            self.draw_selection(draw=False)
        self._grid_connect()
        self.update_grid()
        self.canvas.draw_idle()

    def fit_view(self, draw=True):
        """Incadreaza tot desenul in fereastra – originea 0,0 ramane mereu vizibila."""
        if self.doc is None:
            return
        ext = bbox.extents(self.doc.modelspace())
        if ext.has_data:
            ext.extend([(0, 0, 0)])
        else:
            ext = bbox.BoundingBox([(-20, -20, 0), (200, 150, 0)])
        bb = self.ax.get_window_extent()
        aw, ah = max(bb.width, 1), max(bb.height, 1)
        w, h = max(ext.size.x, 1e-6) * 1.08, max(ext.size.y, 1e-6) * 1.08
        if w / h < aw / ah:
            w = h * aw / ah
        else:
            h = w * ah / aw
        cx, cy = ext.center.x, ext.center.y
        self.ax.set_xlim(cx - w / 2, cx + w / 2)
        self.ax.set_ylim(cy - h / 2, cy + h / 2)
        if draw:
            self.canvas.draw_idle()

    # ------------------------------------------------------------ mouse
    def px_tol(self, px=10):
        bb = self.ax.get_window_extent()
        xl = self.ax.get_xlim()
        return px * abs(xl[1] - xl[0]) / max(bb.width, 1)

    def snap_point(self, x, y):
        """Agatare: originea 0;0 (prioritara in preajma ei), punctele desenului (True), apoi grila ("grid")."""
        tol = self.px_tol(12)
        if self.snap.get() and math.hypot(x, y) <= tol:
            self._snap_kind = "Orig"                      # in preajma originii castiga originea
            return 0.0, 0.0, True
        if self.snap.get() and len(self.snap_pts):
            d = np.hypot(self.snap_pts[:, 0] - x, self.snap_pts[:, 1] - y)
            i = int(np.argmin(d))
            if d[i] <= tol:
                # la egalitate de distanta (puncte suprapuse) castiga tipul cel mai important
                kinds = getattr(self, "snap_kinds", [])
                near_ = np.nonzero(d <= d[i] + tol * 0.15)[0]
                if len(kinds) == len(self.snap_pts) and len(near_) > 1:
                    i = int(max(near_, key=lambda k: (SNAP_PRIO.get(kinds[k], 0), -d[k])))
                self._snap_kind = kinds[i] if i < len(kinds) else None
                return float(self.snap_pts[i, 0]), float(self.snap_pts[i, 1]), True
        if self.grid_on.get() and self._grid_s:
            s = self._grid_s
            gx, gy = round(x / s) * s, round(y / s) * s
            if math.hypot(gx - x, gy - y) <= tol:
                return round(gx, 10) + 0.0, round(gy, 10) + 0.0, "grid"
        return x, y, False

    # ------------------------------------------------------------ grila
    def grid_step(self):
        """Pasul grilei: fix (din camp) sau auto - 1, 2, 5 x 10^n, minim ~18 pixeli intre linii."""
        v = self.grid_step_var.get().strip().lower()
        if v and v != "auto":
            try:
                s = calc(v)
                if s > 0:
                    return s
            except ValueError:
                pass
        xl = self.ax.get_xlim()
        upp = abs(xl[1] - xl[0]) / max(self.ax.get_window_extent().width, 1)
        target = 18 * upp
        if target <= 0:
            return 10.0
        e = 10 ** math.floor(math.log10(target))
        for m in (1, 2, 5, 10):
            if m * e >= target - 1e-12:
                return m * e
        return 10 * e

    def update_grid(self, *_):
        """Redeseneaza grila pentru zona vizibila (doar pe ecran)."""
        from matplotlib.collections import LineCollection
        for a in self._grid_art:
            try:
                a.remove()
            except Exception:
                pass
        self._grid_art = []
        if not self.grid_on.get() or self.doc is None:
            self._grid_s = None
            if hasattr(self, "grid_lbl"):
                self.grid_lbl.configure(text="")
            self.canvas.draw_idle()
            return
        s = self.grid_step()
        self._grid_s = s
        xl, yl = sorted(self.ax.get_xlim()), sorted(self.ax.get_ylim())
        ppu = max(self.ax.get_window_extent().width, 1) / max(xl[1] - xl[0], 1e-12)    # pixeli pe mm
        i0, i1 = math.floor(xl[0] / s), math.ceil(xl[1] / s)
        j0, j1 = math.floor(yl[0] / s), math.ceil(yl[1] / s)
        k = 1                                         # pas fix prea des: se arata doar fiecare a k-a linie
        while s * k * ppu < 6 or (i1 - i0 + j1 - j0) / k > 1500:
            k *= 5 if str(k)[0] == "1" else 2
        minor, major = [], []
        for i in range(i0 - i0 % k, i1 + 1, k):
            x = i * s
            (major if i % (5 * k) == 0 else minor).append([(x, yl[0]), (x, yl[1])])
        for j in range(j0 - j0 % k, j1 + 1, k):
            y = j * s
            (major if j % (5 * k) == 0 else minor).append([(xl[0], y), (xl[1], y)])
        for segs, col, lw in ((minor, "#e4eaf1", 0.6), (major, "#c7d3e0", 0.9)):
            if segs:
                lc = LineCollection(segs, colors=col, linewidths=lw, zorder=-10)
                self.ax.add_collection(lc, autolim=False)
                self._grid_art.append(lc)
        txt = f"= {s:g} mm".replace(".", ",")
        if k > 1:
            txt += f" (linii la {s * k:g})".replace(".", ",")
        self.grid_lbl.configure(text=txt, width=max(9, len(txt)))
        self.canvas.draw_idle()

    def _grid_connect(self):
        for cid in self._grid_cids:
            try:
                self.ax.callbacks.disconnect(cid)
            except Exception:
                pass
        self._grid_cids = [self.ax.callbacks.connect("xlim_changed", self.update_grid),
                           self.ax.callbacks.connect("ylim_changed", self.update_grid)]

    def on_scroll(self, ev):
        if ev.inaxes != self.ax or ev.xdata is None:
            return
        f = 1 / 1.25 if ev.button == "up" else 1.25
        x, y = ev.xdata, ev.ydata
        xl, yl = self.ax.get_xlim(), self.ax.get_ylim()
        self.ax.set_xlim(x - (x - xl[0]) * f, x + (xl[1] - x) * f)
        self.ax.set_ylim(y - (y - yl[0]) * f, y + (yl[1] - y) * f)
        self.canvas.draw_idle()

    def on_press(self, ev):
        if self.dim_inline.visible:                   # click in alta parte: editorul cotei se inchide
            self.dim_inline.close(redraw=False)
        self._on_press(ev)
        if getattr(ev, "button", None) == 1 and self.di.kind not in (None, "gen"):
            self.di.reset()                       # punct pus cu click: campurile fixate se elibereaza
        else:
            self.di.sync()

    def _on_press(self, ev):
        if ev.inaxes != self.ax or self.doc is None:
            return
        if ev.button == 2:      # pan cu rotita apasata
            self._pan = (ev.x, ev.y, self.ax.get_xlim(), self.ax.get_ylim())
            return
        if self.toolbar.mode:   # zoom/pan din bara matplotlib activ
            return
        if ev.button == 1 and self._tc:
            cx_, cy_ = self._cursor
            self.after_idle(lambda: self._consume_tc(cx_, cy_))
        m = self.mode.get()
        if ev.button == 3:
            if not m and ev.xdata is not None and self.hole_table_at(ev.xdata, ev.ydata):
                return                                                # click dreapta pe tabelul de gauri = editare
            if not m and ev.xdata is not None and not self.sel:      # click dreapta pe un contur = il selecteaza
                if self.pick_entity(ev.xdata, ev.ydata, types=GEOM_TYPES, filt=is_profile_entity) is not None:
                    self.select_click(ev.xdata, ev.ydata)
            if not m and self.sel:                                    # meniul cu proprietatile profilului
                ge = getattr(ev, "guiEvent", None)
                xr = getattr(ge, "x_root", None) if ge is not None else None
                if xr is None:
                    xr = self.canvas.get_tk_widget().winfo_rootx() + ev.x
                    yr = self.canvas.get_tk_widget().winfo_rooty() + self.canvas.get_tk_widget().winfo_height() - ev.y
                else:
                    yr = ge.y_root
                self.props_menu(xr, yr)
                return
            if m == "pline":
                self.finish_pline()
            elif m in SEL_TOOLS and self.xphase == "select":
                self.finish_selection()
            else:
                self.cancel_pick()
            return
        tp = getattr(self, "thread_place", None)
        if tp and ev.button == 1 and ev.xdata is not None:
            if not tp["dlg"].winfo_exists():
                self.thread_place = None
            elif tp["kind"] == "click":
                x, y, _ = self.snap_point(ev.xdata, ev.ydata)
                tp["dlg"].place_points([(x, y)])
                return
            else:
                self._jbox = (ev.xdata, ev.ydata, ev.x, ev.y)
                return
        if ev.button == 1 and self.pick_origin_cb and ev.xdata is not None:
            x, y, _ = self.snap_point(ev.xdata, ev.ydata)
            cb, self.pick_origin_cb = self.pick_origin_cb, None
            self.set_status(f"Punct ales: X={x:.6f}  Y={y:.6f}")
            cb(x, y)
            return
        md = getattr(self, "mill_dialog", None)
        if ev.button == 1 and ev.xdata is not None and md is not None:
            h = md.rect_hit(ev.x, ev.y)                       # marginea semifabricatului (Frezare) = tragere
            if h:
                self._rdrag = (md, h)
                if h["t"] != "blank":
                    self.set_status(f"Zona {h['t'] + 1}: " + ("trageti ca s-o mutati" if h["move"] else
                                                              "trageti marginea / coltul"))
                return
        if ev.button == 1 and ev.xdata is not None and m in ("join", "erase"):
            self._jbox = (ev.xdata, ev.ydata, ev.x, ev.y)     # click sau inceputul ferestrei de selectie
            return
        if ev.button == 1 and ev.xdata is not None and m == "wincopy":
            if self.wc is None:
                self._jbox = (ev.xdata, ev.ydata, ev.x, ev.y)     # fereastra obiectelor de copiat
            else:
                x, y, _ = self.snap_point(ev.xdata, ev.ydata)
                self.wincopy_click(x, y)
            return
        if ev.button == 1 and ev.xdata is not None and getattr(self, "_tdrag", None):
            td = self._tdrag
            if td["carry"]:                                   # tabelul "lipit" de mouse: click = aici
                self.table_drop(ev.xdata, ev.ydata)
            return
        if ev.button == 1 and ev.xdata is not None and not m and not ev.dblclick:
            if self.table_pick(ev.xdata, ev.ydata, ev.x, ev.y):
                return
            self.select_click(ev.xdata, ev.ydata, single=(ev.key in ("control", "ctrl")))
            return
        if ev.button == 1 and ev.xdata is not None and m == "dimedit":
            sd_ = getattr(self, "_sd", None)
            if sd_ is not None and sd_["carry"]:              # al doilea click = valoarea de acum
                self.stretch_finish(sd_["cur"])
                return
            hit_ = self.dim_end_at(ev.xdata, ev.ydata)
            if hit_:                                          # capatul unei cote liniare: intindere cu mouse-ul
                self.stretch_start(hit_[0], hit_[1], ev)
                return
        if ev.button == 1 and ev.xdata is not None and m == "fixpt":
            self.fix_click(ev.xdata, ev.ydata)
            return
        if ev.button == 1 and ev.xdata is not None and (m == "dimedit" or (not m and ev.dblclick)):
            d = self.pick_entity(ev.xdata, ev.ydata, types=("DIMENSION",), px=12)
            if d is not None:
                self.dim_inline.open(d)
            elif m == "dimedit":
                self.set_status("Editare cota: click pe o cota (pe text sau pe linia de cota)")
            return
        if ev.button != 1 or not m or ev.xdata is None:
            return
        if m in ("diam", "rad"):
            self.pick_circle(ev.xdata, ev.ydata, m)
            return
        if m == "angle":
            self.angle_click(ev.xdata, ev.ydata)
            return
        if m == "erase":
            self.erase_at(ev.xdata, ev.ydata)
            return
        if m == "trim":
            self.trim_at(ev.xdata, ev.ydata)
            return
        if m == "brk":
            self.brk_click(ev.xdata, ev.ydata)
            return
        if m == "sepjoin":
            self.sepjoin_click(ev.xdata, ev.ydata)
            return
        if m == "offset":
            self.offset_click(ev.xdata, ev.ydata)
            return
        if m == "tangent":
            self.tangent_click(ev.xdata, ev.ydata)
            return
        if m in ("circ2t", "circ3t"):
            self.tcircle_click(ev.xdata, ev.ydata)
            return
        if m == "bisect":
            self.bisect_click(ev.xdata, ev.ydata)
            return
        if m == "consprof":
            self.consprof_click(ev.xdata, ev.ydata)
            return
        if m == "coinc":
            self.coinc_click(ev.xdata, ev.ydata)
            return
        if m == "gridcopy":
            self.grid_click(ev.xdata, ev.ydata)
            return
        if m == "paral":
            self.paral_click(ev.xdata, ev.ydata)
            return
        if m == "perp":
            self.perp_click(ev.xdata, ev.ydata)
            return
        if m in ("extend", "extend2"):
            self.extend_click(ev.xdata, ev.ydata)
            return
        if m == "pocket":
            self.pocket_click(ev.xdata, ev.ydata)
            return
        if m == "troc":
            self.troc_click(ev.xdata, ev.ydata)
            return
        if m == "fillet":
            self.fillet_click(ev.xdata, ev.ydata)
            return
        if m == "chamfer":
            self.corner_click(m, ev.xdata, ev.ydata)
            return
        if m in SEL_TOOLS:
            if self.xphase == "select":
                self.toggle_select(ev.xdata, ev.ydata)
            elif self.xphase in ("p1", "p2", "center"):
                if m == "mirror" and self.xphase == "p1":
                    L = self.mirror_axis_line(ev.xdata, ev.ydata)
                    if L:                       # click pe o linie: ea este axa, fara al doilea punct
                        self.ask_mirror(*L)
                        return
                x, y, _ = self.snap_point(ev.xdata, ev.ydata)
                if self.ortho.get() and self.xphase == "p2" and self.picks:
                    lx, ly = self.picks[-1]
                    x, y = (x, ly) if abs(x - lx) >= abs(y - ly) else (lx, y)
                self.xform_point(x, y)
            return
        x, y, snapped = self.cursor_point(m, ev.xdata, ev.ydata)
        x, y = self.di.apply(x, y)                 # valorile fixate in caseta (lungime, unghi, raza...)
        if m in DIM_LINEAR and not self.picks and (snapped is not True or getattr(self, "_snap_kind", None) == "Mid") \
                and self.dim_on_segment(ev.xdata, ev.ydata):
            return
        self.add_point(m, x, y)

    def dim_on_segment(self, x, y):
        """Cota liniara cu click pe o latura dreapta (nu pe un punct): capetele laturii se iau automat,
        ramane doar click-ul pentru pozitia liniei de cota."""
        try:
            r = self._seg_pick(x, y)
        except Exception:
            return False
        if not isinstance(r, tuple):
            return False
        e, k, _ = r
        P = ent_prims(e)[k]
        a, b = (P[1][0], P[1][1]), (P[2][0], P[2][1])
        if math.dist(a, b) < 1e-9:
            return False
        self.picks = [a, b]
        self.set_status(f"Latura {math.dist(a, b):.6g} aleasa (capetele ei). "
                        "Click pentru pozitia liniei de cota (Esc = renunta)")
        return True

    # ------------------------------------------------------------ selectie
    def toggle_select(self, x, y):
        e = self.pick_entity(x, y)
        if e is None:
            self.set_status(f"Nimic aici. Selectate: {len(self.sel)}. Enter / click dreapta = gata")
            return
        if e in self.sel:
            self.sel.remove(e)
        else:
            self.sel.append(e)
        self.draw_selection()
        self.set_status(f"Selectate: {len(self.sel)} obiecte. Click = adauga/scoate, T = toate, "
                        f"Enter / click dreapta = gata")

    def select_all_entities(self):
        self.sel = [e for e in self.doc.modelspace()]
        self.draw_selection()

    def clear_selection(self):
        self.sel = []
        self.draw_selection()

    def draw_selection(self, draw=True):
        for a in self._sel_art:
            try:
                a.remove()
            except Exception:
                pass
        self._sel_art = []
        xl_, yl_ = self.ax.get_xlim(), self.ax.get_ylim()
        for e in self.sel:
            try:
                prims = ent_prims(e)
                if e.dxftype() in INF_TYPES:
                    P_ = inf_prim(e, (xl_[0], yl_[0], xl_[1], yl_[1]))
                    prims = [P_] if P_ else []
                if prims:
                    for P in prims:
                        xs, ys = prim_xy(P)
                        self._sel_art += self.ax.plot(xs, ys, color="#ff7a00", lw=2.6, alpha=0.8, zorder=1e5)
                else:
                    bb = bbox.extents([e])
                    if bb.has_data:
                        x0, y0, x1, y1 = bb.extmin.x, bb.extmin.y, bb.extmax.x, bb.extmax.y
                        self._sel_art += self.ax.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], "--",
                                                      color="#ff7a00", lw=1.5, zorder=1e5)
            except Exception:
                continue
        if draw:
            self.canvas.draw_idle()

    def finish_selection(self):
        m = self.mode.get()
        if not self.sel:
            self.set_status("Nu e nimic selectat. " + MODE_HINT[m])
            return
        self.picks = []
        if m == "mirror":
            self.xphase = "p1"
            self.set_status(f"Oglindire ({len(self.sel)} obiecte): click pe o LINIE = axa de simetrie, "
                            "sau primul punct al axei (click pe un punct / X;Y)")
        elif m == "move":
            self.xphase = "dialog"
            self.set_status(f"{len(self.sel)} obiecte selectate: completati fereastra de translatie")
            self.trans_dialog = TransDialog(self)
        else:
            self.xphase = "dialog"
            self.set_status(f"{len(self.sel)} obiecte selectate: completati fereastra de rotire")
            self.rot_dialog = RotDialog(self, m)

    def xform_point(self, x, y):
        m = self.mode.get()
        if m == "mirror":
            if self.xphase == "p1":
                self.picks = [(x, y)]
                self.xphase = "p2"
                self.set_status("Oglindire: al doilea punct al axei (Orto F8 pentru axa orizontala/verticala)")
                return
            A = self.picks[0]
            if math.dist(A, (x, y)) < 1e-12:
                self.set_status("Axa are lungime zero – dati alt punct")
                return
            self.ask_mirror(A, (x, y))
        elif m == "rotcopy" and self.xphase == "center":
            self.xcenter = (x, y)
            self.xphase = "angle"
            self.picks = []
            self.set_status(f"Centru ({x:.6f}; {y:.6f}). Tastati unghi;numar copii + Enter "
                            "(ex. 30;5  sau  360/8;7;  0 copii = doar rotire)")
            self.di.focus()

    def _finish_xform(self, removed, added, msg):
        msp = self.doc.modelspace()
        for e in removed:
            msp.unlink_entity(e)
        self.added_dims.append(("replace", removed, added))
        self.modified = True
        self.sel, self.picks, self.xphase = [], [], "select"
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()
        self.set_status(msg + "  (Ctrl+Z = anuleaza).  " + MODE_HINT[self.mode.get()])

    def do_mirror(self, A, B, keep):
        msp = self.doc.modelspace()
        added, bad = [], 0
        for e in self.sel:
            try:
                added += mirror_entity(msp, e, A, B)
            except Exception:
                bad += 1
        removed = [] if keep else [e for e in self.sel]
        msg = f"Oglindite {len(self.sel) - bad} obiecte" + (f", {bad} nu s-au putut oglindi" if bad else "")
        self._finish_xform(removed, added, msg)

    def mirror_axis_line(self, x, y):
        """Linia (sau latura dreapta) atinsa la click, folosita ca axa de oglindire; None daca click-ul
        e pe un punct caracteristic (capat, intersectie, centru, cadran) sau nu e pe o linie."""
        sx, sy, snapped = self.snap_point(x, y)
        if snapped is True and getattr(self, "_snap_kind", None) in ("End", "Int", "Cen", "Qua", "Nod", "Orig"):
            return None
        return self.pick_line_prim(x, y, px=8)

    def ask_mirror(self, A, B):
        keep = messagebox.askyesno("Oglindire", "Pastrez obiectele originale?\n\n"
                                   "Da = copie in oglinda\nNu = obiectele se muta in oglinda")
        self.do_mirror(A, B, keep)

    def do_translate(self, dx, dy, n):
        """n = 0: mutare; n >= 1: n copii la k*(dx, dy), originalele raman."""
        from ezdxf.math import Matrix44
        msp = self.doc.modelspace()
        added, bad = [], 0
        for k in range(1, max(n, 1) + 1):
            mtx = Matrix44.translate(k * dx, k * dy, 0)
            for e in self.sel:
                try:
                    c = e.copy()
                    msp.add_entity(c)
                    c.transform(mtx)
                    clean_entity(c)
                    added.append(c)
                except Exception:
                    bad += 1
        removed = [e for e in self.sel] if n == 0 else []
        what = (f"mutate cu {dx:g}; {dy:g}" if n == 0 else f"copiate de {n} ori la pas {dx:g}; {dy:g}")
        self._finish_xform(removed, added, f"{len(self.sel)} obiecte {what}"
                           + (f" ({bad} nu s-au putut copia)" if bad else ""))

    def do_rotcopy(self, angle, count):
        self.do_rotate(self.xcenter, angle, max(count, 1), {0} if count == 0 else set())

    def do_rotate(self, center, angle, count, skip=()):
        """Pozitiile 1..count la angle*i in jurul centrului; cele din skip nu apar (0 = originalul)."""
        from ezdxf.math import Matrix44
        msp = self.doc.modelspace()
        cx, cy = center
        added, bad = [], 0
        steps = [i for i in range(1, count + 1) if i not in skip]
        for i in steps:
            m = Matrix44.chain(Matrix44.translate(-cx, -cy, 0), Matrix44.z_rotate(math.radians(angle * i)),
                               Matrix44.translate(cx, cy, 0))
            for e in self.sel:
                try:
                    c = e.copy()
                    msp.add_entity(c)
                    c.transform(m)
                    clean_entity(c)
                    added.append(c)
                except Exception:
                    bad += 1
        removed = [e for e in self.sel] if 0 in skip else []
        om = sorted(k for k in skip if k)
        if 0 in skip and count == 1:
            what = f"rotite cu {angle:g}° in jurul ({cx:g}; {cy:g})"
        else:
            what = (f"{len(steps)} copii la cate {angle:g}° in jurul ({cx:g}; {cy:g})"
                    + (f", omise pozitiile {fmt_positions(om)}" if om else "")
                    + (", originalul mutat" if 0 in skip else ""))
        self._finish_xform(removed, added, f"{len(self.sel)} obiecte {what}"
                           + (f" ({bad} nu s-au putut copia)" if bad else ""))

    # ------------------------------------------------------------ fillet / chamfer
    def _seg_pick(self, x, y):
        e = self.pick_entity(x, y, types=("LINE", "LWPOLYLINE", "POLYLINE"))
        if e is None:
            return None
        prims = ent_prims(e)
        k = min(range(len(prims)), key=lambda i: prim_dist(prims[i], (x, y)))
        return (e, k, (x, y)) if prims[k][0] == "L" else "arc"

    # ---- racordare la colt: click pe colt + raza
    def _corner_prims(self, cached=False):
        msp = self.doc.modelspace()
        key = len(msp)
        if cached and getattr(self, "_cp_cache", None) and self._cp_cache[0] == key:
            return self._cp_cache[1]
        items = []
        for e in msp:
            if e.dxftype() not in ("LINE", "ARC", "LWPOLYLINE", "POLYLINE") or not is_profile_entity(e):
                continue
            try:
                prims = ent_prims(e)
            except Exception:
                continue
            items.append((e, prims))
        self._cp_cache = (key, items)
        return items

    def find_corner(self, x, y, cached=False):
        """Coltul cel mai apropiat de click: capete comune sau intersectia a doua elemente."""
        tol = self.px_tol(14)
        near = []
        for e, prims in self._corner_prims(cached):
            for k, P in enumerate(prims):
                if prim_dist(P, (x, y)) <= tol:
                    near.append((e, prims, k, P))
        if len(near) < 2:
            return None
        cands = []
        for i, (_, _, _, P) in enumerate(near):
            if P[0] == "L":
                cands += [P[1], P[2]]
            elif not P[5]:
                cands += [_pt_at(P, P[3]), _pt_at(P, P[4])]
            for j in range(i + 1, len(near)):
                try:
                    cands += inter_prims(P, near[j][3])
                except Exception:
                    pass
        best = None
        for V in cands:
            d = math.dist(V, (x, y))
            if d > tol or (best is not None and d >= best[0]):
                continue
            through = [it for it in near if prim_dist(it[3], V) < 1e-6]
            if len(through) >= 2:
                best = (d, V, through)
        if best is None:
            return None
        _, V, through = best
        V = (float(V[0]), float(V[1]))
        w = (x - V[0], y - V[1])
        cr = lambda a, b: a[0] * b[1] - a[1] * b[0]
        pairs = []
        for i in range(len(through)):
            for j in range(i + 1, len(through)):
                for B1 in prim_branches(through[i][3], V):
                    for B2 in prim_branches(through[j][3], V):
                        u1, u2 = B1[2], B2[2]
                        c12 = cr(u1, u2)
                        if abs(c12) < 1e-9:
                            continue
                        inside = math.hypot(*w) < 1e-12 or (cr(u1, w) * c12 > 0 and cr(w, u2) * c12 > 0)
                        ang = math.acos(max(-1.0, min(1.0, u1[0] * u2[0] + u1[1] * u2[1])))
                        pairs.append((not inside, ang, through[i], B1, through[j], B2))
        if not pairs:
            self._corner_why = "aici elementele sunt tangente sau in prelungire – nu este un colt de rotunjit"
            return None
        pairs.sort(key=lambda p: (p[0], p[1]))
        _, _, it1, B1, it2, B2 = pairs[0]
        return {"V": V, "a": (it1, B1), "b": (it2, B2)}

    def fillet_result(self, corner, r):
        return fillet_branches(corner["a"][1], corner["b"][1], corner["V"], r)

    def fillet_click(self, x, y):
        self._corner_why = None
        c = self.find_corner(x, y)
        if c is None:
            self.fcorner = None
            self.set_status("Racordare: " + (self._corner_why or
                            "niciun colt aici – click chiar langa varful coltului "
                            "(capatul comun sau intersectia a doua linii/arce)"))
            return
        self.fcorner = c
        self.cmd.set(f"{self.fillet_r:.10g}".replace(".", ",") if self.fillet_r is not None else "")
        self.di.focus()
        self.cmd_entry.select_range(0, "end")
        self.cmd_entry.icursor("end")
        self.set_status(f"Racordare la coltul X={c['V'][0]:.4f} Y={c['V'][1]:.4f}: tastati raza + Enter"
                        + (f" (Enter = R{self.fillet_r:g})" if self.fillet_r is not None else "")
                        + ".  Esc = renunta")
        self.update_preview()

    def apply_fillet(self, r):
        c, self.fcorner = self.fcorner, None
        res = self.fillet_result(c, r)
        if isinstance(res, str):
            self.set_status(f"Racordare imposibila: {res}")
            self.update_preview()
            return
        n1, n2, arc = res
        (e1, prims1, k1, P1), B1 = c["a"]
        (e2, prims2, k2, P2), B2 = c["b"]
        if arc is None and len(prim_branches(P1, c["V"])) == 1 and len(prim_branches(P2, c["V"])) == 1:
            self.set_status("Raza 0: coltul este deja ascutit")
            return
        groups = {}
        for e, prims in ((e1, prims1), (e2, prims2)):
            groups.setdefault(id(e), [e, list(prims)])
        groups[id(e1)][1][k1] = n1
        groups[id(e2)][1][k2] = n2
        if arc is not None and e1 is e2:                 # arcul intra in aceeasi polilinie
            lst = groups[id(e1)][1]
            pos = None
            try:                                         # varful j al poliliniei = inceputul segmentului j
                lw = e1.dxftype() == "LWPOLYLINE"
                verts = [(p[0], p[1]) for p in (e1.get_points("xy") if lw else e1.points())]
                closed = e1.closed if lw else e1.is_closed
                if len(prims1) == (len(verts) if closed else len(verts) - 1):
                    for j, p in enumerate(verts):
                        if math.dist(p, c["V"]) < 1e-6:
                            pos = j
            except Exception:
                pos = None
            if pos is None:
                pos = max(k1, k2) if abs(k1 - k2) == 1 else len(lst)
            lst.insert(pos if pos > 0 else len(lst), arc)
        removed, added = [], []
        for e, lst in groups.values():
            removed.append(e)
            at = ent_attribs(e)
            if e.dxftype() in ("LWPOLYLINE", "POLYLINE"):
                added += chain_items(prims_to_chains(lst), e.dxftype(), at)
            else:
                added += [(P, at) for P in lst if P is not None]
        if arc is not None and e1 is not e2:
            added.append((arc, ent_attribs(e1)))
        msg = f"Racordare R{r:g} facuta" if r > 0 else "Colt ascutit (R0) facut"
        self.replace_entities(removed, added, msg + ". Ctrl+Z = anuleaza.  Click pe urmatorul colt.")
        self._cp_cache = None

    def _fillet_live(self, *a):
        if self.mode.get() == "fillet" and getattr(self, "fcorner", None) and self.doc is not None:
            self.set_status(self.status.cget("text").split("   |")[0])
            self.update_preview()

    def corner_click(self, m, x, y):
        if m == "fillet" and self.fillet_r is None:
            self.set_status("Fillet: tastati intai raza (ex. 5) si apasati Enter")
            self.di.focus()
            return
        if m == "chamfer" and self.chamfer_d is None:
            self.set_status("Chamfer: tastati intai distanta (ex. 5 sau 5;3) si apasati Enter")
            self.di.focus()
            return
        r = self._seg_pick(x, y)
        if r is None or r == "arc":
            self.set_status("Click pe o linie (sau pe un segment drept al unei polilinii)")
            return
        self.picks.append(r)
        if len(self.picks) < 2:
            self.set_status(f"{'Fillet' if m == 'fillet' else 'Chamfer'}: click pe a doua linie")
            return
        (e1, k1, c1), (e2, k2, c2) = self.picks
        self.picks = []
        if e1 is e2 and k1 == k2:
            self.set_status("Ati ales aceeasi linie de doua ori")
            return
        groups = {}
        for e in (e1, e2):
            groups.setdefault(id(e), (e, list(ent_prims(e))))
        L1, L2 = groups[id(e1)][1][k1], groups[id(e2)][1][k2]
        if m == "fillet":
            res = corner_geom(L1, L2, c1, c2, "fillet", self.fillet_r)
        else:
            res = corner_geom(L1, L2, c1, c2, "chamfer", *self.chamfer_d)
        if isinstance(res, str):
            self.set_status(f"{m.capitalize()} imposibil: {res}")
            return
        n1, n2, extra = res
        groups[id(e1)][1][k1] = n1
        groups[id(e2)][1][k2] = n2
        removed = [g[0] for g in groups.values()]
        added = [(P, ent_attribs(g[0])) for g in groups.values() for P in g[1] if P is not None]
        if extra:
            added.append((extra, ent_attribs(e1)))
        if m == "fillet":
            msg = f"Fillet R{self.fillet_r:g} facut" if self.fillet_r > 0 else "Colt inchis (R0)"
        else:
            msg = f"Chamfer {self.chamfer_d[0]:g} × {self.chamfer_d[1]:g} facut"
        if any(g[0].dxftype() != "LINE" for g in groups.values()):
            msg += " (polilinia a fost descompusa in linii/arce)"
        self.replace_entities(removed, added, msg + ". Ctrl+Z = anuleaza. " + MODE_HINT[m])

    # ------------------------------------------------------------ editare
    def pick_entity(self, x, y, types=None, px=10, filt=None):
        """Obiectul cel mai apropiat de (x, y) in modelspace."""
        best, bd = None, self.px_tol(px)
        for e in self.doc.modelspace():
            t = e.dxftype()
            if types and t not in types:
                continue
            if filt and not filt(e):
                continue
            try:
                prims = ent_prims(e)
                if t in INF_TYPES:
                    d = xline_dist(e, (x, y))
                elif prims:
                    d = min(prim_dist(P, (x, y)) for P in prims)
                else:
                    bb = bbox.extents([e])
                    if not bb.has_data:
                        continue
                    d = math.hypot(max(bb.extmin.x - x, 0, x - bb.extmax.x),
                                   max(bb.extmin.y - y, 0, y - bb.extmax.y))
            except Exception:
                continue
            if d <= bd:
                best, bd = e, d
        return best

    def _create_item(self, P, a):
        """Primitiva ('L'/'A'), ('POLY', tip, puncte xyb, inchis) sau ('XL'/'RAY', punct, directie)
        -> entitate noua in modelspace."""
        return create_item(self.doc, P, a)

    def _rebuild(self, e, prims):
        """Entitati noi pentru e cu primitivele modificate (poliliniile raman polilinii)."""
        at = ent_attribs(e)
        if e.dxftype() in ("LWPOLYLINE", "POLYLINE"):
            items = chain_items(prims_to_chains(prims), e.dxftype(), at)
        else:
            items = [(P, at) for P in prims if P is not None]
        return [self._create_item(P, a) for P, a in items]

    def _profile_items(self, skip=()):
        skip = {id(e) for e in skip}
        out = []
        for e in self.doc.modelspace():
            if id(e) in skip or e.dxftype() not in ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE") \
                    or not is_profile_entity(e):
                continue
            try:
                out.append((e, list(ent_prims(e))))
            except Exception:
                pass
        return out

    def _enforce_tangents(self, links, pred, predc, newr, removed, added):
        """Constrangeri de tangenta: dupa o editare, fiecare linie care era tangenta la un cerc/arc
        se recalculeaza tangenta (aceeasi parte), arcele isi muta capetele in noile puncte de tangenta,
        iar cotele legate de punctele de tangenta le urmeaza. Returneaza numarul de tangente refacute."""
        if not links:
            return 0
        msp = self.doc.modelspace()
        items = self._profile_items(skip=removed)
        lists = {id(e): [e, p] for e, p in items}
        near = lambda p, q: math.dist(p, q) < 1e-6
        R = lambda p: (round(p[0], 10) + 0.0, round(p[1], 10) + 0.0)
        moved, changed, n = {}, set(), 0
        for A, B, ta, tb in links:
            pa, pb = pred(A), pred(B)
            found = None
            for ie, (e, lst) in lists.items():
                for k, P in enumerate(lst):
                    if P is not None and P[0] == "L" and ((near(P[1], pa) and near(P[2], pb)) or
                                                          (near(P[1], pb) and near(P[2], pa))):
                        found = (ie, k, P)
                        break
                if found:
                    break
            if not found:
                continue
            circ = lambda t: (predc(t[0]), newr(t[0]), t[1])
            if ta and tb:
                (c1, r1, s1), (c2, r2, s2) = circ(ta), circ(tb)
                res = tangent_cc(c1, r1, s1, c2, r2, s2, pa, pb)
            elif ta:
                c1, r1, s1 = circ(ta)
                T = tangent_pc(pb, c1, r1, s1, True, pa)
                res = (T, pb) if T else None
            else:
                c2, r2, s2 = circ(tb)
                T = tangent_pc(pa, c2, r2, s2, False, pb)
                res = (pa, T) if T else None
            if not res:
                cs = [f"R{newr(t[0]):g} in X={predc(t[0])[0]:.3f} Y={predc(t[0])[1]:.3f}".replace(".", ",")
                      for t in (ta, tb) if t]
                raise ValueError("tangenta nu mai poate fi pastrata (" + " si ".join(cs) + "): cercurile s-ar "
                                 "suprapune sau punctul ar ajunge in cerc. Alegeti o valoare mai mica / alta "
                                 "parte, sau la 'Raza noua' optiunea racordare.")
            if near(res[0], pa) and near(res[1], pb):
                continue
            T1, T2 = R(res[0]), R(res[1])
            ie, k, P = found
            lists[ie][1][k] = ("L", T1, T2) if near(P[1], pa) else ("L", T2, T1)
            changed.add(ie)
            n += 1
            for old, new, tt in ((pa, T1, ta), (pb, T2, tb)):
                if near(old, new):
                    continue
                moved[_nkey(old)] = new
                if tt is None:
                    continue
                cq, rq = predc(tt[0]), newr(tt[0])
                for je, (e2, lst) in lists.items():
                    for j, Q in enumerate(lst):
                        if Q is None or Q[0] != "A" or Q[5] or not near(Q[1], cq) or abs(Q[2] - rq) > 1e-6:
                            continue
                        aN = _RN(_ang(Q[1], new))
                        if near(_pt_at(Q, Q[3]), old):
                            lst[j] = ("A", Q[1], Q[2], aN, Q[4], False)
                            changed.add(je)
                        elif near(_pt_at(Q, Q[4]), old):
                            lst[j] = ("A", Q[1], Q[2], Q[3], aN, False)
                            changed.add(je)
        added_ids = {id(x) for x in added}
        for ie in changed:
            e, lst = lists[ie]
            new_ents = self._rebuild(e, lst)
            if id(e) in added_ids:
                added.remove(e)
                msp.delete_entity(e)
            else:
                removed.append(e)
            added.extend(new_ents)
        rem = {id(x) for x in removed}
        added_ids = {id(x) for x in added}
        for d in list(msp):                              # cotele legate de punctele de tangenta
            if d.dxftype() != "DIMENSION" or id(d) in rem:
                continue
            hits = [a for a in DIM_PTS if d.dxf.hasattr(a) and _nkey(d.dxf.get(a)) in moved]
            if not hits:
                continue
            tgt = d
            if id(d) not in added_ids:
                tgt = d.copy()
                msp.add_entity(tgt)
                removed.append(d)
                added.append(tgt)
            for a in hits:
                q = moved[_nkey(d.dxf.get(a))]
                tgt.dxf.set(a, (q[0], q[1], 0.0))
        return n

    def _tangents_or_rollback(self, links, pred, predc, newr, removed, added):
        """Ca _enforce_tangents; daca o tangenta nu se poate pastra, editarea se anuleaza complet."""
        try:
            return self._enforce_tangents(links, pred, predc, newr, removed, added)
        except ValueError:
            msp = self.doc.modelspace()
            for e in added:                      # entitatile noi dispar; cele vechi nu au fost inca scoase
                try:
                    msp.delete_entity(e)
                except Exception:
                    pass
            removed.clear()
            added.clear()
            raise

    def center_anchored(self, c, r0, tol):
        """Centrul unui arc e 'fix' daca are un cerc/arc concentric sau o cota legata de el."""
        for e in self.doc.modelspace():
            t = e.dxftype()
            try:
                if t in ("CIRCLE", "ARC", "LWPOLYLINE", "POLYLINE"):
                    if any(P[0] == "A" and math.dist(P[1], c) <= tol and abs(P[2] - r0) > tol for P in ent_prims(e)):
                        return True
                elif t == "DIMENSION":
                    g = dim_geom(e)
                    if g["linear"] and (math.dist(g["p1"], c) <= tol or math.dist(g["p2"], c) <= tol):
                        return True
                    if g.get("angular") and g["vertex"] and math.dist(g["vertex"], c) <= tol:
                        return True
                elif t == "POINT" and math.dist((e.dxf.location.x, e.dxf.location.y), c) <= tol:
                    return True
            except Exception:
                pass
        return False

    def replace_entities(self, removed, added_prims_with_attr, msg=""):
        """Operatie anulabila: scoate `removed`, adauga primitive noi."""
        msp = self.doc.modelspace()
        added = [self._create_item(P, a) for P, a in added_prims_with_attr]
        for e in removed:
            msp.unlink_entity(e)
        self.added_dims.append(("replace", removed, added))
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()
        if msg:
            self.set_status(msg)
        return added

    def _cutters(self, exclude):
        cut = []
        for e in disassemble.recursive_decompose(self.doc.modelspace()):
            if e is exclude or e.dxf.get("layer", "0").upper() == AXES_LAYER:
                continue
            try:
                cut += ent_prims(e)
            except Exception:
                pass
        # liniile infinite / semi-infinite de constructie taie si ele (taiate la un dreptunghi foarte mare)
        box = cons_box(self.doc)
        for e in self.doc.modelspace():
            if e is not exclude and e.dxftype() in INF_TYPES:
                try:
                    P = inf_prim(e, box)
                except Exception:
                    P = None
                if P:
                    cut.append(P)
        return cut

    def trim_inf(self, e, x, y):
        """Trim pe o linie infinita (XLINE) sau semi-infinita (RAY): portiunea pe care s-a dat click dispare;
        ce ramane: segment (LINE), linie semi-infinita (RAY) sau nimic. Totul ramane pe stratul ei."""
        box = cons_box(self.doc, [(x, y)])
        P = inf_prim(e, box)
        if P is None:
            return
        res = trim_prim(P, self._cutters(e), (x, y))
        if res is None:
            self.replace_entities([e], [], "Trim: linia nu era taiata de nimic – a fost eliminata intreaga. "
                                           "Ctrl+Z = anuleaza")
            return
        attr = ent_attribs(e)
        tol = 1e-6 * max(1.0, *(abs(c) for c in box))
        far = [P[2]] if e.dxftype() == "RAY" else [P[1], P[2]]  # capetele "de la infinit"
        new = []
        for Q in res:
            a, b = Q[1], Q[2]
            ia = any(math.dist(a, f) <= tol for f in far)
            ib = any(math.dist(b, f) <= tol for f in far)
            d = (b[0] - a[0], b[1] - a[1])
            L = math.hypot(*d) or 1.0
            if ia and ib:
                new.append((("XL", a, (d[0] / L, d[1] / L)), attr))
            elif ib:
                new.append((("RAY", a, (d[0] / L, d[1] / L)), attr))
            elif ia:
                new.append((("RAY", b, (-d[0] / L, -d[1] / L)), attr))
            else:
                new.append((("L", a, b), attr))
        self.replace_entities([e], new, "Trim facut pe linia de constructie. Ctrl+Z = anuleaza")

    def trim_at(self, x, y):
        e = self.pick_entity(x, y, types=("LINE", "CIRCLE", "ARC", "LWPOLYLINE", "POLYLINE") + INF_TYPES)
        if e is None:
            self.set_status("Trim: niciun obiect aici – click pe portiunea de taiat")
            return
        if e.dxftype() in INF_TYPES:
            self.trim_inf(e, x, y)
            return
        attr = ent_attribs(e)
        prims = ent_prims(e)
        cutters = self._cutters(e)
        # obiectul ales (pentru polilinii: segmentul ales); celelalte segmente sunt si ele taietoare
        k = min(range(len(prims)), key=lambda i: prim_dist(prims[i], (x, y)))
        others = prims[:k] + prims[k + 1:]
        res = trim_prim(prims[k], cutters + others, (x, y))
        whole = res is None
        if whole:
            T = prims[k]
            if T[0] == "A" and T[5] and any(inter_prims(T, c) for c in cutters):
                self.set_status("Trim: cercul e taiat intr-un singur punct – mai trebuie o taietura")
                return
            res = []                                # netaiat de nimic -> elementul / latura dispare intreg
        if e.dxftype() in ("LWPOLYLINE", "POLYLINE") and len(prims) > 1:
            # polilinia ramane polilinie (deschisa acolo unde s-a taiat); ordinea segmentelor se pastreaza
            new = chain_items(prims_to_chains(prims[:k] + list(res) + prims[k + 1:]), e.dxftype(), attr)
        else:
            new = [(P, attr) for P in others + list(res)]
        what = ("latura poliliniei nu era taiata de nimic – a fost eliminata intreaga" if len(prims) > 1 else
                "elementul nu era taiat de nimic – a fost eliminat intreg")
        self.replace_entities([e], new, (f"Trim: {what}" if whole else "Trim facut")
                              + ". Ctrl+Z = anuleaza")

    # ---- separare profil: profilul ales se intrerupe intr-un punct sau la intersectiile cu o linie / alt profil
    BRK_TYPES = ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE")

    def dimedit_menu(self, w):
        """Meniul sagetii ▾ de langa Editeaza cota: editare / intindere sau puncte fixe."""
        mnu = tk.Menu(self, tearoff=0)
        mnu.add_command(label="✎ Editeaza cota - click pe cota; trageti capatul cotei = intindere / comprimare",
                        command=lambda: self.set_dimedit_kind("dimedit"))
        mnu.add_command(label="⚓ Puncte fixe - click pe un punct al desenului = punct fix (click pe el = il scoate)",
                        command=lambda: self.set_dimedit_kind("fixpt"))
        mnu.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())

    def set_dimedit_kind(self, m):
        """Butonul Editeaza cota / Puncte fixe (din sageata ▾): m = 'dimedit' sau 'fixpt'."""
        self.dimedit_btn.configure(text="⚓ Puncte fixe" if m == "fixpt" else "✎ Editeaza cota", value=m)
        self.mode.set(m)
        self.on_mode()

    def set_dimedit_kind_edit(self):
        """Pentru tutorial: alege Editeaza cota."""
        self.set_dimedit_kind("dimedit")

    def set_dimedit_kind_fix(self):
        """Pentru tutorial: alege Puncte fixe."""
        self.set_dimedit_kind("fixpt")

    def trim_menu(self, w):
        """Meniul sagetii ▾ de langa Trim: Trim sau Separare profil."""
        mnu = tk.Menu(self, tearoff=0)
        mnu.add_command(label="✂ Trim - taie portiunea dintre intersectii", command=lambda: self.set_trim_kind("trim"))
        mnu.add_command(label="⌿ Separare profil - intrerupe profilul intr-un punct sau la intersectii",
                        command=lambda: self.set_trim_kind("brk"))
        mnu.add_command(label="⊂ Inchidere profil - reuneste bucatile separate (inversul Separarii)",
                        command=lambda: self.set_trim_kind("sepjoin"))
        mnu.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())

    def sepjoin_click(self, x, y):
        """Inchidere profil (inversul Separarii): click pe o bucata = toate punctele de separare ale conturului ei
        se desfiinteaza; bucatile se reunesc (polilinia redevine una singura, inchisa daca inelul se inchide)."""
        e = self.pick_entity(x, y, types=self.BRK_TYPES, filt=is_profile_entity)
        if e is None:
            self.set_status("Inchidere profil: niciun profil aici - " + MODE_HINT["sepjoin"])
            return
        prof = [o for o in self.doc.modelspace() if is_profile_entity(o)]
        chain = [o for o in chain_of(e, prof) if o.dxftype() in self.BRK_TYPES]
        removed, items, nk = sep_join_plan(chain)
        if not removed:
            self.set_status("Inchidere profil: conturul ales nu are puncte de separare (nu a fost separat cu "
                            "Separare profil).")
            return
        added = self.replace_entities(removed, items)
        self.sel = [o for o in chain if o not in removed] + added
        self.draw_selection()
        op = open_ends(profile_prims(self.sel))
        self.set_status(f"Inchidere profil: {nk} punct(e) de separare desfiintate, {len(removed)} bucati -> "
                        f"{len(added)} element(e); contur " + ("INCHIS" if not op else f"DESCHIS ({len(op)} capete)")
                        + ".  Ctrl+Z = anuleaza.")

    def set_trim_kind_sepjoin(self):
        """Butonul Trim trece pe Inchidere profil (pentru tutorial)."""
        self.set_trim_kind("sepjoin")

    def set_trim_kind_brk(self):
        """Butonul Trim trece pe Separare profil (pentru tutorial)."""
        self.set_trim_kind("brk")

    def set_trim_kind(self, m):
        """Butonul Trim / Separare (din sageata ▾): m = 'trim' sau 'brk'."""
        self.trim_btn.configure(text={"brk": "⌿ Separare", "sepjoin": "⊂ Inchidere"}.get(m, "✂ Trim"), value=m)
        self.mode.set(m)
        self.on_mode()

    def _brk_alive(self):
        """Elementele profilului ales pentru Separare care mai sunt in desen (dupa Ctrl+Z pot lipsi)."""
        ids = {id(o) for o in self.doc.modelspace()}
        return [o for o in (getattr(self, "brk", None) or []) if id(o) in ids]

    def brk_click(self, x, y):
        """Separare profil: primul click alege profilul (tot conturul legat); apoi click pe un punct al lui =
        intrerupere acolo, click pe o linie / linie de constructie / alt profil = intrerupere la intersectii."""
        prof = [o for o in self.doc.modelspace() if is_profile_entity(o)]
        chain = self._brk_alive()
        if not chain:
            e = self.pick_entity(x, y, types=self.BRK_TYPES, filt=is_profile_entity)
            if e is None:
                self.brk = None
                self.set_status("Separare: niciun profil aici - " + MODE_HINT["brk"])
                return
            self.brk = [o for o in chain_of(e, prof) if o.dxftype() in self.BRK_TYPES]
            self.sel = list(self.brk)
            self.draw_selection()
            self.set_status(f"Separare: profil ales ({len(self.brk)} elemente). Click pe un PUNCT al profilului "
                            "(agatare: capat, mijloc, intersectie...) = intrerupere acolo; click pe o LINIE sau pe "
                            "ALT PROFIL = intrerupere la toate intersectiile.  Esc = alt profil")
            return
        ids = {id(o) for o in chain}
        prims = [P for o in chain for P in ent_prims(o)]
        if not prims:
            self.brk = None
            return
        on_prof = lambda q: min(prim_dist(P, q) for P in prims) <= 1e-6
        sx, sy, sn = self.snap_point(x, y)
        pts, how = None, ""
        if sn is True and on_prof((sx, sy)):
            pts, how = [(sx, sy)], "punct"
        else:
            hit = self.pick_entity(x, y, types=GEOM_TYPES + INF_TYPES)
            if hit is not None and id(hit) in ids:
                P = min(prims, key=lambda P: prim_dist(P, (x, y)))
                pts, how = [prim_closest(P, (x, y))], "punct"
            elif hit is not None:
                if hit.dxftype() in INF_TYPES:
                    C = inf_prim(hit, cons_box(self.doc))
                    cut = [C] if C else []
                elif is_profile_entity(hit):
                    cut = [P for o in chain_of(hit, prof) if id(o) not in ids for P in ent_prims(o)]
                else:
                    cut = ent_prims(hit)
                pts = []
                for P in prims:
                    for C in cut:
                        pts += [(float(q[0]), float(q[1])) for q in inter_prims(P, C)]
                how = "intersectie"
                if not pts:
                    self.set_status("Separare: elementul ales nu intersecteaza profilul. " + MODE_HINT["brk2"])
                    return
        if pts is None:
            self.set_status("Separare: click pe un punct al profilului sau pe o linie / alt profil care il "
                            "intersecteaza.  Esc = alt profil")
            return
        removed, new, notes = [], [], set()
        for o in chain:
            items, note = break_entity(o, pts)
            if note:
                notes.add(note)
            if items is not None:
                removed.append(o)
                new += items
        # elementele neschimbate care se termina intr-un punct ales (ex. colt intre 2 linii) primesc doar marcajul
        near_ = lambda q: any(math.dist(q, p_) <= 1e-6 for p_ in pts)
        ids_r = {id(o) for o in removed}
        touch = [o for o in chain if id(o) not in ids_r and any(near_(q) for q in _raw_ends(o))
                 and not all(any(math.dist(q, h) <= 1e-6 for h in sep_points(o)) for q in _raw_ends(o) if near_(q))]
        if not removed and not touch:
            self.set_status("Separare: nimic de intrerupt (profilul e deja separat acolo"
                            + (f"; {', '.join(sorted(notes))}" if notes else "") + ").  " + MODE_HINT["brk2"])
            return
        msp = self.doc.modelspace()
        added = [self._create_item(P, a) for P, a in new]
        for o in touch:
            c_ = o.copy()
            msp.add_entity(c_)
            added.append(c_)
        for o in removed + touch:
            msp.unlink_entity(o)
        old_ = {id(o): o for o in chain}
        for o in added:
            sep_mark(self.doc, o, pts)
        self.added_dims.append(("replace", removed + touch, added))
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()
        removed = removed + touch
        self.brk = [o for o in chain if o not in removed] + added
        self.sel = list(self.brk)
        self.draw_selection()
        k = len({(round(p[0], 6), round(p[1], 6)) for p in pts})
        self.set_status(f"Separare facuta ({how}, {k} punct{'e' if k != 1 else ''}): {len(removed)} element(e) "
                        f"intrerupt(e) -> {len(added)} bucati" + (f"; {', '.join(sorted(notes))}" if notes else "")
                        + ". Ctrl+Z = anuleaza.  Continuati pe acelasi profil sau Esc = alt profil.")

    # ---- bisectoarea unghiului dintre doua linii
    def bisect_click(self, x, y):
        if self.bis:                                   # faza lungimii: click proiectat pe bisectoare
            X, b, _L = self.bis
            self.finish_bisect((x - X[0]) * b[0] + (y - X[1]) * b[1])
            return
        L = self.pick_line_prim(x, y)
        if L is None:
            self.set_status("Bisectoare: click pe o linie (sau latura dreapta a unei polilinii / axa)")
            return
        if self.picks and math.dist(L[0], self.picks[0][0][0]) + math.dist(L[1], self.picks[0][0][1]) < 1e-9:
            self.set_status("Bisectoare: linia e deja aleasa - click pe a doua linie")
            return
        self.picks.append((L, (x, y)))
        if len(self.picks) < 2:
            self.set_status("Bisectoare: prima linie aleasa; click pe a doua, langa latura dorita a unghiului")
            self.update_preview()
            return
        (L1, c1), (L2, c2) = self.picks
        self.picks = []
        res = bisector(L1, c1, L2, c2)
        if isinstance(res, str):
            self.set_status("Bisectoare: " + res)
            self.update_preview()
            return
        if res[0] == "mid":
            _, P, Q = res
            self.add_entity(self.doc.modelspace().add_line(P, Q))
            self.set_status(f"Linii paralele: linia de mijloc ({P[0]:.6f}; {P[1]:.6f}) → ({Q[0]:.6f}; {Q[1]:.6f}), "
                            f"L = {math.dist(P, Q):.6f}.  " + MODE_HINT["bisect"])
            return
        _, X, b, Ldef = res
        self.bis = (X, b, Ldef)
        ang = math.degrees(math.atan2(b[1], b[0])) % 360
        self.set_status(f"Bisectoare din ({X[0]:.6f}; {X[1]:.6f}) la {ang:.4f}°: click pentru lungime, numar + Enter "
                        f"sau Enter gol = {Ldef:.6g}")
        self.di.focus()
        self.update_preview()

    def finish_bisect(self, L):
        X, b, _ = self.bis
        if L <= 1e-9:
            self.set_status("Bisectoare: lungimea trebuie > 0 (click in partea unghiului ales)")
            return
        E = (X[0] + b[0] * L, X[1] + b[1] * L)
        self.bis = None
        self.add_entity(self.doc.modelspace().add_line(X, E))
        self.set_status(f"Bisectoare ({X[0]:.6f}; {X[1]:.6f}) → ({E[0]:.6f}; {E[1]:.6f}), L = {L:.6f}, "
                        f"unghi {math.degrees(math.atan2(b[1], b[0])) % 360:.4f}°.  " + MODE_HINT["bisect"])
        self.update_preview()

    # ---- mutarea tabelelor (tabel gauri / date roata dintata) cu mouse-ul, in modul Selectare
    def table_pick(self, x, y, px, py):
        e = self.pick_entity(x, y, px=6, filt=lambda o: o.dxftype() in ("LINE", "TEXT", "MTEXT")
                             and (table_id(o) or o.dxf.get("layer", "0").upper() in TABLE_LAYERS))
        if e is None:
            return False
        grp = table_group(self.doc.modelspace(), e)
        if not grp:
            return False
        xy = []
        for o in grp:
            try:
                if o.dxftype() == "LINE":
                    xy.append(([o.dxf.start.x, o.dxf.end.x], [o.dxf.start.y, o.dxf.end.y]))
            except Exception:
                pass
        if self.sel:
            self.clear_selection()
        self._tdrag = {"ents": grp, "start": (x, y), "px": (px, py), "carry": False, "xy": xy}
        self.set_status(f"Tabel ({len(grp)} elemente): trageti-l unde vreti, sau eliberati si dati click "
                        "unde sa ajunga (Esc = renunta)")
        return True

    def table_preview(self, x, y):
        self._ensure_overlay()
        td = self._tdrag
        dx, dy = x - td["start"][0], y - td["start"][1]
        xs, ys = [], []
        for u, v in td["xy"]:
            xs += [u[0] + dx, u[1] + dx, np.nan]
            ys += [v[0] + dy, v[1] + dy, np.nan]
        self._preview.set_data(xs, ys)
        self.set_status(f"Tabel: deplasare dX = {dx:.3f}  dY = {dy:.3f}  -  click / eliberare = aici, Esc = renunta")
        self.canvas.draw_idle()

    def table_drop(self, x, y):
        from ezdxf.math import Matrix44
        td, self._tdrag = self._tdrag, None
        dx, dy = x - td["start"][0], y - td["start"][1]
        if self._preview is not None:
            self._preview.set_data([], [])
        if abs(dx) < 1e-12 and abs(dy) < 1e-12:
            self.canvas.draw_idle()
            return
        self.move_entities(td["ents"], Matrix44.translate(dx, dy, 0),
                           f"Tabel mutat cu dX = {dx:.3f}, dY = {dy:.3f}")

    def move_entities(self, ents, mtx, msg):
        """Inlocuieste entitatile cu copii transformate (o singura operatie, Ctrl+Z o anuleaza).
        Refuza (intoarce False) daca s-ar muta un punct fix."""
        fm = self.fix_moved(ents, mtx)
        if fm:
            self.set_status(f"Refuzat: punctul fix ({fm[0][0]:.6g}; {fm[0][1]:.6g}) s-ar muta. Punctele fixe raman pe loc "
                            "pana le scoateti (▾ langa Editeaza cota -> Puncte fixe, click pe punct).")
            return False
        msp = self.doc.modelspace()
        added, bad = [], 0
        for e in ents:
            try:
                c = e.copy()
                msp.add_entity(c)
                c.transform(mtx)
                if c.dxftype() != "DIMENSION":
                    clean_entity(c)
                added.append(c)
            except Exception:
                bad += 1
        for e in ents:
            msp.unlink_entity(e)
        self.added_dims.append(("replace", list(ents), added))
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()
        self.set_status(msg + (f" ({bad} elemente nu s-au putut muta)" if bad else "") + "  (Ctrl+Z = anuleaza)")
        return True

    # ---- coincidenta: muta toata piesa (punct -> punct, dreapta -> coliniara, arc -> centru)
    CO_PTS = ("End", "Int", "Nod", "Mid", "Qua", "Cen", "Orig")
    CO_GEO = ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE")

    def _co_filt(self, o, excl=()):
        return is_profile_entity(o) and id(o) not in excl

    def _co_center_ent(self, P, excl=()):
        """Arcul / cercul (din desen) cu centrul in P -> (entitate, centru) sau None."""
        tol = max(self.px_tol(2), 1e-6)
        for o in self.doc.modelspace():
            if o.dxftype() not in self.CO_GEO or not self._co_filt(o, excl):
                continue
            try:
                for Q in ent_prims(o):
                    if Q[0] == "A" and math.dist(Q[1][:2], P) <= tol:
                        return o, tuple(Q[1][:2])
            except Exception:
                continue
        return None

    def _co_contour_at(self, x, y, excl=()):
        """Cel mai mic contur inchis care cuprinde punctul (x, y) -> o entitate a lui, sau None."""
        from shapely.geometry import Polygon, Point
        from shapely.validation import make_valid
        geo = [o for o in self.doc.modelspace() if is_profile_entity(o) and o.dxftype() in self.CO_GEO
               and o.dxf.get("layer", "") not in (POCKET_LAYER, "TROCOIDAL") and self._co_filt(o, excl)]
        best = None
        for ch, ring in closed_contours(geo):
            try:
                P = make_valid(Polygon(ring))
            except Exception:
                continue
            if P.area > 1e-9 and P.contains(Point(x, y)) and (best is None or P.area < best[0]):
                best = (P.area, ch[0])
        return best[1] if best else None

    def _co_element(self, x, y, excl=(), points=True):
        """Ce e sub click: ("pt", P, ent) | ("line", (A, B), ent) | ("arc", centru, ent) | None."""
        if points:
            sx, sy, sn = self.snap_point(x, y)
            k = getattr(self, "_snap_kind", None)
            if sn is True and k in ("End", "Int", "Nod", "Cen", "Orig"):      # mijlocul / cadranul = dreapta / arcul
                if k == "Cen":
                    r = self._co_center_ent((sx, sy), excl)
                    if r:
                        return ("arc", r[1], r[0])
                e = self.pick_entity(sx, sy, types=self.CO_GEO, filt=lambda o: self._co_filt(o, excl), px=14)
                if e is not None:
                    return ("pt", (sx, sy), e)
                e = self._co_contour_at(sx, sy, excl)          # punct izolat in piesa (ex. desenat cu Punct)
                if e is not None:
                    return ("pt", (sx, sy), e)
        e = self.pick_entity(x, y, types=self.CO_GEO, filt=lambda o: self._co_filt(o, excl))
        if e is None:
            return None
        try:
            P = min(ent_prims(e), key=lambda q: prim_dist(q, (x, y)))
        except Exception:
            return None
        if P[0] == "L":
            return ("line", (tuple(P[1][:2]), tuple(P[2][:2])), e)
        return ("arc", tuple(P[1][:2]), e)

    def coinc_piece(self, e):
        """Piesa careia ii apartine e: cel mai mare contur inchis care o contine + tot ce e in el
        (gauri, trasee pocket, puncte, cote masurate pe piesa); fara contur inchis: elementele legate de e."""
        from shapely.geometry import Polygon, LineString, Point
        from shapely.ops import unary_union
        from shapely.validation import make_valid
        msp = self.doc.modelspace()
        geo = [o for o in msp if is_profile_entity(o) and o.dxftype() in self.CO_GEO
               and o.dxf.get("layer", "") not in (POCKET_LAYER, "TROCOIDAL")]

        def shape(o):
            parts = []
            try:
                prims = ent_prims(o)
            except Exception:
                prims = []
            for P in prims:
                u, v = prim_xy(P, 48)
                pts = list(zip(u, v))
                parts.append(LineString(pts) if len(pts) > 1 else Point(pts[0]))
            if not parts:
                bb = bbox.extents([o])
                parts = [Point(bb.extmin.x, bb.extmin.y), Point(bb.extmax.x, bb.extmax.y)] if bb.has_data else []
            return unary_union(parts) if parts else None

        grp = [e] if e.dxftype() == "CIRCLE" else \
            join_group(e, [o for o in geo if o.dxftype() != "CIRCLE"], 0.01)
        G = unary_union([g for g in (shape(o) for o in grp) if g is not None])
        b_ = G.bounds                       # arcele sunt aproximate diferit in contur si aici: toleranta relativa
        tol = 1e-4 + 2e-3 * math.hypot(b_[2] - b_[0], b_[3] - b_[1])
        best = None
        for _, ring in closed_contours(geo):
            try:
                P = make_valid(Polygon(ring))
            except Exception:
                continue
            if P.area > 1e-9 and P.buffer(tol).contains(G) and (best is None or P.area > best.area):
                best = P
        if best is None:
            piece = list(grp)
            zone = G.buffer(tol)
        else:
            zone = best.buffer(tol)
            piece = []
            for o in msp:
                if o.dxftype() == "DIMENSION" or o.dxf.get("layer", "0").upper() == AXES_LAYER:
                    continue
                try:
                    g = shape(o)
                except Exception:
                    g = None
                if g is not None and zone.contains(g):
                    piece.append(o)
            if not any(o is e for o in piece):
                piece.append(e)
        ids = {id(o) for o in piece}
        dims = []
        for d in msp.query("DIMENSION"):
            pts = dim_meas_points(d)
            if pts and all(zone.contains(Point(p)) for p in pts):
                dims.append(d)
        xy = []
        for o in piece:
            try:
                for P in ent_prims(o):
                    u, v = prim_xy(P, 48)
                    xy.append(np.array([list(u), list(v)], float))
            except Exception:
                pass
        return piece, dims, ids, xy

    def coinc_click(self, x, y):
        co = self.co
        if co is None:
            el = self._co_element(x, y)
            if el is None:
                self.set_status("Coincidenta: click pe un punct (capat, intersectie, centru), pe o dreapta "
                                "sau pe un arc / cerc al piesei")
                return
            kind, src, e = el
            try:
                piece, dims, ids, xy = self.coinc_piece(e)
            except Exception as ex:
                self.set_status(f"Coincidenta: nu am putut determina piesa ({ex})")
                return
            self.co = {"kind": kind, "src": src, "piece": piece, "dims": dims, "ids": ids, "xy": xy}
            n = len(piece) + len(dims)
            what = "dreapta aleasa" if kind == "line" else                 ("punctul" if kind == "pt" else "centrul arcului") + f" ({src[0]:.6f}; {src[1]:.6f})"
            nxt = {"pt": "click pe punctul tinta (sau X;Y + Enter)",
                   "line": "click pe dreapta cu care sa devina coliniara",
                   "arc": "click pe punctul tinta sau pe alt arc / cerc (centrul lui); X;Y + Enter"}[kind]
            if self.co_copy:
                self.set_status(f"Copiere: piesa are {n} elemente, se copiaza {what}. Acum {nxt}; fiecare click "
                                "= inca o copie (@dX;dY*N = N copii la pas egal).  Esc = gata")
            else:
                self.set_status(f"Coincidenta: piesa are {n} elemente, se muta {what}. Acum {nxt}.  Esc = renunta")
            if kind != "line":
                self.di.focus()
            self.update_preview()
            return
        if co["kind"] == "line":
            L = self.pick_line_prim(x, y, excl=co["ids"])
            if L is None:
                self.set_status("Coincidenta: click pe o dreapta din afara piesei (linie, latura, axa)")
                return
            self.coinc_line(L)
            return
        self.coinc_to_point(self._co_target(x, y))

    def _co_target(self, x, y):
        """Punctul tinta: punct agatat; la arc si centrul altui arc atins; altfel punctul liber / grila."""
        co = self.co
        sx, sy, sn = self.snap_point(x, y)
        k = getattr(self, "_snap_kind", None) if sn is True else None
        if k in self.CO_PTS and not (co["kind"] == "arc" and k in ("Qua", "Mid")):
            return (sx, sy)
        if co["kind"] == "arc":                   # click pe alt arc / cerc (si pe cadranul lui) = centrul lui
            el = self._co_element(x, y, excl=co["ids"], points=False)
            if el and el[0] == "arc":
                return el[1]
        return (sx, sy)

    def coinc_to_point(self, T):
        from ezdxf.math import Matrix44
        S = self.co["src"]
        self.co["last"] = T
        dx, dy = T[0] - S[0], T[1] - S[1]
        self.coinc_apply(Matrix44.translate(dx, dy, 0),
                         f"Coincidenta: piesa mutata cu dX = {dx:.6f}, dY = {dy:.6f} "
                         f"({'punctul' if self.co['kind'] == 'pt' else 'centrul arcului'} este acum in "
                         f"{T[0]:.6f}; {T[1]:.6f})")

    def coinc_line(self, L):
        from ezdxf.math import Matrix44
        th, M, dx, dy = line_align(self.co["src"], L)
        mtx = Matrix44.chain(Matrix44.translate(-M[0], -M[1], 0), Matrix44.z_rotate(math.radians(th)),
                             Matrix44.translate(M[0] + dx, M[1] + dy, 0))
        rot = f"rotita cu {th:.4f}° si " if th else ""
        self.coinc_apply(mtx, f"Coincidenta: piesa {rot}mutata cu {math.hypot(dx, dy):.6f} perpendicular - "
                              "dreptele sunt acum coliniare")

    def coinc_apply(self, mtx, msg):
        if self.co_copy:
            self.coinc_copies([mtx], msg)
            return
        co, self.co = self.co, None
        if self.move_entities(co["piece"] + co["dims"], mtx, msg):
            self.set_status(self.status.cget("text") + ".  " + MODE_HINT["coinc"])

    # ---- coincidenta cu copiere: piesa ramane, fiecare click pune o copie (Esc = gata)
    def mode_hint(self, m):
        if m == "coinc" and self.co_copy:
            return ("Copiere: click pe un punct, o dreapta sau un arc al piesei de copiat; apoi fiecare click "
                    "pe o tinta pune o copie (piesa ramane pe loc).  Esc = gata  (▾ = Coincidenta, muta piesa)")
        return MODE_HINT.get(m, "")

    def coinc_copy_on(self):
        self.set_coinc_copy(True)

    def paral_menu(self, w):
        mnu = tk.Menu(self, tearoff=0)
        mnu.add_command(label="∥ Paralel - roteste piesa ca o latura sa fie paralela cu o dreapta",
                        command=lambda: self.set_paral_kind("paral"))
        mnu.add_command(label="⊥ Perpendicular - roteste linia aleasa in jurul intersectiei",
                        command=lambda: self.set_paral_kind("perp"))
        mnu.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())

    def set_paral_kind(self, kind):
        """Butonul din grupul Pozitionare devine Paralel sau Perpendicular (meniul ▾)."""
        self.paral_btn.configure(text="⊥ Perpendicular" if kind == "perp" else "∥ Paralel", value=kind)
        self.mode.set(kind)
        self.on_mode()

    def perp_on(self):
        self.set_paral_kind("perp")

    # ---- perpendicular: linia aleasa se roteste in jurul intersectiei cu cealalta dreapta
    def perp_pick(self, e):
        A, B = (e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)
        self.pp = {"e": e, "seg": (A, B)}
        self.sel = [e]
        self.draw_selection()
        self.set_status("Perpendicular: linia aleasa (" + f"{A[0]:.4f}; {A[1]:.4f} -> {B[0]:.4f}; {B[1]:.4f}"
                        + "). Acum click pe dreapta fata de care sa fie perpendiculara (linie, latura, axa, "
                          "linie de constructie).  Esc = renunta")

    @staticmethod
    def perp_plan(S, T):
        """Rotirea liniei S ca sa fie perpendiculara pe dreapta T, in jurul intersectiei lor ->
        (unghi in grade, punctul de intersectie) sau None daca sunt paralele."""
        (a, b), (c, d) = S, T
        r = (b[0] - a[0], b[1] - a[1])
        s_ = (d[0] - c[0], d[1] - c[1])
        den = r[0] * s_[1] - r[1] * s_[0]
        if abs(den) <= 1e-12 * math.hypot(*r) * math.hypot(*s_):
            return None
        t = ((c[0] - a[0]) * s_[1] - (c[1] - a[1]) * s_[0]) / den
        P = (a[0] + t * r[0], a[1] + t * r[1])
        th = math.degrees(math.atan2(s_[1], s_[0]) + math.pi / 2 - math.atan2(r[1], r[0]))
        th = (th + 90.0) % 180.0 - 90.0
        return (0.0 if abs(th) < 1e-10 else th), P

    def perp_click(self, x, y):
        from ezdxf.math import Matrix44
        pp = getattr(self, "pp", None)
        if pp is None or not pp["e"].is_alive:
            e = self.pick_entity(x, y, types=("LINE",))
            if e is None:
                if self.pick_line_prim(x, y) is not None:
                    self.set_status("Perpendicular: se poate roti doar o LINIE (latura unei polilinii nu - "
                                    "descompuneti polilinia sau folositi Paralel pentru toata piesa)")
                else:
                    self.set_status(MODE_HINT["perp"])
                return
            self.perp_pick(e)
            return
        e = pp["e"]
        T = self._par_ref(x, y, excl={id(e)})
        if T is None:
            self.set_status("Perpendicular: click pe dreapta de referinta (linie, latura de polilinie, axa, "
                            "linie de constructie)")
            return
        res = self.perp_plan(pp["seg"], T)
        if res is None:
            self.set_status("Perpendicular: dreptele sunt paralele - nu se intersecteaza. Alegeti alta dreapta.")
            return
        th, P = res
        self.pp = None
        self.clear_selection()
        if th == 0.0:
            self.set_status("Perpendicular: linia este deja perpendiculara.  " + MODE_HINT["perp"])
            return
        fp_ = self.fix_on([e])
        piv = "intersectiei"
        if fp_ and not any(math.dist(p_, P) < 1e-6 for p_ in fp_):
            if len(fp_) > 1:
                self.set_status("Perpendicular: linia are puncte fixe la ambele capete - nu se poate roti.")
                return
            P, piv = fp_[0], "punctului fix"                  # linia se roteste in jurul punctului ei fix
        mtx = Matrix44.chain(Matrix44.translate(-P[0], -P[1], 0), Matrix44.z_rotate(math.radians(th)),
                             Matrix44.translate(P[0], P[1], 0))
        if self.move_entities([e], mtx, f"Perpendicular: linia rotita cu {th:.6f}° in jurul {piv} "
                                        f"({P[0]:.6f}; {P[1]:.6f})"):
            self.set_status(self.status.cget("text") + ".  " + MODE_HINT["perp"])

    def perp_preview(self, rx, ry):
        pp = getattr(self, "pp", None)
        if pp is None or not pp["e"].is_alive:
            e = self.pick_entity(rx, ry, types=("LINE",))
            if e is None:
                return [], [], ""
            return [e.dxf.start.x, e.dxf.end.x], [e.dxf.start.y, e.dxf.end.y], "linia de rotit - click = o aleg"
        T = self._par_ref(rx, ry, excl={id(pp["e"])})
        if T is None:
            return [], [], "click pe dreapta fata de care linia sa fie perpendiculara"
        res = self.perp_plan(pp["seg"], T)
        if res is None:
            return [], [], "drepte paralele"
        th, P = res
        c_, s_ = math.cos(math.radians(th)), math.sin(math.radians(th))
        xs, ys = [], []
        for q in pp["seg"]:
            u, v = q[0] - P[0], q[1] - P[1]
            xs.append(P[0] + u * c_ - v * s_)
            ys.append(P[1] + u * s_ + v * c_)
        xs += [np.nan, T[0][0], T[1][0]]
        ys += [np.nan, T[0][1], T[1][1]]
        return xs, ys, f"rotire {th:.4f}° in jurul ({P[0]:.4f}; {P[1]:.4f})"

    def coinc_menu(self, w):
        mnu = tk.Menu(self, tearoff=0)
        mnu.add_command(label="⊜ Coincidenta - muta piesa", command=lambda: self.set_coinc_copy(False))
        mnu.add_command(label="⧉ Copiere - copiaza piesa de mai multe ori (Esc = gata)",
                        command=lambda: self.set_coinc_copy(True))
        mnu.add_command(label="⊞ Copiere grila - randuri x coloane, cu tabel", command=self.set_grid_copy)
        mnu.add_command(label="⬚ Copiere cu fereastra - punct de baza -> punct tinta (Esc = gata)",
                        command=self.set_win_copy)
        mnu.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())

    def set_coinc_copy(self, on):
        self.co_copy = bool(on)
        self.coinc_btn.configure(text="⧉ Copiere" if on else "⊜ Coincidenta", value="coinc")
        self.mode.set("coinc")
        self.on_mode()

    def set_grid_copy(self):
        self.coinc_btn.configure(text="⊞ Grila", value="gridcopy")
        self.mode.set("gridcopy")
        self.on_mode()

    # ---- copiere cu fereastra: fereastra -> punct de baza -> puncte tinta (fiecare = o copie, Esc = gata)
    def set_win_copy(self):
        self.coinc_btn.configure(text="⬚ Copiere", value="wincopy")
        self.mode.set("wincopy")
        self.on_mode()

    def wincopy_select(self, ents, how):
        """Obiectele de copiat (din fereastra / click) -> se cere punctul de baza."""
        ents = [e for e in ents if e.is_alive]
        if not ents:
            self.set_status(f"Copiere cu fereastra: nimic in {how}.  " + MODE_HINT["wincopy"])
            return
        self.wc = {"ents": ents, "base": None, "last": None, "n": 0, "px": None, "py": None}
        self.sel = list(ents)
        self.draw_selection()
        self.set_status(f"Copiere cu fereastra: {len(ents)} obiecte ({how}). Click pe PUNCTUL DE BAZA "
                        "(agatare: capat, centru, intersectie...) sau X;Y + Enter.  Esc = renunta")

    def _wc_outline(self):
        """Conturul obiectelor de copiat (pentru previzualizarea copiei care urmeaza mouse-ul)."""
        xs, ys = [], []
        box = cons_box(self.doc)
        for e in self.wc["ents"]:
            try:
                if e.dxftype() in INF_TYPES:
                    P_ = inf_prim(e, box)
                    prims = [P_] if P_ else []
                else:
                    prims = ent_prims(e) if e.dxftype() in GEOM_TYPES else []
                if prims:
                    for P in prims:
                        u, v = prim_xy(P, 36)
                        xs += list(u) + [np.nan]
                        ys += list(v) + [np.nan]
                else:
                    bb = bbox.extents([e])
                    if bb.has_data:
                        a0, b0, a1, b1 = bb.extmin.x, bb.extmin.y, bb.extmax.x, bb.extmax.y
                        xs += [a0, a1, a1, a0, a0, np.nan]
                        ys += [b0, b0, b1, b1, b0, np.nan]
            except Exception:
                continue
            if len(xs) > 200000:                          # desen foarte mare: doar linia elastica
                return None, None
        return np.array(xs, float), np.array(ys, float)

    def wincopy_click(self, x, y):
        wc = self.wc
        if wc is None:
            return
        if wc["base"] is None:
            wc["base"] = wc["last"] = (x, y)
            wc["px"], wc["py"] = self._wc_outline()
            self.set_status(f"Copiere cu fereastra: punct de baza ({x:.6f}; {y:.6f}). Click pe PUNCTUL TINTA "
                            "(sau X;Y, @dX;dY, @dX;dY*N + Enter).  Esc = renunta")
            return
        self.wincopy_to((x, y))

    def wincopy_to(self, T, nrep=1):
        """Pune nrep copii: punctul de baza ajunge in T (si mai departe la pas egal, daca nrep > 1)."""
        from ezdxf.math import Matrix44
        wc = self.wc
        (bx, by), (lx, ly) = wc["base"], wc["last"]
        ddx, ddy = T[0] - lx, T[1] - ly
        if abs(ddx) < 1e-12 and abs(ddy) < 1e-12 and (lx, ly) == (bx, by):
            self.set_status("Copiere cu fereastra: punctul tinta e chiar punctul de baza (copia ar fi peste original)")
            return
        mtxs = [Matrix44.translate(lx - bx + k * ddx, ly - by + k * ddy, 0) for k in range(1, nrep + 1)]
        msp = self.doc.modelspace()
        added, bad = [], 0
        for mtx in mtxs:
            for e in wc["ents"]:
                if not e.is_alive:
                    continue
                try:
                    c = e.copy()
                    msp.add_entity(c)
                    c.transform(mtx)
                    if c.dxftype() != "DIMENSION":
                        clean_entity(c)
                    added.append(c)
                except Exception:
                    bad += 1
        if not added:
            self.set_status("Copiere cu fereastra: obiectele nu s-au putut copia")
            return
        self.added_dims.append(("replace", [], added))
        wc["last"] = (lx + nrep * ddx, ly + nrep * ddy)
        wc["n"] += nrep
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.draw_selection()
        self.update_info()
        tx, ty = wc["last"]
        self.set_status((f"Copiere cu fereastra: copie pusa, punctul de baza in ({tx:.6f}; {ty:.6f})" if nrep == 1 else
                         f"Copiere cu fereastra: {nrep} copii la pas dX = {ddx:.6f}, dY = {ddy:.6f}")
                        + (f" ({bad} elemente nu s-au putut copia)" if bad else "")
                        + (f"; {wc['n']} copii in total" if wc["n"] != 1 else "")
                        + ". Click pe alta tinta, @dX;dY (fata de ultima copie), "
                          "Esc = gata, Ctrl+Z = anuleaza ultima")

    def wincopy_input(self, s):
        """Linia de comanda in modul Copiere cu fereastra."""
        wc = self.wc
        if wc is None:
            if s.upper() == "T":
                self.wincopy_select(list(self.doc.modelspace()), "tot desenul")
            else:
                self.set_status("Copiere cu fereastra: trageti intai o fereastra (T + Enter = tot desenul)")
            return
        if s == "":
            self.cancel_pick()
            return
        try:
            rel = s.startswith("@")
            body = s[1:] if rel else s
            nrep = 1
            if "*" in body:
                body, nn = body.rsplit("*", 1)
                nrep = int(calc(nn))
                if nrep < 1 or nrep > 1000 or not rel or wc["base"] is None:
                    raise ValueError
            parts = body.split(";") if ";" in body else body.split(",")
            if len(parts) != 2:
                raise ValueError
            T = (calc(parts[0]), calc(parts[1]))
            if rel:
                if wc["base"] is None:
                    raise ValueError
                T = (wc["last"][0] + T[0], wc["last"][1] + T[1])
        except (ValueError, ZeroDivisionError):
            self.set_status(f"Copiere cu fereastra: punct invalid „{s}” (X;Y" +
                            (", @dX;dY sau @dX;dY*N = N copii)" if wc["base"] is not None else ")"))
            return
        if wc["base"] is None:
            self.wincopy_click(*T)
        else:
            self.wincopy_to(T, nrep)

    # ---- copiere in grila
    def grid_pick(self, x, y):
        """Click -> (piesa, cote, punct de baza) sau None: pe contur (orice profil) sau in interiorul
        celui mai mic contur inchis care contine punctul."""
        from shapely.geometry import Polygon, Point
        from shapely.validation import make_valid
        sx, sy, sn = self.snap_point(x, y)
        k = getattr(self, "_snap_kind", None) if sn is True else None
        base = (sx, sy) if k in self.CO_PTS else (x, y)
        e = self.pick_entity(x, y, types=self.CO_GEO, filt=lambda o: self._co_filt(o))
        if e is None and k in self.CO_PTS:
            e = self.pick_entity(sx, sy, types=self.CO_GEO, filt=lambda o: self._co_filt(o), px=14)
        if e is None:
            geo = [o for o in self.doc.modelspace() if is_profile_entity(o) and o.dxftype() in self.CO_GEO
                   and o.dxf.get("layer", "") not in (POCKET_LAYER, "TROCOIDAL")]
            best = None
            for ch, ring in closed_contours(geo):
                try:
                    P = make_valid(Polygon(ring))
                except Exception:
                    continue
                if P.area > 1e-9 and P.contains(Point(x, y)) and (best is None or P.area < best[0]):
                    best = (P.area, ch[0])
            if best is None:
                return None
            e = best[1]
        piece, dims, ids, xy = self.coinc_piece(e)
        return piece, dims, base

    def grid_click(self, x, y):
        try:
            r = self.grid_pick(x, y)
        except Exception as ex:
            self.set_status(f"Copiere grila: nu am putut determina piesa ({ex})")
            return
        if r is None:
            self.set_status("Copiere grila: click in interiorul unei piese (contur inchis) sau pe conturul ei")
            return
        if self.grid_dialog is not None:
            try:
                self.grid_dialog.close()
            except Exception:
                pass
        self.grid_dialog = GridDialog(self, *r)
        self.set_status(f"Copiere grila: piesa cu {len(r[0])} elemente, baza ({r[2][0]:.6f}; {r[2][1]:.6f}). "
                        "Completati fereastra (tabelul arata pozitiile), apoi Aplica.")

    def grid_apply(self, piece, dims, offs, drop_orig, msg):
        """Adauga copiile piesei deplasate cu offs [(dX, dY)]; drop_orig = originalul dispare. Un singur Ctrl+Z."""
        from ezdxf.math import Matrix44
        msp = self.doc.modelspace()
        added, bad = [], 0
        for dx, dy in offs:
            mtx = Matrix44.translate(dx, dy, 0)
            for e in piece + dims:
                try:
                    c = e.copy()
                    msp.add_entity(c)
                    c.transform(mtx)
                    if c.dxftype() != "DIMENSION":
                        clean_entity(c)
                    added.append(c)
                except Exception:
                    bad += 1
        removed = list(piece) + list(dims) if drop_orig else []
        for e in removed:
            msp.unlink_entity(e)
        self.added_dims.append(("replace", removed, added))
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()
        self.set_status(msg + f": {len(offs)} copii" + (", originalul a disparut" if drop_orig else "")
                        + (f" ({bad} elemente nu s-au putut copia)" if bad else "")
                        + ".  Ctrl+Z = anuleaza.  " + self.mode_hint("gridcopy"))

    def coinc_copies(self, mtxs, msg):
        """Adauga copii transformate ale piesei alese (piesa ramane pe loc si ramane aleasa)."""
        co = self.co
        msp = self.doc.modelspace()
        added, bad = [], 0
        for mtx in mtxs:
            for e in co["piece"] + co["dims"]:
                try:
                    c = e.copy()
                    msp.add_entity(c)
                    c.transform(mtx)
                    if c.dxftype() != "DIMENSION":
                        clean_entity(c)
                    added.append(c)
                except Exception:
                    bad += 1
        if not added:
            self.set_status("Copiere: nu s-a putut copia piesa")
            return
        self.added_dims.append(("replace", [], added))
        co["n"] = co.get("n", 0) + len(mtxs)
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()
        nx = "click pe alt punct tinta (X;Y, @dX;dY sau @dX;dY*N = N copii la pas egal)" if co["kind"] != "line" \
            else "click pe alta dreapta tinta"
        self.set_status(msg.replace("Coincidenta: piesa mutata", "Copiere: copie pusa")
                        .replace("Coincidenta: piesa ", "Copiere: copie ")
                        + (f" ({bad} elemente nu s-au putut copia)" if bad else "")
                        + f".  Copii facute: {co['n']}. Acum {nx}.  Esc = gata, Ctrl+Z = anuleaza ultima")

    # ---- paralel: roteste toata piesa ca o latura dreapta a ei sa fie paralela cu o dreapta aleasa
    def _par_ref(self, x, y, excl=()):
        """Dreapta de referinta (linie, latura de polilinie, axa, linie infinita de constructie) -> (A, B)."""
        L = self.pick_line_prim(x, y, excl=excl)
        if L is not None:
            return L
        e = self.pick_entity(x, y, types=INF_TYPES)
        if e is not None:
            (px, py), (dx, dy) = xline_pd(e)
            return (px, py), (px + dx, py + dy)
        return None

    def _par_ref_co(self, x, y, co):
        """Dreapta de referinta la Paralel -> ((A, B), id-ul elementului care trebuie sa ramana pe loc) sau None.
        Merge si o linie LIBERA desenata in interiorul piesei (nu face parte dintr-un contur inchis)."""
        T = self._par_ref(x, y, excl=co["ids"])
        if T is not None:
            return T, None
        loose = co.get("loose", set())
        e = self.pick_entity(x, y, types=("LINE", "LWPOLYLINE", "POLYLINE"), filt=lambda o: id(o) in loose)
        if e is None:                         # latura altui profil din piesa (ex. piesa din semifabricat)
            e = self.pick_entity(x, y, types=("LINE", "LWPOLYLINE", "POLYLINE"),
                                 filt=lambda o: id(o) in co["ids"] and id(o) != co.get("eid"))
            sub = self._par_group(e, co["piece"]) if e is not None else None
            if sub is None or len(sub[0]) >= len(co["piece"]) or any(id(o) == co.get("eid") for o in sub[0]):
                return None
        if e is None:
            return None
        try:
            P = min((q for q in ent_prims(e) if q[0] == "L"), key=lambda q: prim_dist(q, (x, y)))
        except ValueError:
            return None
        return (tuple(P[1][:2]), tuple(P[2][:2])), id(e)

    def _par_loose(self, piece):
        """Liniile libere din piesa (linii / polilinii care nu fac parte dintr-un contur inchis)."""
        geo = [o for o in piece if o.dxftype() in ("LINE", "ARC", "LWPOLYLINE", "POLYLINE") and is_profile_entity(o)]
        out = set()
        for o in geo:
            if o.dxftype() not in ("LINE", "LWPOLYLINE", "POLYLINE") or id(o) in out:
                continue
            try:
                grp = join_group(o, geo, 0.01)
                if open_ends(profile_prims(grp)):
                    out |= {id(g) for g in grp if g.dxftype() in ("LINE", "LWPOLYLINE", "POLYLINE")}
            except Exception:
                continue
        return out

    @staticmethod
    def par_angle(S, T):
        """Rotirea minima (|unghi| <= 90°) care face dreapta S paralela cu T."""
        (a, b), (c, d) = S, T
        th = math.degrees(math.atan2(d[1] - c[1], d[0] - c[0]) - math.atan2(b[1] - a[1], b[0] - a[0]))
        th = (th + 90.0) % 180.0 - 90.0
        return 0.0 if abs(th) < 1e-10 else th

    def _par_group(self, e, piece):
        """Profilul legat de e (lantul de elemente unite cap la cap, chiar daca nu e inchis) + ce se afla in
        el -> (elemente, infasuratoarea lui) sau None daca lantul nu inchide o suprafata (ex. o linie)."""
        from shapely.geometry import MultiPoint, Point as _ShPt
        geo = [o for o in piece if o.dxftype() in ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE")
               and is_profile_entity(o)]
        if not any(o is e for o in geo):
            return None
        grp = [e] if e.dxftype() == "CIRCLE" else join_group(e, [o for o in geo if o.dxftype() != "CIRCLE"], 0.01)
        pts = []
        for o in grp:
            for P in ent_prims(o):
                u, v = prim_xy(P, 48)
                pts += list(zip(u, v))
        hull = MultiPoint(pts).convex_hull if len(pts) > 2 else None
        if hull is None or hull.area <= 1e-9:
            return None
        b_ = hull.bounds
        zone = hull.buffer(1e-4 + 2e-3 * math.hypot(b_[2] - b_[0], b_[3] - b_[1]))
        gid = {id(o) for o in grp}
        out = list(grp)
        for o in piece:
            if id(o) in gid:
                continue
            try:
                q = [(x_, y_) for P in ent_prims(o) for x_, y_ in zip(*prim_xy(P, 24))]
                if not q and o.dxftype() == "POINT":
                    q = [(o.dxf.location.x, o.dxf.location.y)]
            except Exception:
                q = []
            if q and all(zone.contains(_ShPt(p)) for p in q):
                out.append(o)
        return out, zone

    def paral_click(self, x, y):
        from ezdxf.math import Matrix44
        from shapely.geometry import Point as _Pt
        co = self.co
        if co is None:
            el = self._co_element(x, y, points=False)
            if el is None or el[0] != "line":
                self.set_status("Paralel: click pe o latura DREAPTA a piesei (linie sau latura de polilinie)")
                return
            _, src, e = el
            center = None
            mid = ((src[0][0] + src[1][0]) / 2, (src[0][1] + src[1][1]) / 2)
            inner = self._inner_group(mid, (1e12, 1e12))      # latura unui contur interior (alezaj, buzunar)?
            if inner:
                from shapely.geometry import Point as _Pt
                zone, piece = inner
                ids = {id(o) for o in piece}
                dims = [d for d in self.doc.modelspace().query("DIMENSION")
                        if (dim_meas_points(d) or []) and all(zone.contains(_Pt(q)) for q in dim_meas_points(d))]
                arcs = [P for o in piece for P in ent_prims(o) if P[0] == "A"]
                if arcs:                                       # alezaj: se roteste in jurul centrului lui
                    center = tuple(max(arcs, key=lambda P: P[2])[1][:2])
                else:
                    c_ = zone.centroid
                    center = (c_.x, c_.y)
                xy = []
            else:
                try:
                    piece, dims, ids, xy = self.coinc_piece(e)
                except Exception as ex:
                    self.set_status(f"Paralel: nu am putut determina piesa ({ex})")
                    return
                sub = self._par_group(e, piece)               # profil (si deschis) aflat in alt contur
                if sub is not None and len(sub[0]) < len(piece):
                    piece, hull = sub
                    ids = {id(o) for o in piece}
                    dims = [d for d in dims if all(hull.contains(_Pt(q)) for q in dim_meas_points(d) or [])]
                    arcs = [P for o in piece for P in ent_prims(o) if P[0] == "A"]
                    center = tuple(max(arcs, key=lambda P: P[2])[1][:2]) if arcs else \
                        (hull.centroid.x, hull.centroid.y)
                    xy = []
            fp_ = self.fix_on(piece)
            if len(fp_) > 1:
                self.set_status(f"Paralel: piesa are {len(fp_)} puncte fixe - nu se poate roti fara sa le mute. "
                                "Scoateti unul (▾ langa Editeaza cota -> Puncte fixe).")
                return
            fixc = bool(fp_)
            if fixc:                                           # piesa se roteste in jurul punctului fix
                center = fp_[0]
            loose = self._par_loose(piece) - {id(e)}
            xy_by = []
            for o in piece:
                try:
                    for P in ent_prims(o):
                        u, v = prim_xy(P, 48)
                        xy_by.append((id(o), np.array([list(u), list(v)], float)))
                except Exception:
                    pass
            self.co = {"kind": "par", "src": src, "piece": piece, "dims": dims, "ids": ids, "xy": xy,
                       "loose": loose, "xy_by": xy_by, "center": center, "eid": id(e), "fixc": fixc}
            self.set_status((f"Paralel: piesa se roteste in jurul punctului fix ({center[0]:.4f}; {center[1]:.4f})."
                             if fixc else f"Paralel: conturul interior (alezaj / buzunar) cu {len(piece) + len(dims)} elemente se "
                             f"roteste in jurul centrului lui ({center[0]:.4f}; {center[1]:.4f})." if center else
                             f"Paralel: piesa are {len(piece) + len(dims)} elemente.") + " Acum click pe dreapta cu care "
                            "latura sa devina paralela (linie, latura, axa, linie de constructie).  Esc = renunta")
            self.update_preview()
            return
        res = self._par_ref_co(x, y, co)
        if res is None:
            self.set_status("Paralel: click pe dreapta de referinta (linie, latura altei piese, axa, linie de "
                            "constructie sau o linie libera desenata pe piesa)")
            return
        T, ref_id = res
        th = self.par_angle(co["src"], T)
        a, b = co["src"]
        M = co.get("center") or ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if th == 0.0:
            self.co = None
            self.set_status("Paralel: latura este deja paralela cu dreapta aleasa.  " + MODE_HINT["paral"])
            return
        mtx = Matrix44.chain(Matrix44.translate(-M[0], -M[1], 0), Matrix44.z_rotate(math.radians(th)),
                             Matrix44.translate(M[0], M[1], 0))
        self.co = None
        keep = {ref_id}
        ref_e = next((o for o in co["piece"] if id(o) == ref_id), None) if ref_id else None
        sub = self._par_group(ref_e, co["piece"]) if ref_e is not None else None
        if sub is not None and len(sub[0]) < len(co["piece"]):
            keep |= {id(o) for o in sub[0]}       # referinta e latura altui profil din piesa: el ramane intreg pe loc
        fixc = co.get("fixc")
        if not self.move_entities([o for o in co["piece"] if id(o) not in keep] + co["dims"], mtx,
                           ("Paralel: piesa rotita cu " if fixc else
                            "Paralel: conturul interior rotit cu " if co.get("center") else "Paralel: piesa rotita cu ")
                           + f"{th:.6f}° in jurul " + ("punctului fix " if fixc else
                                                       "centrului lui " if co.get("center") else "mijlocului laturii ")
                           + f"({M[0]:.6f}; {M[1]:.6f}) - latura e acum paralela cu dreapta aleasa"):
            return
        self.set_status(self.status.cget("text") + ".  " + MODE_HINT["paral"])

    def paral_preview(self, rx, ry):
        xs, ys, info = [], [], ""
        co = self.co
        if co is None:
            el = self._co_element(rx, ry, points=False)
            if el and el[0] == "line":
                (a, b) = el[1]
                xs, ys = [a[0], b[0]], [a[1], b[1]]
                info = "latura dreapta - click = o aleg (se roteste toata piesa)"
            return xs, ys, info
        (a, b) = co["src"]
        xs += [a[0], b[0], np.nan]
        ys += [a[1], b[1], np.nan]
        res = self._par_ref_co(rx, ry, co)
        if res is None:
            return xs, ys, "click pe dreapta de referinta"
        T, ref_id = res
        th = self.par_angle(co["src"], T)
        M = co.get("center") or ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        c, s_ = math.cos(math.radians(th)), math.sin(math.radians(th))
        for oid, arr in co.get("xy_by", [(None, q) for q in co["xy"]]):
            if oid is not None and oid == ref_id:
                continue
            u, v = arr[0], arr[1]
            xs.extend(list(M[0] + (u - M[0]) * c - (v - M[1]) * s_) + [np.nan])
            ys.extend(list(M[1] + (u - M[0]) * s_ + (v - M[1]) * c) + [np.nan])
        return xs, ys, f"rotire {th:.4f}°"

    def coinc_preview(self, rx, ry):
        """Previzualizare: elementul de sub mouse (faza 1) / piesa in pozitia noua (faza 2)."""
        xs, ys, info = [], [], ""
        co = self.co
        if co is None:
            el = self._co_element(rx, ry)
            if el:
                kind, src, e = el
                if kind == "line":
                    xs, ys = [src[0][0], src[1][0]], [src[0][1], src[1][1]]
                else:
                    try:
                        for P in ent_prims(e):
                            u, v = prim_xy(P)
                            xs += list(u) + [np.nan]
                            ys += list(v) + [np.nan]
                    except Exception:
                        pass
                    self._marker.set_data([src[0]], [src[1]])
                info = {"pt": "punct", "line": "dreapta", "arc": "arc / cerc: se muta centrul"}[kind] + \
                    " - click = alege piesa"
            return xs, ys, info

        def ghost(f):
            for a in co["xy"]:
                u, v = f(a[0], a[1])
                xs.extend(list(u) + [np.nan])
                ys.extend(list(v) + [np.nan])
        if co["kind"] == "line":
            L = self.pick_line_prim(rx, ry, excl=co["ids"])
            (a, b) = co["src"]
            xs += [a[0], b[0], np.nan]
            ys += [a[1], b[1], np.nan]
            if L:
                th, M, dx, dy = line_align(co["src"], L)
                c, s_ = math.cos(math.radians(th)), math.sin(math.radians(th))
                ghost(lambda u, v: (M[0] + dx + (u - M[0]) * c - (v - M[1]) * s_,
                                    M[1] + dy + (u - M[0]) * s_ + (v - M[1]) * c))
                info = (f"rotire {th:.4f}°, " if th else "") + f"deplasare {math.hypot(dx, dy):.4f}"
            else:
                info = "click pe dreapta tinta (din afara piesei)"
            return xs, ys, info
        T = self._co_target(rx, ry)
        S = co["src"]
        dx, dy = T[0] - S[0], T[1] - S[1]
        ghost(lambda u, v: (u + dx, v + dy))
        xs += [S[0], T[0]]
        ys += [S[1], T[1]]
        self._marker.set_data([T[0]], [T[1]])
        return xs, ys, f"dX = {dx:.4f}  dY = {dy:.4f}"

    # ---- uneste segmentele: selectie (fereastra / click / T) -> fereastra Uneste
    JOIN_TYPES = ("LINE", "ARC", "LWPOLYLINE", "POLYLINE")

    def join_cands(self):
        return [o for o in self.doc.modelspace() if is_profile_entity(o) and o.dxftype() in self.JOIN_TYPES]

    def join_open(self, ents, how):
        if getattr(self, "join_dialog", None) is not None and self.join_dialog.winfo_exists():
            self.join_dialog.close()
        if not ents:
            self.set_status(f"Uneste: nimic selectat ({how}). " + MODE_HINT["join"])
            return
        self.set_status(f"Uneste: {len(ents)} elemente selectate ({how}) - verificati rezultatul si Aplica")
        self.join_dialog = JoinDialog(self, ents)

    def join_click(self, x, y):
        """Click simplu: elementul atins si tot ce e legat de el (cu toleranta curenta)."""
        e = self.pick_entity(x, y, types=self.JOIN_TYPES, filt=is_profile_entity)
        if e is None:
            self.set_status("Uneste: trageti o fereastra peste segmente, sau click pe un element al conturului")
            return
        self.join_open(join_group(e, self.join_cands(), getattr(self, "join_tol", 0.01)), "contur legat")

    def join_box(self, p0, p1):
        """Fereastra de selectie: stanga->dreapta = doar elementele cuprinse complet;
        dreapta->stanga = si cele atinse (intersectate) de fereastra."""
        from shapely.geometry import box as sbox, LineString, Point
        x0, x1 = sorted((p0[0], p1[0]))
        y0, y1 = sorted((p0[1], p1[1]))
        B = sbox(x0, y0, x1, y1)
        crossing = p1[0] < p0[0]
        out = []
        for e in self.join_cands():
            try:
                xs, ys = [], []
                for P in ent_prims(e):
                    u, v = prim_xy(P, 24)
                    xs += list(u)
                    ys += list(v)
            except Exception:
                continue
            if not xs:
                continue
            if crossing:
                ok = (LineString(list(zip(xs, ys))) if len(xs) > 1 else Point(xs[0], ys[0])).intersects(B)
            else:
                ok = min(xs) >= x0 and max(xs) <= x1 and min(ys) >= y0 and max(ys) <= y1
            if ok:
                out.append(e)
        self.join_open(out, "fereastra " + ("cu intersectie" if crossing else "completa"))

    def join_all(self):
        self.join_open(self.join_cands(), "tot desenul")

    def offset_txt(self):
        d = self.offset_dist
        if getattr(self, "offset_sym", False):
            return f"simetric ±{d:g} (ambele parti)"
        return f"{d:+g} ({'spre exterior' if d > 0 else 'spre interior'})"

    def offset_plans(self, x, y):
        """Ca offset_plan, dar pentru offset simetric intoarce ambele parti reunite."""
        if not getattr(self, "offset_sym", False):
            return self.offset_plan(x, y)
        d = self.offset_dist
        a, b = self.offset_plan(x, y, d), self.offset_plan(x, y, -d)
        if a is None or b is None:
            return None
        if isinstance(a, str) or isinstance(b, str):
            return ("+" if isinstance(a, str) else "-") + f"{d:g}: " + (a if isinstance(a, str) else b)
        return a[0], a[1] + b[1], a[2] + b[2], [a[2], b[2]]

    def offset_plan(self, x, y, d=None):
        """Offset pentru conturul de sub (x, y): (entitati_sursa, primitive_noi_cu_atribute, segmente) sau text."""
        e = self.pick_entity(x, y, types=("LINE", "CIRCLE", "ARC", "LWPOLYLINE", "POLYLINE"),
                             filt=is_profile_entity)
        if e is None:
            return None
        d = self.offset_dist if d is None else d
        at = ent_attribs(e)
        if e.dxftype() == "CIRCLE":
            R = e.dxf.radius + d
            if R <= 1e-9:
                return f"distanta prea mare: cercul R{e.dxf.radius:.6g} ar disparea"
            c = (e.dxf.center.x, e.dxf.center.y)
            g = {"k": "A", "s": (c[0] + R, c[1]), "e": (c[0] + R, c[1]), "c": c, "R": R, "ccw": True}
            return [e], [(("A", c, R, 0.0, 360.0, True), at)], [g]
        ents = chain_of(e, [o for o in self.doc.modelspace()
                            if is_profile_entity(o) and o.dxftype() in ("LINE", "ARC", "LWPOLYLINE", "POLYLINE")])
        prims = [P for o in ents for P in ent_prims(o)]
        res = order_segments(prims)
        if res is None:
            ents, prims = [e], ent_prims(e)            # contur ramificat: doar elementul atins
            res = order_segments(prims)
            if res is None:
                return "conturul are ramificatii – offsetul se face pe un contur simplu"
        segs, closed = res
        new = offset_chain(segs, closed, d)
        if isinstance(new, str):
            return new
        chain = segs_to_chain(new)
        if len(ents) == 1 and ents[0].dxftype() in ("LWPOLYLINE", "POLYLINE"):
            items = chain_items([chain], ents[0].dxftype(), at)
        else:
            items = chain_items([[q] for q in chain], "LWPOLYLINE", at)
        return ents, items, new

    def offset_click(self, x, y):
        if not getattr(self, "offset_dist", None):
            self.set_status("Offset: tastati intai distanta (+ = spre exterior, - = spre interior, "
                            "s5 = simetric) si Enter")
            self.di.focus()
            return
        res = self.offset_plans(x, y)
        if res is None:
            self.set_status("Offset: click pe o linie, cerc, arc sau polilinie (se ia tot conturul legat)")
            return
        if isinstance(res, str):
            self.set_status("Offset: " + res)
            return
        ents, items = res[0], res[1]
        self.replace_entities([], items, f"Offset {self.offset_txt()} "
                                         f"pe un contur cu {len(ents)} elemente. Click pe alt contur sau "
                                         "alta distanta + Enter. Ctrl+Z = anuleaza")

    # ---- centre temporare: atingerea unui cerc / arc afiseaza centrul timp de TC_LIFE secunde
    TC_LIFE = 15.0

    def _touch_circle(self, x, y):
        circ = self.nearest_circle(x, y, px=8)
        if not circ:
            return
        k = (round(circ[0], 6), round(circ[1], 6))
        new = k not in self._tc
        self._tc[k] = (circ[0], circ[1], time.time() + self.TC_LIFE)
        if new:
            self._draw_tc()
            if self._tc_job is None:
                self._tc_job = self.after(500, self._tc_tick)

    def _tc_tick(self):
        self._tc_job = None
        now = time.time()
        gone = [k for k, v in self._tc.items() if v[2] <= now]
        for k in gone:
            del self._tc[k]
        if gone:
            self._draw_tc(draw=True)
        if self._tc:
            self._tc_job = self.after(500, self._tc_tick)

    def _consume_tc(self, x, y):
        """Centrul temporar folosit la un click dispare (si-a facut treaba)."""
        tol = self.px_tol(2)
        k = [k for k, v in self._tc.items() if math.hypot(v[0] - x, v[1] - y) <= tol]
        for kk in k:
            del self._tc[kk]
        if k:
            self._draw_tc(draw=True)

    def _draw_tc(self, draw=False):
        self._ensure_overlay()
        v = list(self._tc.values())
        self._tc_art.set_data([q[0] for q in v], [q[1] for q in v])
        if draw:
            self.canvas.draw_idle()

    def hover_arc(self, x, y, px=8):
        """Cercul / arcul (real, nu cercul intreg al unui arc) aflat sub mouse: primitiva ("A", ...) sau None."""
        ha = getattr(self, "_ha", None)
        if ha is None or not len(ha):
            return None
        err = np.abs(np.hypot(ha[:, 0] - x, ha[:, 1] - y) - ha[:, 2])
        tol = self.px_tol(px)
        for i in np.argsort(err)[:20]:
            if err[i] > tol:
                break
            p = self.hover_arcs[int(i)]
            if p[5]:
                return p
            a = math.degrees(math.atan2(y - p[1][1], x - p[1][0])) % 360
            if (a - p[3]) % 360 <= (p[4] - p[3]) % 360 + 1e-9:
                return p
        return None

    def hover_line(self, x, y, px=8):
        """Segmentul de linie (LINE sau latura de polilinie) aflat sub mouse -> (primitiva, distanta) sau None."""
        hl = getattr(self, "_hl", None)
        if hl is None or not len(hl):
            return None
        ax_, ay_, bx_, by_ = hl[:, 0], hl[:, 1], hl[:, 2], hl[:, 3]
        dx_, dy_ = bx_ - ax_, by_ - ay_
        t_ = np.clip(((x - ax_) * dx_ + (y - ay_) * dy_) / np.maximum(dx_ * dx_ + dy_ * dy_, 1e-300), 0, 1)
        d_ = np.hypot(ax_ + t_ * dx_ - x, ay_ + t_ * dy_ - y)
        i = int(np.argmin(d_))
        return (self.hover_lines[i], float(d_[i])) if d_[i] <= self.px_tol(px) else None

    def hover_props(self, x, y):
        """Eticheta cu proprietatile elementului de sub mouse: cerc / arc (centrul, diametrul) sau
        linie (capetele, unghiul fata de OX, lungimea)."""
        lbl = getattr(self, "_prop_lbl", None)
        if lbl is None:
            return None
        p = self.hover_arc(x, y)
        ln = self.hover_line(x, y)
        if ln is not None and (p is None or ln[1] < abs(math.hypot(x - p[1][0], y - p[1][1]) - p[2])):
            p = ln[0]
        if p is None:
            if lbl.get_visible():
                lbl.set_visible(False)
            return None
        dec = int(self.decimals.get())
        def f(v):                                         # zecimalele programului, fara zerourile de la coada
            t = fmt_num(v + 0.0, dec)
            t = t.rstrip("0").rstrip(",") if "," in t else t
            return "0" if t in ("-0", "") else t
        if p[0] == "L":
            a_, b_ = p[1], p[2]
            ang = math.degrees(math.atan2(b_[1] - a_[1], b_[0] - a_[0])) % 360.0
            ang = 0.0 if abs(ang - 360.0) < 0.5 * 10 ** -dec else ang
            txt = (f"Linie   Inceput X = {f(a_[0])}  Y = {f(a_[1])}\n"
                   f"Sfarsit X = {f(b_[0])}  Y = {f(b_[1])}\n"
                   f"Unghi fata de OX = {f(ang)}°   L = {f(math.dist(a_[:2], b_[:2]))}")
            lbl.xy = (x, y)
            lbl.set_text(txt)
            lbl.set_visible(True)
            return txt
        c, r = p[1], p[2]
        txt = (f"{'Cerc' if p[5] else 'Arc'}   Centru X = {f(c[0])}  Y = {f(c[1])}\n"
               f"Ø {f(2 * r)}" + ("" if p[5] else f"   (R {f(r)})"))
        lbl.xy = (x, y)
        lbl.set_text(txt)
        lbl.set_visible(True)
        return txt

    def nearest_circle(self, x, y, px=15):
        if not self.circles:
            return None
        c = np.array(self.circles)
        err = np.abs(np.hypot(c[:, 0] - x, c[:, 1] - y) - c[:, 2])
        i = int(np.argmin(err))
        return self.circles[i] if err[i] <= self.px_tol(px) else None

    # ---- pocket
    def pocket_click(self, x, y):
        if getattr(self, "pocket_dialog", None):
            self.pocket_dialog.lift()
            return
        try:
            import shapely  # noqa: F401
        except ImportError:
            messagebox.showerror("Pocket", "Lipseste biblioteca 'shapely' (pip install shapely).")
            return
        e = self.pick_entity(x, y, types=("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE"),
                             filt=lambda o: is_profile_entity(o) and o.dxf.get("layer", "") not in (POCKET_LAYER,
                                                                                                   "TROCOIDAL"))
        if e is None:
            self.set_status("Pocket: click pe conturul inchis de golit")
            return
        ents = [o for o in self.doc.modelspace() if is_profile_entity(o)
                and o.dxf.get("layer", "") not in (POCKET_LAYER, "TROCOIDAL")
                and o.dxftype() in ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE")]
        conts = closed_contours(ents)
        mine = [c for c in conts if any(o is e for o in c[0])]
        if not mine:
            self.set_status("Pocket: conturul atins nu este inchis (sau are ramificatii) – inchideti-l intai")
            return
        from shapely.geometry import Polygon
        from shapely.validation import make_valid
        polys = [make_valid(Polygon(c[1])) for c in conts]
        # daca elementul atins face parte din mai multe contururi (ex. polilinie cu arce), alegem cel mai mare
        oi = max((conts.index(c) for c in mine), key=lambda i: polys[i].area)
        outer, P0 = conts[oi], polys[oi]
        isl = []
        for i, (c, P) in enumerate(zip(conts, polys)):
            if i == oi or P.area >= P0.area or not P0.contains(P.representative_point()):
                continue
            if not P0.buffer(1e-6).contains(P):
                continue
            isl.append((i, P))
        # doar primul nivel: o insula aflata in alta insula este in material plin (se ignora)
        top = [(i, P) for i, P in isl if not any(j != i and Q.area > P.area and Q.contains(P.representative_point())
                                                 for j, Q in isl)]
        islands = [conts[i] for i, _ in top]
        self.set_status(f"Pocket: contur exterior ales, {len(islands)} insule. Completati fereastra.")
        self.pocket_dialog = PocketDialog(self, outer, islands)

    def troc_click(self, x, y):
        if getattr(self, "troc_dialog", None):
            self.troc_dialog.lift()
            return
        tp = (POCKET_LAYER, TROC_LAYER)
        e = self.pick_entity(x, y, types=("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE"),
                             filt=lambda o: is_profile_entity(o) and o.dxf.get("layer", "") not in tp)
        if e is None:
            self.set_status("Frezare trocoidala: click pe profilul de urmarit")
            return
        if e.dxftype() == "CIRCLE":
            ring = circle_ring((e.dxf.center.x, e.dxf.center.y), e.dxf.radius)
            self.troc_dialog = TrocDialog(self, [e], None, True, circle=ring)
            return
        ents = chain_of(e, [o for o in self.doc.modelspace() if is_profile_entity(o)
                            and o.dxf.get("layer", "") not in tp and o.dxftype() in ("LINE", "ARC", "LWPOLYLINE",
                                                                                     "POLYLINE")])
        prims = [P for o in ents for P in ent_prims(o)]
        res = order_segments(prims)
        if res is None:
            ents, prims = [e], ent_prims(e)
            res = order_segments(prims)
            if res is None:
                self.set_status("Frezare trocoidala: profilul are ramificatii - alegeti un profil simplu")
                return
        segs, closed = res
        self.set_status(f"Frezare trocoidala: profil {'inchis' if closed else 'deschis'} din {len(ents)} elemente. "
                        "Completati fereastra.")
        self.troc_dialog = TrocDialog(self, ents, segs, closed)

    def add_toolpath(self, path, layer, color, msg):
        if layer not in self.doc.layers:
            self.doc.layers.add(layer, color=color)
        typ = "LWPOLYLINE" if self.doc.dxfversion > "AC1009" else "POLYLINE"
        pts = [(x, y, 0.0) for x, y in path]
        self.replace_entities([], [(("POLY", typ, pts, False), {"layer": layer})], msg + ".  Ctrl+Z = anuleaza")

    def add_pocket(self, res, D, st, sk):
        if POCKET_LAYER not in self.doc.layers:
            self.doc.layers.add(POCKET_LAYER, color=3)
        at = {"layer": POCKET_LAYER}
        typ = "LWPOLYLINE" if self.doc.dxfversion > "AC1009" else "POLYLINE"
        items = []
        for pth in res["paths"]:
            if len(pth) == 1:
                pth = [pth[0], pth[0]]
            items.append((("POLY", typ, [(x, y, 0.0) for x, y in pth], False), at))
        self.replace_entities([], items,
                              f"Pocket Ø{D:g}, pas {st:g}, adaos {sk:g}: {len(items)} polilinii deschise pe stratul "
                              f"{POCKET_LAYER}, {res['length']:.1f} mm"
                              + (", material curatat total" if res["cleared"] else
                                 f", RAMAN {res['residual_area']:.2f} mm² necuratati") + ".  Ctrl+Z = anuleaza")

    # ---- prelungire
    def _ext_pick(self, x, y):
        """Element atins -> (entitate, index primitiva, capat 's'/'e', primitiva) sau mesaj / None."""
        e = self.pick_entity(x, y, types=("LINE", "ARC", "LWPOLYLINE", "POLYLINE"),
                             filt=lambda o: is_profile_entity(o) or is_cons_entity(o))
        if e is None:
            return None
        prims = ent_prims(e)
        if not prims:
            return None
        k = min(range(len(prims)), key=lambda i: prim_dist(prims[i], (x, y)))
        P = prims[k]
        if P[0] == "A" and P[5]:
            return "un cerc intreg nu are capete de prelungit"
        if e.dxftype() in ("LWPOLYLINE", "POLYLINE"):
            closed = e.closed if e.dxftype() == "LWPOLYLINE" else e.is_closed
            if closed:
                return "polilinia e inchisa – nu are capete de prelungit"
            if len(prims) > 1 and k not in (0, len(prims) - 1):
                return "la o polilinie se prelungesc doar primul si ultimul segment (click langa capatul ei)"
            if len(prims) == 1:
                end = "s" if math.dist(_end_pt(P, "s"), (x, y)) <= math.dist(_end_pt(P, "e"), (x, y)) else "e"
            else:
                # capatul liber al segmentului de la margine (orientarea primitivei poate fi oricare)
                nb = prims[1] if k == 0 else prims[-2]
                ends_nb = [_end_pt(nb, "s"), _end_pt(nb, "e")]
                end = "e" if any(math.dist(_end_pt(P, "s"), q) < 1e-6 for q in ends_nb) else "s"
        else:
            end = "s" if math.dist(_end_pt(P, "s"), (x, y)) <= math.dist(_end_pt(P, "e"), (x, y)) else "e"
        return e, k, end, P

    def _ext_to_boundary(self, e1, k1, end1, P1, xy):
        """Capatul ales al lui P1 prelungit pana la elementul limita de langa xy: orice geometrie (contur,
        cerc, arc, polilinie inchisa, elemente de constructie, linii infinite, axe, filet). -> plan / mesaj / None"""
        b = self.pick_entity(*xy, types=GEOM_TYPES + INF_TYPES,
                             filt=lambda o: o.dxf.get("layer", "0").upper() not in ("COTE", "TABEL", "TABEL_GAURI"))
        if b is None or b is e1:
            return None
        try:
            if b.dxftype() in INF_TYPES:
                P = inf_prim(b, cons_box(self.doc, [_end_pt(P1, "s"), _end_pt(P1, "e")]))
                bprims = [P] if P else []
            else:
                bprims = ent_prims(b)
        except Exception:
            return None
        if not bprims:
            return None
        res = extend_to(P1, end1, bprims)
        if isinstance(res, str):
            return res
        return [(e1, k1, res[0])], res[1]

    def _ext_plan(self, second_xy):
        """Rezultatul operatiei cu prima alegere din self.picks si al doilea click / cursor."""
        m = self.mode.get()
        e1, k1, end1, P1 = self.picks[0][:4]
        if m == "extend":
            return self._ext_to_boundary(e1, k1, end1, P1, second_xy)
        r2 = self._ext_pick(*second_xy)
        if isinstance(r2, str) or r2 is None:
            # cerc intreg, polilinie inchisa, linie infinita, alt strat: al doilea element ramane cum e,
            # primul se prelungeste pana la el (ca la Prelungire)
            res = self._ext_to_boundary(e1, k1, end1, P1, second_xy)
            return r2 if res is None else res
        e2, k2, end2, P2 = r2
        if e2 is e1 and k2 == k1:
            return None
        res = extend_pair(P1, self.picks[0][4], P2, second_xy)
        if isinstance(res, str):
            return res
        return [(e1, k1, res[0]), (e2, k2, res[1])], res[2]

    def extend_click(self, x, y):
        m = self.mode.get()
        if not self.picks:
            r = self._ext_pick(x, y)
            if r is None:
                self.set_status("Prelungire: click pe o linie, un arc sau capatul unei polilinii deschise")
                return
            if isinstance(r, str):
                self.set_status("Prelungire: " + r)
                return
            self.picks = [r + ((x, y),)]
            self.set_status("Prelungire: element ales (portocaliu). Click pe elementul limita"
                            if m == "extend" else
                            "Prelungire la intersectie: click pe al doilea element, langa capatul de prelungit")
            self.update_preview()
            return
        plan = self._ext_plan((x, y))
        if plan is None:
            self.set_status("Click pe " + ("elementul limita" if m == "extend" else "al doilea element"))
            return
        if isinstance(plan, str):
            self.set_status("Prelungire: " + plan)
            return
        changes, X = plan
        self.picks = []
        by_ent = {}
        for e, k, P in changes:
            by_ent.setdefault(id(e), (e, {}))[1][k] = P
        removed, items = [], []
        for e, ks in by_ent.values():
            prims = ent_prims(e)
            for k, P in ks.items():
                prims[k] = P
            removed.append(e)
            items += chain_items(prims_to_chains(prims), e.dxftype(), ent_attribs(e))
        self.replace_entities(removed, items,
                              f"Prelungit pana in X={X[0]:.6f} Y={X[1]:.6f}.  Ctrl+Z = anuleaza.  "
                              + MODE_HINT[m])

    # ---- cercuri tangente la linii
    def save_menu(self, w):
        mnu = tk.Menu(self, tearoff=0)
        mnu.add_command(label="Salveaza ca… (fisier DXF oriunde pe disc)", command=self.save_as)
        mnu.add_separator()
        mnu.add_command(label="Conversie PLD -> DXF (toate fisierele .pld dintr-un folder)…",
                        command=self.convert_pld_folder)
        mnu.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())

    def circle_menu(self, w):
        mnu = tk.Menu(self, tearoff=0)
        for lbl, m, txt in CIRCLE_KINDS:
            mnu.add_command(label=txt, command=lambda lbl=lbl, m=m: self.set_circle_kind(m, lbl))
        mnu.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())

    def set_circle_kind(self, m, lbl=None):
        lbl = lbl or next(l for l, k, _ in CIRCLE_KINDS if k == m)
        self.circ_btn.configure(text=lbl, value=m)
        self.mode.set(m)
        self.on_mode()

    def slot_menu(self, w):
        mnu = tk.Menu(self, tearoff=0)
        for lbl, m, txt in SLOT_KINDS:
            mnu.add_command(label=txt, command=lambda lbl=lbl, m=m: self.set_slot_kind(m, lbl))
        mnu.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())

    def set_slot_kind(self, m, lbl=None):
        lbl = lbl or next(l for l, k, _ in SLOT_KINDS if k == m)
        self.slot_btn.configure(text=lbl, value=m)
        self.mode.set(m)
        self.on_mode()

    def slot_verts(self, m, p, w):
        """Varfurile canalului din punctele date (2 la drept, 3 la cerc) si latimea w."""
        if m == "slot":
            return slot_straight(p[0], p[1], w)
        c, s, e = p[:3]
        R = math.dist(c, s)
        if R < 1e-9:
            return "inceputul axei coincide cu centrul"
        a1 = math.degrees(math.atan2(s[1] - c[1], s[0] - c[0]))
        a2 = math.degrees(math.atan2(e[1] - c[1], e[0] - c[0]))
        return slot_arc(c, R, a1, a2, w)

    def slot_width_from(self, m, p, q):
        """Latimea data de un click pe marginea canalului."""
        if m == "slot":
            return 2 * prim_dist(("L", p[0], p[1]), q)
        return 2 * abs(math.dist(p[0], q) - math.dist(p[0], p[1]))

    def finish_slot(self, m, w):
        p = self.picks
        v = self.slot_verts(m, p, w)
        if isinstance(v, str):
            self.set_status("Canal: " + v + "  – dati alta latime")
            return False
        self.picks = []
        self.add_entity(self.doc.modelspace().add_lwpolyline(v, format="xyb", close=True))
        if m == "slot":
            info = f"L intre centre = {math.dist(p[0], p[1]):.6f}, L total = {math.dist(p[0], p[1]) + w:.6f}"
        else:
            c, s, e = p[:3]
            a1 = math.degrees(math.atan2(s[1] - c[1], s[0] - c[0]))
            a2 = math.degrees(math.atan2(e[1] - c[1], e[0] - c[0]))
            info = (f"centru ({c[0]:.6f}; {c[1]:.6f}), R axa = {math.dist(c, s):.6f}, "
                    f"unghi {a1 % 360:.4f}° → {a2 % 360:.4f}° ({(a2 - a1) % 360:.4f}°)")
        self.set_status(f"Canal latime {w:g}: {info}.  " + MODE_HINT[m])
        self.update_preview()
        return True

    def pick_line_prim(self, x, y, px=12, excl=()):
        """Segmentul de dreapta (din LINE / polilinie) cel mai apropiat de click -> (A, B) sau None."""
        best, bd = None, self.px_tol(px)
        for e in self.doc.modelspace():
            if e.dxftype() not in ("LINE", "LWPOLYLINE", "POLYLINE") or id(e) in excl:
                continue
            try:
                prims = ent_prims(e)
            except Exception:
                continue
            for P in prims:
                if P[0] == "L":
                    d = prim_dist(P, (x, y))
                    if d <= bd:
                        best, bd = (tuple(P[1][:2]), tuple(P[2][:2])), d
        return best

    def tcircle_click(self, x, y):
        m = self.mode.get()
        if getattr(self, "tc_dialog", None):
            return
        L = self.pick_line_prim(x, y)
        if L is None:
            self.set_status("Click pe o linie (sau pe o latura dreapta a unei polilinii)")
            return
        if any(abs(math.dist(L[0], q[0][0]) + math.dist(L[1], q[0][1])) < 1e-9 for q in self.picks):
            self.set_status("Linia e deja aleasa – click pe alta linie")
            return
        self.picks.append((L, (x, y)))
        need = 2 if m == "circ2t" else 3
        if len(self.picks) < need:
            self.set_status(f"{'Cerc tangent la 2 linii' if need == 2 else 'Cerc tangent la 3 linii'}: "
                            f"linia {len(self.picks)} aleasa; click pe linia {len(self.picks) + 1} "
                            "(langa locul tangentei)")
            self.update_preview()
            return
        Ls, ks = [q[0] for q in self.picks], [q[1] for q in self.picks]
        self.picks = []
        self._preview.set_data([], [])
        if m == "circ2t":
            self.tc_dialog = TanCircleDialog(self, Ls[0], Ls[1], ks[0], ks[1])
            return
        res = circle_3lines(*Ls, *ks)
        if isinstance(res, str):
            self.set_status("Cerc tangent la 3 linii: " + res)
            return
        c, r, tps = res
        self.add_entity(self.doc.modelspace().add_circle(c, r))
        self.set_status(f"Cerc tangent la 3 linii: centru ({c[0]:.6f}; {c[1]:.6f}), R = {r:.6f}, "
                        f"Ø = {2 * r:.6f}.  " + MODE_HINT["circ3t"])

    def tangent_item(self, x, y):
        """Cerc atins (centru, raza, punct click) sau punct liber (cu agatare)."""
        circ = self.nearest_circle(x, y)
        if circ:
            return (circ[0], circ[1]), circ[2], (x, y)
        sx, sy, _ = self.snap_point(x, y)
        return (sx, sy), 0.0, (sx, sy)

    def tangent_click(self, x, y):
        item = self.tangent_item(x, y)
        if not self.picks and item[1] == 0:
            self.set_status("Tangenta: click pe conturul unui cerc/arc (sau pe un punct, daca al doilea e cerc)")
        self.picks.append(item)
        if len(self.picks) < 2:
            side = "cerc" if item[1] > 0 else "punct"
            self.set_status(f"Tangenta: primul {side} ales. Mergeti pe al doilea cerc – tangenta se vede "
                            "in timp real; click pe partea dorita")
            return
        (c1, r1, k1), (c2, r2, k2) = self.picks
        self.picks = []
        if r1 == 0 and r2 == 0:
            self.set_status("Tangenta: cel putin unul trebuie sa fie cerc/arc")
            return
        res = choose_tangent(c1, r1, k1, c2, r2, k2)
        if not res:
            self.set_status("Tangenta imposibila (punctul e in interiorul cercului / cercuri concentrice)")
            return
        t1, t2 = res
        self.add_entity(self.doc.modelspace().add_line(t1, t2))
        self.set_status(f"Tangenta: ({t1[0]:.6f}; {t1[1]:.6f}) → ({t2[0]:.6f}; {t2[1]:.6f}),  "
                        f"L = {math.dist(t1, t2):.6f}")

    def cursor_point(self, m, x, y):
        """Punctul efectiv: agatare pe puncte, apoi orto (daca nu s-a agatat)."""
        if m in DRAW_MODES or len(self.picks) < 2:
            x, y, snapped = self.snap_point(x, y)
        else:
            snapped = False
        no_ortho = m == "slotarc" or (m == "slot" and len(self.picks) >= 2)
        if snapped is not True and m in DRAW_MODES and m not in PICK_TOOLS and self.ortho.get() and self.picks \
                and not no_ortho:
            lx, ly = self.picks[-1]
            if abs(x - lx) >= abs(y - ly):
                y = ly
            else:
                x = lx
        return x, y, snapped

    def add_point(self, m, x, y):
        """Un punct dat (click sau tastat) pentru instrumentul curent."""
        if m in DIM_LINEAR:
            self.picks.append((x, y))
            if len(self.picks) == 1:
                self.set_status(MODE_HINT[m].split(" (sau")[0].replace("primul punct", "al doilea punct"))
            elif len(self.picks) == 2:
                self.set_status("Click pentru pozitia liniei de cota (Esc = renunta)")
            else:
                self.create_linear(m, *self.picks)
                self.picks = []
                self.set_status(MODE_HINT[m])
            return
        if m in SEL_TOOLS:
            self.xform_point(x, y)
            return
        if m not in DRAW_MODES or m in PICK_TOOLS:
            return
        msp = self.doc.modelspace()
        if m == "point":
            if self.doc.header.get("$PDMODE", 0) in (0, 1):
                self.doc.header["$PDMODE"] = 34          # cerc cu cruce – vizibil
                self.doc.header["$PDSIZE"] = 2.0
            self.add_entity(msp.add_point((x, y)))
            self.set_status(f"Punct ({x:.6f}; {y:.6f}) adaugat. " + MODE_HINT["point"])
            return
        if m in ("slot", "slotarc") and len(self.picks) == (2 if m == "slot" else 3):
            w = self.slot_width_from(m, self.picks, (x, y))
            self.finish_slot(m, w)
            return
        if m in ("slot", "slotarc") and self.picks and math.dist(self.picks[-1], (x, y)) < 1e-9:
            self.set_status("Punctul coincide cu cel anterior")
            return
        self.picks.append((x, y))
        p = self.picks
        try:
            if m == "line" and len(p) == 2:
                if math.dist(p[0], p[1]) > 1e-12:
                    self.add_entity(msp.add_line(p[0], p[1]))
                    self.set_status(f"Linie ({p[0][0]:.6f}; {p[0][1]:.6f}) → ({p[1][0]:.6f}; {p[1][1]:.6f}), "
                                    f"L = {math.dist(p[0], p[1]):.6f}")
                self.picks = []
                self.update_preview()
                return
            elif m == "rect" and len(p) == 2:
                (x1, y1), (x2, y2) = p
                if abs(x2 - x1) > 1e-12 and abs(y2 - y1) > 1e-12:
                    self.add_entity(msp.add_lwpolyline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], close=True))
                self.picks = []
            elif m == "circle" and len(p) == 2:
                r = math.dist(p[0], p[1])
                if r > 1e-12:
                    self.add_entity(msp.add_circle(p[0], r))
                self.picks = []
            elif m == "arc3" and len(p) == 3:
                arc = arc_3p(*p)
                if arc:
                    c, r, a1, a2 = arc
                    self.add_entity(msp.add_arc(c, r, a1, a2))
                else:
                    self.set_status("Punctele sunt coliniare – arc anulat")
                self.picks = []
        except Exception as ex:
            messagebox.showerror("Eroare desenare", str(ex))
            self.picks = []
        n = len(self.picks)
        k = n if m in ("slot", "slotarc") else min(n, 2) if m == "arc3" else min(n, 1)
        self.set_status(NEXT_HINT.get((m, k), MODE_HINT[m]))
        self.update_preview()

    def finish_pline(self, close=False):
        p = self.picks
        if len(p) >= 2:
            self.add_entity(self.doc.modelspace().add_lwpolyline(p, close=close and len(p) >= 3))
        self.picks = []
        self.set_status(MODE_HINT["pline"])
        self.update_preview()

    def add_entity(self, e):
        self.added_dims.append(e)
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()

    def erase_at(self, x, y):
        """Sterge obiectul cel mai apropiat de click (se poate anula)."""
        best = self.pick_entity(x, y)
        if best is None:
            self.set_status("Niciun obiect aici – click mai aproape de linie")
            return
        self.replace_entities([best], [], f"Sters: {best.dxftype()}  (Ctrl+Z = anuleaza)")

    def box_entities(self, p0, p1):
        """Obiectele din fereastra trasa de la p0 la p1: stanga->dreapta = doar cele cuprinse complet;
        dreapta->stanga = si cele atinse (intersectate). Toate tipurile: contur, cote, texte, constructie."""
        from shapely.geometry import box as sbox, LineString, Point
        x0, x1 = sorted((p0[0], p1[0]))
        y0, y1 = sorted((p0[1], p1[1]))
        B = sbox(x0, y0, x1, y1)
        crossing = p1[0] < p0[0]
        out = []
        for e in self.doc.modelspace():
            try:
                t = e.dxftype()
                if t in INF_TYPES:                        # infinita: niciodata cuprinsa complet
                    if crossing and inf_prim(e, (x0, y0, x1, y1)):
                        out.append(e)
                    continue
                prims = ent_prims(e) if t in GEOM_TYPES else []
                if prims:
                    xs, ys = [], []
                    for P in prims:
                        u, v = prim_xy(P, 24)
                        xs += list(u)
                        ys += list(v)
                    if crossing:
                        ok = (LineString(list(zip(xs, ys))) if len(xs) > 1 else Point(xs[0], ys[0])).intersects(B)
                    else:
                        ok = min(xs) >= x0 and max(xs) <= x1 and min(ys) >= y0 and max(ys) <= y1
                else:                                     # cote, texte, tabele: dupa dreptunghiul lor
                    bb = bbox.extents([e])
                    if not bb.has_data:
                        continue
                    a0, b0, a1, b1 = bb.extmin.x, bb.extmin.y, bb.extmax.x, bb.extmax.y
                    if crossing:
                        ok = a0 <= x1 and a1 >= x0 and b0 <= y1 and b1 >= y0
                    else:
                        ok = a0 >= x0 and a1 <= x1 and b0 >= y0 and b1 <= y1
            except Exception:
                continue
            if ok:
                out.append(e)
        return out, crossing

    def erase_box(self, p0, p1):
        """Sterge tot ce prinde fereastra (se poate anula cu Ctrl+Z)."""
        ents, crossing = self.box_entities(p0, p1)
        how = "fereastra cu intersectie" if crossing else "fereastra completa"
        if not ents:
            self.set_status(f"Sterge: nimic in {how}. " + MODE_HINT["erase"])
            return
        self.sel = [e for e in self.sel if e not in ents]
        self.replace_entities(ents, [], f"Sterse {len(ents)} obiecte ({how}).  Ctrl+Z = anuleaza")

    def on_input(self):
        self._on_input()
        self.di.sync()

    def _on_input(self):
        """Coordonate tastate: x;y  @dx;dy  @L<unghi  L<unghi  numar  d+diametru  C"""
        s = self.cmd.get().strip().replace(" ", "")
        self.cmd.set("")
        m = self.mode.get()
        if self.doc is None:
            return
        if m == "wincopy":
            self.wincopy_input(s)
            return
        if m not in DRAW_MODES and m not in DIM_LINEAR:
            self.set_status("Alegeti intai un instrument de desenare sau de cotare")
            return
        if s == "":
            if m == "bisect" and self.bis:
                self.finish_bisect(self.bis[2])
            elif m == "fillet" and self.fcorner and self.fillet_r is not None:
                self.apply_fillet(self.fillet_r)
            elif m == "pline":
                self.finish_pline()
            elif m in SEL_TOOLS and self.xphase == "select":
                self.finish_selection()
            return
        if s.upper() in ("C", "I"):
            if m == "pline":
                self.finish_pline(close=True)
            return
        if m in SEL_TOOLS and self.xphase == "select":
            if s.upper() == "T":
                self.select_all_entities()
                self.finish_selection()
            else:
                self.set_status("Selectie: click pe obiecte, T = toate, Enter = gata")
            return
        if m in ("fillet", "chamfer") or (m == "rotcopy" and self.xphase == "angle"):
            try:
                vals = [calc(p) for p in s.split(";") if p.strip()]
                if not vals:
                    raise ValueError("valoare lipsa")
            except ValueError as ex:
                self.set_status(f"Valoare invalida „{s}”: {ex}")
                return
            if m == "fillet":
                if vals[0] < 0:
                    self.set_status("Raza trebuie ≥ 0")
                    return
                self.fillet_r, self.picks = vals[0], []
                if self.fcorner:
                    self.apply_fillet(vals[0])
                else:
                    self.set_status(f"Racordare R{vals[0]:g}: click pe coltul de rotunjit")
            elif m == "chamfer":
                d1 = vals[0]
                d2 = vals[1] if len(vals) > 1 else d1
                if d1 < 0 or d2 < 0:
                    self.set_status("Distantele trebuie ≥ 0")
                    return
                self.chamfer_d, self.picks = (d1, d2), []
                self.set_status(f"Chamfer {d1:g} × {d2:g}: click pe prima linie (distanta {d1:g}), "
                                f"apoi pe a doua ({d2:g})")
            else:
                ang = vals[0]
                cnt = int(round(vals[1])) if len(vals) > 1 else 1
                if cnt < 0 or cnt > 1000:
                    self.set_status("Numar de copii intre 0 si 1000")
                    return
                self.do_rotcopy(ang, cnt)
            return
        if m == "bisect":
            if not self.bis:
                self.set_status("Bisectoare: alegeti intai cele doua linii (click pe ele)")
                return
            try:
                self.finish_bisect(self.bis[2] if s == "" else calc(s))
            except ValueError:
                self.set_status(f"Bisectoare: lungime invalida „{s}”")
            return
        if m == "join":
            if s.upper() == "T":
                self.join_all()
                return
            try:
                v = calc(s)
                if v < 0 or v > 10:
                    raise ValueError
            except ValueError:
                self.set_status(f"Uneste: toleranta invalida „{s}” (intre 0 si 10 mm; T = uneste tot desenul)")
                return
            self.join_tol = max(v, 1e-6)
            self.set_status(f"Uneste: capetele aflate la cel mult {v:g} mm se unesc. Click pe un element "
                            "(sau T + Enter = tot desenul)")
            return
        if m == "offset":
            # simetric (ambele parti): s5, S5, ±5 sau +-5
            sym = False
            for pre in ("±", "+-", "s", "S"):
                if s.startswith(pre):
                    sym, s = True, s[len(pre):]
                    break
            try:
                v = calc(s)
                if abs(v) < 1e-12:
                    raise ValueError
            except ValueError:
                self.set_status(f"Offset: distanta invalida „{s}” (ex. 5 = spre exterior, -5 = spre interior, "
                                "s5 = simetric, ambele parti)")
                return
            if sym:
                v = abs(v)
            self.offset_dist, self.offset_sym, self.offset_sel = v, sym, None
            self.set_status(f"Offset {self.offset_txt()}: click pe conturul de copiat (se vede in timp real)")
            return
        if m == "coinc":
            co = self.co
            if not co or co["kind"] == "line":
                self.set_status("Coincidenta: " + ("click pe dreapta tinta" if co else
                                                   "click intai pe un punct, o dreapta sau un arc al piesei"))
                return
            try:
                rel = s.startswith("@")
                body = s[1:] if rel else s
                nrep = 1
                if self.co_copy and "*" in body:
                    body, nn = body.rsplit("*", 1)
                    nrep = int(calc(nn))
                    if nrep < 1 or nrep > 1000 or not rel:
                        raise ValueError
                parts = body.split(";") if ";" in body else body.split(",")
                if len(parts) != 2:
                    raise ValueError
                T = (calc(parts[0]), calc(parts[1]))
                if rel:
                    B = co.get("last", co["src"]) if self.co_copy else co["src"]
                    T = (B[0] + T[0], B[1] + T[1])
            except ValueError:
                self.set_status(f"Coincidenta: punct invalid „{s}” (X;Y sau @dX;dY"
                                + (", @dX;dY*N = N copii" if self.co_copy else "") + ")")
                return
            if nrep > 1:
                from ezdxf.math import Matrix44
                B, S = co.get("last", co["src"]), co["src"]
                ddx, ddy = T[0] - B[0], T[1] - B[1]
                mt = [Matrix44.translate(B[0] - S[0] + k * ddx, B[1] - S[1] + k * ddy, 0) for k in range(1, nrep + 1)]
                co["last"] = (B[0] + nrep * ddx, B[1] + nrep * ddy)
                self.coinc_copies(mt, f"Copiere: {nrep} copii puse la pas dX = {ddx:.6f}, dY = {ddy:.6f}")
                return
            self.coinc_to_point(T)
            return
        if m in PICK_TOOLS and not (m in SEL_TOOLS and self.xphase in ("p1", "p2", "center")):
            self.set_status("Acest instrument lucreaza prin click pe obiecte")
            return
        if m in ("slot", "slotarc") and len(self.picks) == (2 if m == "slot" else 3):
            try:
                w = calc(s)
            except ValueError:
                self.set_status(f"Canal: latime invalida „{s}”")
                return
            self.finish_slot(m, w)
            return
        if m == "slotarc" and len(self.picks) == 2 and not s.startswith("@") and ";" not in s and "," not in s:
            # sfarsitul axei dat prin unghi: „<90” = unghiul absolut, „90” = unghiul parcurs de la inceput
            try:
                c, st = self.picks
                R = math.dist(c, st)
                if s.startswith("<"):
                    a = calc(s[1:])
                else:
                    a = math.degrees(math.atan2(st[1] - c[1], st[0] - c[0])) + calc(s)
            except ValueError:
                self.set_status(f"Canal pe cerc: unghi invalid „{s}”")
                return
            self.add_point(m, *polar(c[0], c[1], R, a))
            return
        try:
            last = self.picks[-1] if self.picks else (0.0, 0.0)
            rel = s.startswith("@")
            body = s[1:] if rel else s
            diam = body[:1].lower() == "d" and m == "circle"
            if diam:
                body = body[1:]
            num = calc          # permite si calcule: @100-2*7,5;0
            expect_number = m == "circle" and len(self.picks) == 1
            if "<" in body:
                L, a = body.split("<")
                bx, by = last if rel else (0.0, 0.0)
                pt = polar(bx, by, num(L), num(a))
            elif not expect_number and (";" in body or "," in body):
                # „x;y” (virgula poate fi zecimala) sau „x,y” (zecimale cu punct)
                parts = body.split(";") if ";" in body else body.split(",")
                if len(parts) != 2:
                    raise ValueError("format X;Y")
                pt = (num(parts[0]), num(parts[1]))
                if rel:
                    pt = (last[0] + pt[0], last[1] + pt[1])
            else:
                v = num(body)
                if m == "circle" and len(self.picks) == 1:
                    r = v / 2 if diam else v
                    pt = (last[0] + r, last[1])
                elif self.picks and (m in ("line", "pline", "slot") or (m == "slotarc" and len(self.picks) == 1)):
                    cx, cy = self._cursor
                    dx, dy = cx - last[0], cy - last[1]
                    if self.ortho.get():
                        dx, dy = (dx, 0) if abs(dx) >= abs(dy) else (0, dy)
                    L = math.hypot(dx, dy)
                    if L < 1e-12:
                        dx, dy, L = 1.0, 0.0, 1.0
                    pt = (last[0] + v * dx / L, last[1] + v * dy / L)
                else:
                    raise ValueError("numar singur – dati coordonate X;Y")
        except Exception as ex:
            self.set_status(f"Intrare invalida „{s}”: {ex}")
            return
        self.add_point(m, *pt)

    def on_release(self, ev):
        self._pan = None
        sd_ = getattr(self, "_sd", None)
        if sd_ and ev.button == 1 and not sd_["carry"]:
            if ev.x is not None and math.hypot(ev.x - sd_["px"][0], ev.y - sd_["px"][1]) >= 5:
                self.stretch_finish(sd_["cur"])          # tras cu mouse-ul apasat
            else:
                sd_["carry"] = True                        # click simplu: capatul urmeaza mouse-ul
                self.set_status("Intindere: mutati mouse-ul (piesa se previzualizeaza), click = gata; sau tastati "
                                "valoarea + Enter.  Esc = renunta")
            return
        rd = getattr(self, "_rdrag", None)
        if rd and ev.button == 1:
            self._rdrag = None
            if rd[0].winfo_exists():
                rd[0].rect_drop()
            return
        td = getattr(self, "_tdrag", None)
        if td and not td["carry"] and ev.button == 1:
            if ev.x is not None and ev.xdata is not None and math.hypot(ev.x - td["px"][0], ev.y - td["px"][1]) >= 5:
                self.table_drop(ev.xdata, ev.ydata)          # tras cu mouse-ul apasat
            else:
                td["carry"] = True                          # click simplu: tabelul urmeaza mouse-ul
                self.set_status("Tabel: mutati mouse-ul si dati click unde sa ajunga (Esc = renunta)")
            return
        box, self._jbox = getattr(self, "_jbox", None), None
        end = None
        if box and ev.button == 1 and ev.x is not None:
            # eliberat si in afara desenului: punctul se calculeaza din pixeli (fereastra ramane fereastra)
            end = (ev.xdata, ev.ydata) if ev.xdata is not None else \
                tuple(self.ax.transData.inverted().transform((ev.x, ev.y)))
        drag = end is not None and math.hypot(ev.x - box[2], ev.y - box[3]) >= 6
        tp = getattr(self, "thread_place", None)
        if box and tp and tp["kind"] == "box" and ev.button == 1:
            if not tp["dlg"].winfo_exists():
                self.thread_place = None
            elif drag:
                tp["dlg"].place_box(box[:2], end)
            else:
                x, y, _ = self.snap_point(box[0], box[1])
                tp["dlg"].place_points([(x, y)])
            self.update_preview()
            return
        if box and self.mode.get() == "join" and ev.button == 1:
            if not drag:
                self.join_click(box[0], box[1])           # click simplu
            else:
                self.join_box(box[:2], end)
            self.update_preview()
        elif box and self.mode.get() == "erase" and ev.button == 1:
            if not drag:
                self.erase_at(box[0], box[1])             # click simplu = obiectul atins
            else:
                self.erase_box(box[:2], end)
            self.update_preview()
        elif box and self.mode.get() == "wincopy" and ev.button == 1:
            if not drag:
                e = self.pick_entity(box[0], box[1])      # click simplu = obiectul atins
                self.wincopy_select([e] if e is not None else [], "obiectul atins")
            else:
                ents, crossing = self.box_entities(box[:2], end)
                self.wincopy_select(ents, "fereastra cu intersectie" if crossing else "fereastra completa")
            self.update_preview()

    def on_motion(self, ev):
        if self._pan and ev.x is not None:
            x0, y0, xl, yl = self._pan
            bb = self.ax.get_window_extent()
            dx = (ev.x - x0) * (xl[1] - xl[0]) / bb.width
            dy = (ev.y - y0) * (yl[1] - yl[0]) / bb.height
            self.ax.set_xlim(xl[0] - dx, xl[1] - dx)
            self.ax.set_ylim(yl[0] - dy, yl[1] - dy)
            self.canvas.draw_idle()
            return
        if ev.inaxes != self.ax or ev.xdata is None or self.doc is None:
            return
        rd = getattr(self, "_rdrag", None)
        if rd:                                                # tragerea semifabricatului (Frezare)
            if not rd[0].winfo_exists():
                self._rdrag = None
                return
            x, y, sn = self.snap_point(ev.xdata, ev.ydata)
            if not sn:
                x, y = round(x, 1), round(y, 1)
            rd[0].rect_drag(rd[1], x, y)
            return
        if getattr(self, "_sd", None):                      # intindere: capatul cotei urmeaza mouse-ul
            self.stretch_motion(ev)
            return
        self._rect_cursor(ev)
        if getattr(self, "_tdrag", None):
            self.table_preview(ev.xdata, ev.ydata)
            return
        if self.snap.get():
            self._touch_circle(ev.xdata, ev.ydata)
        self._ensure_overlay()
        was_ = self._prop_lbl.get_visible()
        pr_ = self.hover_props(ev.xdata, ev.ydata)
        m = self.mode.get()
        if not m:
            self.set_status(f"X = {ev.xdata:.6f}   Y = {ev.ydata:.6f}"
                            + (f"   |   {pr_.replace(chr(10), '   ')}" if pr_ else ""))
            if pr_ or was_:
                self._blit_overlay()
            return
        if m in ("diam", "rad", "angle", "erase", "trim", "offset", "fillet", "chamfer", "circ2t", "circ3t",
                 "extend", "extend2", "pocket", "troc", "join", "bisect") or \
                (m in SEL_TOOLS and self.xphase in ("select", "angle")):
            x, y, snapped = ev.xdata, ev.ydata, False
        elif m in SEL_TOOLS:
            x, y, snapped = self.snap_point(ev.xdata, ev.ydata)
        else:
            x, y, snapped = self.cursor_point(m, ev.xdata, ev.ydata)
        self._cursor_free = (x, y)
        self.di.sync()
        self.di.update_live(x, y)
        x, y = self.di.apply(x, y)
        self.di.follow_mouse(ev)
        self._cursor = (x, y)
        self._raw_cursor = (ev.xdata, ev.ydata)
        kind = getattr(self, "_snap_kind", None) if snapped is True else None
        tag = (f"  [{kind} = {SNAP_NAME.get(kind, kind)}]" if kind else
               "  [nod grila]" if snapped == "grid" else "  [agatat]" if snapped else "")
        self.set_status(f"{self.status.cget('text').split('   |')[0]}   |  X = {x:.6f}  Y = {y:.6f}" + tag)
        self._ensure_overlay()
        self._marker.set_data([x] if snapped else [], [y] if snapped else [])
        self._marker.set_marker(SNAP_MARK.get(kind, "s") if kind else "s")
        self._snap_lbl.set_visible(bool(snapped))
        if snapped:
            self._snap_lbl.xy = (x, y)
            self._snap_lbl.set_text(kind if kind else "Grila")
        self.update_preview(draw=False)
        self._blit_overlay()

    def _rect_cursor(self, ev):
        """Cursorul de redimensionare pe marginile semifabricatului din fereastra Frezare."""
        md = getattr(self, "mill_dialog", None)
        h = md.rect_hit(ev.x, ev.y) if md is not None else None
        cur = ("" if not h else "fleur" if h["move"] else "sizing" if h["hx"] and h["hy"] else
               "sb_h_double_arrow" if h["hx"] else "sb_v_double_arrow")
        if cur != getattr(self, "_rcur", ""):
            self._rcur = cur
            try:
                self.canvas.get_tk_widget().configure(cursor=cur)
            except Exception:
                pass

    def _ensure_overlay(self):
        if self._marker is None:
            (self._marker,) = self.ax.plot([], [], "s", ms=9, mfc="none", mec="#00a000", mew=1.5, zorder=1e6)
            (self._tc_art,) = self.ax.plot([], [], "+", ms=14, mew=1.6, color="#ff7f00", zorder=1e6 + 1)
            self._snap_lbl = self.ax.annotate("", (0, 0), xytext=(9, 9), textcoords="offset points",
                                              fontsize=9, fontweight="bold", color="#006400", zorder=1e6 + 3,
                                              bbox=dict(boxstyle="round,pad=0.15", fc="#f4fff0", ec="#00a000",
                                                        lw=0.8), visible=False)
            (self._preview,) = self.ax.plot([], [], "--", color="#0070ff", lw=1, zorder=1e6)
            self._prop_lbl = self.ax.annotate("", (0, 0), xytext=(14, -14), textcoords="offset points",
                                              va="top", fontsize=9, color="#0b3d91", zorder=1e6 + 4,
                                              bbox=dict(boxstyle="round,pad=0.3", fc="#eef4ff", ec="#5b7fc7",
                                                        lw=0.8), visible=False)
            # elementele care urmaresc mouse-ul nu intra in desenarea completa: se deseneaza peste o copie a
            # desenului (blit) -> miscarea mouse-ului nu mai redeseneaza tot desenul
            for a_ in self._overlay_arts():
                a_.set_animated(True)
            self._bg = None

    def _overlay_arts(self):
        """Elementele de ecran care urmaresc mouse-ul (marcaj agatare, eticheta, previzualizare, proprietati)."""
        return [a_ for a_ in (self._marker, getattr(self, "_tc_art", None), getattr(self, "_snap_lbl", None),
                              self._preview, getattr(self, "_prop_lbl", None)) if a_ is not None]

    def _on_full_draw(self, ev):
        """Dupa fiecare desenare completa: se pastreaza imaginea desenului (fara elementele care urmaresc
        mouse-ul), apoi acestea se deseneaza peste ea."""
        try:
            self._bg = self.canvas.copy_from_bbox(self.fig.bbox)
            if self.dim_inline.visible:                 # dupa zoom / deplasare editorul cotei ramane pe text
                self.after_idle(self.dim_inline.place)
            if self._marker is not None and self._marker.axes is self.ax:
                for a_ in self._overlay_arts():
                    self.ax.draw_artist(a_)
        except Exception:
            self._bg = None

    def _blit_overlay(self):
        """Redeseneaza doar elementele care urmaresc mouse-ul, peste imaginea pastrata a desenului."""
        bg = getattr(self, "_bg", None)
        if bg is None or self._marker is None or self._marker.axes is not self.ax:
            self.canvas.draw_idle()
            return
        try:
            self.canvas.restore_region(bg)
            for a_ in self._overlay_arts():
                self.ax.draw_artist(a_)
            self.canvas.blit(self.fig.bbox)
        except Exception:
            self.canvas.draw_idle()

    def update_preview(self, draw=True):
        """Forma provizorie (linie elastica) pentru instrumentul curent."""
        self._ensure_overlay()
        m = self.mode.get()
        x, y = self._cursor
        xs, ys, info = [], [], ""
        dec = int(self.decimals.get())
        tp = getattr(self, "thread_place", None)
        if tp and not tp["dlg"].winfo_exists():
            self.thread_place = tp = None
        if tp:
            box = getattr(self, "_jbox", None)
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            if box:
                bx, by = box[0], box[1]
                xs, ys = [bx, rx, rx, bx, bx], [by, by, ry, ry, by]
                info = "punctele si gaurile cuprinse devin gauri filetate"
            else:
                try:
                    t_ = thread_data(*thread_parse(tp["dlg"].th.get()))
                    for r_ in (t_["d"] / 2, t_["drill"] / 2):
                        a_ = np.linspace(0, 2 * np.pi, 73)
                        xs += list(x + r_ * np.cos(a_)) + [np.nan]
                        ys += list(y + r_ * np.sin(a_)) + [np.nan]
                    info = f"{t_['name']}: " + ("click = gaura aici" if tp["kind"] == "click" else
                                                "trageti o fereastra (click = gaura aici)")
                except ValueError:
                    info = "filet invalid in fereastra Filet"
        elif self.picks and m in DIM_LINEAR:
            xs, ys, val = self.preview_shape(m, x, y)
            info = f"cota = {val:.{dec}f}"
        elif m == "mirror" and self.xphase == "p1":
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            L = self.mirror_axis_line(rx, ry)
            if L:                                   # linia atinsa = axa (prelungita)
                (ax0, ay0), (ax1, ay1) = L
                dx, dy = ax1 - ax0, ay1 - ay0
                xs, ys = [ax0 - dx, ax1 + dx], [ay0 - dy, ay1 + dy]
                info = f"axa = linia atinsa, unghi {math.degrees(math.atan2(dy, dx)) % 180:.4f}°  (click = oglindeste)"
        elif m == "mirror" and self.xphase == "p2" and self.picks:
            (ax0, ay0) = self.picks[0]
            dx, dy = x - ax0, y - ay0
            xs, ys = [ax0 - dx * 3, ax0 + dx * 4], [ay0 - dy * 3, ay0 + dy * 4]   # axa, prelungita
            info = f"unghi axa = {math.degrees(math.atan2(dy, dx)):.4f}°"
        elif m == "angle" and len(self.picks) == 2:
            res = angle_rays(self.picks[0][0], self.picks[1][0], (x, y))
            if res:
                V, p1, p2, ang = res
                R = max(math.dist(V, (x, y)), 1e-9)
                a1 = math.degrees(math.atan2(p1[1] - V[1], p1[0] - V[0]))
                t = np.radians(np.linspace(a1, a1 + ang, 90))
                xs, ys = [p1[0], V[0], p2[0]] + list(V[0] + R * np.cos(t)), \
                         [p1[1], V[1], p2[1]] + list(V[1] + R * np.sin(t))
                xs.insert(3, np.nan); ys.insert(3, np.nan)
                info = f"unghi = {ang:.4f}°"
        elif m == "fillet":
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            c = self.fcorner or self.find_corner(rx, ry, cached=True)
            if c:
                self._marker.set_data([c["V"][0]], [c["V"][1]])
                self._marker.set_marker("s")
                self._snap_lbl.set_visible(False)
                r = self.fillet_r
                if self.fcorner:
                    try:
                        r = calc(self.cmd.get().split(";")[0])
                    except ValueError:
                        pass
                if r is not None and r > 0:
                    res = self.fillet_result(c, r)
                    if isinstance(res, str):
                        info = res
                    else:
                        xs, ys = prim_xy(res[2])
                        info = f"R = {r:g}"
            else:
                self._marker.set_data([], [])
        elif m == "bisect":
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            if self.bis:
                X, b, Ldef = self.bis
                L = (rx - X[0]) * b[0] + (ry - X[1]) * b[1]
                L = L if L > 1e-9 else Ldef
                xs, ys = [X[0], X[0] + b[0] * L], [X[1], X[1] + b[1] * L]
                info = f"L = {L:.{dec}f}  (Enter gol = {Ldef:.6g})"
            else:
                segs = [q[0] for q in self.picks]
                hov = self.pick_line_prim(rx, ry)
                if hov:
                    segs.append(hov)
                for A, B in segs:
                    xs += [A[0], B[0], np.nan]
                    ys += [A[1], B[1], np.nan]
                if len(self.picks) == 1 and hov:
                    res = bisector(self.picks[0][0], self.picks[0][1], hov, (rx, ry))
                    if isinstance(res, tuple) and res[0] == "ray":
                        X, b, Ldef = res[1:]
                        xs += [X[0], X[0] + b[0] * Ldef]
                        ys += [X[1], X[1] + b[1] * Ldef]
                        info = f"bisectoare la {math.degrees(math.atan2(b[1], b[0])) % 360:.4f}°"
                    elif isinstance(res, tuple):
                        xs += [res[1][0], res[2][0]]
                        ys += [res[1][1], res[2][1]]
                        info = "linii paralele: linia de mijloc"
        elif m == "coinc":
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            xs, ys, info = self.coinc_preview(rx, ry)
        elif m == "gridcopy" and self.grid_dialog is None:
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            xs, ys, info = self.coinc_preview(rx, ry)
            info = "click pe contur sau in interiorul piesei = piesa + punctul de baza"
        elif m == "paral":
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            xs, ys, info = self.paral_preview(rx, ry)
        elif m == "perp":
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            xs, ys, info = self.perp_preview(rx, ry)
        elif m == "wincopy":
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            box, wc = getattr(self, "_jbox", None), self.wc
            if box and wc is None:
                bx, by = box[0], box[1]
                xs, ys = [bx, rx, rx, bx, bx], [by, by, ry, ry, by]
                info = ("copiaza ce e cuprins complet (stanga -> dreapta)" if rx >= bx else
                        "copiaza si ce e atins (dreapta -> stanga)")
            elif wc is None:
                info = "trageti o fereastra in jurul obiectelor de copiat (click = un obiect, T + Enter = tot)"
            elif wc["base"] is None:
                info = f"{len(wc['ents'])} obiecte: click pe punctul de baza"
            else:
                (bx, by), (lx, ly) = wc["base"], wc["last"]
                if wc["px"] is not None:
                    xs = list(wc["px"] + (x - bx)) + [np.nan, lx, x]
                    ys = list(wc["py"] + (y - by)) + [np.nan, ly, y]
                else:
                    xs, ys = [lx, x], [ly, y]
                info = f"tinta: dX = {x - lx:.{dec}f}  dY = {y - ly:.{dec}f}  (Esc = gata)"
        elif m == "erase":
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            box = getattr(self, "_jbox", None)
            if box:                                   # fereastra de stergere
                bx, by = box[0], box[1]
                xs, ys = [bx, rx, rx, bx, bx], [by, by, ry, ry, by]
                info = ("sterge ce e cuprins complet (stanga -> dreapta)" if rx >= bx else
                        "sterge si ce e atins (dreapta -> stanga)")
            else:
                e = self.pick_entity(rx, ry)
                if e is not None:
                    try:
                        prims = ([inf_prim(e, cons_box(self.doc))] if e.dxftype() in INF_TYPES
                                 else ent_prims(e))
                    except Exception:
                        prims = []
                    for P in prims:
                        if P:
                            u, v = prim_xy(P)
                            xs += list(u) + [np.nan]
                            ys += list(v) + [np.nan]
                    info = f"click = sterge {e.dxftype()}; sau trageti o fereastra"
                else:
                    info = "click pe obiect sau trageti o fereastra"
        elif m == "join":
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            box = getattr(self, "_jbox", None)
            e = None if box else self.pick_entity(rx, ry, types=self.JOIN_TYPES, filt=is_profile_entity)
            if box:                                   # fereastra de selectie
                bx, by = box[0], box[1]
                xs, ys = [bx, rx, rx, bx, bx], [by, by, ry, ry, by]
                info = ("fereastra completa (stanga -> dreapta): doar elementele cuprinse" if rx >= bx else
                        "fereastra cu intersectie (dreapta -> stanga): si elementele atinse")
            elif e is not None and not (getattr(self, "join_dialog", None) and self.join_dialog.winfo_exists()):
                grp = join_group(e, self.join_cands(), getattr(self, "join_tol", 0.01))
                for o in grp:
                    for P in ent_prims(o):
                        u, v = prim_xy(P)
                        xs += list(u) + [np.nan]
                        ys += list(v) + [np.nan]
                info = f"click = {len(grp)} elemente legate; sau trageti o fereastra"
        elif m == "offset" and getattr(self, "offset_dist", None):
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            res = self.offset_plans(rx, ry)
            if isinstance(res, str):
                info = res
            elif res:
                for part in (res[3] if len(res) > 3 else [res[2]]):   # simetric: doua contururi separate
                    u, v = segs_xy(part)
                    xs += list(u) + [np.nan]
                    ys += list(v) + [np.nan]
                info = f"offset {self.offset_txt()}"
        elif m in ("extend", "extend2") and self.picks:
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            P1 = self.picks[0][3]
            xs, ys = prim_xy(P1)
            xs, ys = list(xs) + [np.nan], list(ys) + [np.nan]
            plan = self._ext_plan((rx, ry))
            if isinstance(plan, str):
                info = plan
            elif plan:
                for _, _, P in plan[0]:
                    u, v = prim_xy(P)
                    xs += list(u) + [np.nan]
                    ys += list(v) + [np.nan]
                info = f"pana in X={plan[1][0]:.4f} Y={plan[1][1]:.4f}"
        elif m in ("circ2t", "circ3t"):
            segs = [q[0] for q in self.picks]
            hov = self.pick_line_prim(x, y)
            if hov:
                segs.append(hov)
            for A, B in segs:
                xs += [A[0], B[0], np.nan]
                ys += [A[1], B[1], np.nan]
            if self.picks:
                info = f"{len(self.picks)} linii alese"
        elif m == "chamfer" or m in SEL_TOOLS:
            pass
        elif self.picks and m == "tangent":
            c1, r1, k1 = self.picks[0]
            rx, ry = getattr(self, "_raw_cursor", (x, y))
            c2, r2, k2 = self.tangent_item(rx, ry)
            res = choose_tangent(c1, r1, k1, c2, r2, k2) if (r1 > 0 or r2 > 0) else None
            if res:
                (ax0, ay0), (ax1, ay1) = res
                xs, ys = [ax0, ax1], [ay0, ay1]
                info = f"tangenta L = {math.dist(*res):.{dec}f}" + ("  (cerc)" if r2 > 0 else "")
            else:
                xs, ys = [k1[0], x], [k1[1], y]
        elif self.picks and m in DRAW_MODES:
            p = self.picks
            lx, ly = p[-1]
            if m in ("line", "pline"):
                xs, ys = [q[0] for q in p] + [x], [q[1] for q in p] + [y]
                info = f"L = {math.hypot(x - lx, y - ly):.{dec}f}  ∠ = {math.degrees(math.atan2(y - ly, x - lx)):.4f}°"
            elif m in ("slot", "slotarc"):
                need = 2 if m == "slot" else 3
                if len(p) == need:                       # latimea dupa mouse
                    w = self.slot_width_from(m, p, (x, y))
                    v = self.slot_verts(m, p, w)
                    if isinstance(v, str):
                        info = v
                    else:
                        xs, ys = bulge_xy(v)
                        info = f"latime = {w:.{dec}f}"
                elif m == "slot":
                    w = 2 * self.px_tol(10)
                    v = self.slot_verts(m, p + [(x, y)], w) if math.dist(p[0], (x, y)) > 1e-9 else "x"
                    xs, ys = ([lx, x], [ly, y]) if isinstance(v, str) else bulge_xy(v)
                    info = f"L intre centre = {math.hypot(x - lx, y - ly):.{dec}f}  " \
                           f"∠ = {math.degrees(math.atan2(y - ly, x - lx)):.4f}°"
                elif len(p) == 1:                        # raza axei
                    r = math.hypot(x - lx, y - ly)
                    t = np.linspace(0, 2 * np.pi, 120)
                    xs, ys = [lx, x, np.nan] + list(lx + r * np.cos(t)), [ly, y, np.nan] + list(ly + r * np.sin(t))
                    info = f"R axa = {r:.{dec}f}   ∠ start = {math.degrees(math.atan2(y - ly, x - lx)) % 360:.4f}°"
                else:                                    # sfarsitul axei: arcul
                    c, st = p
                    R = math.dist(c, st)
                    a1 = math.atan2(st[1] - c[1], st[0] - c[0])
                    a2 = math.atan2(y - c[1], x - c[0])
                    sw = (a2 - a1) % (2 * np.pi)
                    t = np.linspace(a1, a1 + sw, 120)
                    xs = [c[0], st[0], np.nan] + list(c[0] + R * np.cos(t)) + [np.nan, c[0], c[0] + R * math.cos(a2)]
                    ys = [c[1], st[1], np.nan] + list(c[1] + R * np.sin(t)) + [np.nan, c[1], c[1] + R * math.sin(a2)]
                    info = f"unghi parcurs = {math.degrees(sw):.4f}°"
            elif m == "rect":
                xs, ys = [lx, x, x, lx, lx], [ly, ly, y, y, ly]
                info = f"{abs(x - lx):.{dec}f} × {abs(y - ly):.{dec}f}"
            elif m == "circle":
                r = math.hypot(x - lx, y - ly)
                t = np.linspace(0, 2 * np.pi, 120)
                xs, ys = list(lx + r * np.cos(t)), list(ly + r * np.sin(t))
                info = f"R = {r:.{dec}f}   Ø = {2 * r:.{dec}f}"
            elif m == "arc3":
                arc = arc_3p(*p, (x, y)) if len(p) == 2 else None
                if arc:
                    (cx, cy), r, a1, a2 = arc
                    a2 = a2 if a2 > a1 else a2 + 360
                    t = np.radians(np.linspace(a1, a2, 120))
                    xs, ys = list(cx + r * np.cos(t)), list(cy + r * np.sin(t))
                    info = f"R = {r:.{dec}f}"
                else:
                    xs, ys = [q[0] for q in p] + [x], [q[1] for q in p] + [y]
        self._preview.set_data(xs, ys)
        if info:
            self.set_status(f"{self.status.cget('text')}   |  {info}")
        if draw:
            self.canvas.draw_idle()

    def preview_shape(self, m, x, y):
        """Forma provizorie a cotei care urmareste mouse-ul."""
        if len(self.picks) == 1:
            (x1, y1), = self.picks
            if m == "horiz":
                return [x1, x], [y1, y], abs(x - x1)
            if m == "vert":
                return [x1, x], [y1, y], abs(y - y1)
            return [x1, x], [y1, y], math.hypot(x - x1, y - y1)
        (x1, y1), (x2, y2) = self.picks[:2]
        if m == "horiz":
            pts, val = [(x1, y1), (x1, y), (x2, y), (x2, y2)], abs(x2 - x1)
        elif m == "vert":
            pts, val = [(x1, y1), (x, y1), (x, y2), (x2, y2)], abs(y2 - y1)
        else:
            dx, dy = x2 - x1, y2 - y1
            L = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / L, dx / L
            d = (x - x1) * nx + (y - y1) * ny
            pts, val = [(x1, y1), (x1 + nx * d, y1 + ny * d), (x2 + nx * d, y2 + ny * d), (x2, y2)], L
        return [p[0] for p in pts], [p[1] for p in pts], val

    def on_mode(self):
        self.dim_inline.close(redraw=False)
        self.stretch_cancel()
        self.thread_place = None
        if getattr(self, "tc_dialog", None):
            self.tc_dialog.close()
        if getattr(self, "pocket_dialog", None):
            self.pocket_dialog.close()
        if getattr(self, "troc_dialog", None):
            self.troc_dialog.close()
        if getattr(self, "join_dialog", None) is not None and self.join_dialog.winfo_exists():
            self.join_dialog.close()
        self._jbox = None
        self.bis = None
        self.co = None
        self.wc = None
        self.pp = None
        self.brk = None
        pre_sel = list(self.sel) if self.sel else []
        if getattr(self, "grid_dialog", None) is not None:
            try:
                self.grid_dialog.close()
            except Exception:
                self.grid_dialog = None
        self._tdrag = None
        if self.mode.get() in ("horiz", "vert", "aligned", "diam", "rad", "angle", "dimedit") \
                and not self.show_dims.get() and self.doc is not None:
            self.show_dims.set(True)                  # la cotare cotele trebuie sa se vada
            self.render(keep_view=True)
        self.picks = []
        self.fcorner = None
        self.offset_sel = None
        self.xphase, self.xcenter = "select", None
        if self.sel:
            self.clear_selection()
        m = self.mode.get()
        if m and self.toolbar.mode:
            # dezactiveaza pan/zoom din bara matplotlib
            if self.toolbar.mode.name == "PAN":
                self.toolbar.pan()
            elif self.toolbar.mode.name == "ZOOM":
                self.toolbar.zoom()
        self.set_status(self.mode_hint(m) if m else
                        "Selectare: click pe contur = tot conturul legat;  Ctrl+click = un obiect;  "
                        "Esc = deselecteaza;  apoi 'Export profil'.")
        if m == "perp" and len(pre_sel) == 1 and pre_sel[0].dxftype() == "LINE" and pre_sel[0].is_alive:
            self.perp_pick(pre_sel[0])                # linia selectata inainte = linia de rotit
        if self._preview is not None:
            self._preview.set_data([], [])
            self.canvas.draw_idle()
        if hasattr(self, "di"):
            self.cmd.set("")
            self.di.reset()

    # ---- panoul din stanga (Baza desene / Postprocesor): se poate ascunde
    def panel_visible(self):
        return str(self.left_nb) in [str(p) for p in self.pw.panes()]

    def panel_current(self):
        """'db' / 'post' = tab-ul afisat, None = panoul e ascuns."""
        if not self.panel_visible():
            return None
        return "post" if self.left_nb.select() == str(self.post_tab) else "db"

    def show_panel(self, key):
        if not self.panel_visible():
            self.pw.insert(0, self.left_nb, weight=0)
        self.left_nb.select(self.post_tab if key == "post" else self.left_nb.tabs()[0])
        self._panel_btn_style()

    def hide_panel(self):
        if self.panel_visible():
            self.pw.forget(self.left_nb)
        self._panel_btn_style()

    def toggle_panel(self, key):
        """Butonul panoului: daca panoul lui e afisat -> se ascunde; altfel se arata (si tab-ul lui)."""
        if self.panel_current() == key:
            self.hide_panel()
        else:
            self.show_panel(key)

    def _panel_btn_style(self):
        cur = self.panel_current()
        for k_, b_ in getattr(self, "panel_btns", {}).items():
            b_.configure(style="ToolBold.TButton" if k_ == cur else "Tool.TButton")

    def cancel_pick(self):
        self._cancel_pick()
        if hasattr(self, "di"):
            self.cmd.set("")
            self.di.reset()

    def _cancel_pick(self):
        if getattr(self, "_sd", None):
            self.stretch_cancel()
            self.set_status("Intindere anulata.  " + MODE_HINT.get(self.mode.get(), ""))
            return
        if getattr(self, "tc_dialog", None):
            self.tc_dialog.close()
        self.thread_place = None
        self.bis = None
        self.co = None
        self.pp = None
        self.brk = None
        if self.wc is not None and self.wc.get("n"):
            n_ = self.wc["n"]
            self.wc = None
            self.picks, self.xphase = [], "select"
            if self.sel:
                self.clear_selection()
            if self._preview is not None:
                self._preview.set_data([], [])
                self.canvas.draw_idle()
            self.set_status(f"Copiere cu fereastra: gata, {n_} copii puse.  " + MODE_HINT["wincopy"])
            return
        self.wc = None
        self._jbox = None
        self._tdrag = None
        self.picks = []
        self.fcorner = None
        self.offset_sel = None
        self.xphase, self.xcenter = "select", None
        if self.sel:
            self.clear_selection()
        if self._preview is not None:
            self._preview.set_data([], [])
            self.canvas.draw_idle()
        self.set_status(self.mode_hint(self.mode.get()))

    # ------------------------------------------------------------ cote
    def _cancel_fmt(self):
        """Renunta la o actualizare de cote programata (se schimba desenul)."""
        if getattr(self, "_tc", None):
            self._tc.clear()
        if getattr(self, "_fmt_job", None):
            try:
                self.after_cancel(self._fmt_job)
            except Exception:
                pass
            self._fmt_job = None

    def _quiet_txt_h(self, v):
        """Seteaza inaltimea textului fara sa modifice cotele existente (desen nou / desen deschis)."""
        self._fmt_quiet = True
        try:
            self.txt_h.set(v)
        finally:
            self._fmt_quiet = False

    def _schedule_dim_format(self):
        if getattr(self, "_fmt_quiet", False):
            return
        """Zecimalele / bifa 'Fara zerouri finale' s-au schimbat: actualizeaza cotele (cu mica intarziere,
        ca sa nu se refaca la fiecare tasta / pas al spinbox-ului)."""
        if self._fmt_job:
            self.after_cancel(self._fmt_job)
        self._fmt_job = self.after(350, self.apply_dim_format)

    def apply_dim_format(self):
        """Aplica zecimalele si suprimarea zerourilor finale la TOATE cotele din desen (Ctrl+Z = anuleaza)."""
        self._fmt_job = None
        try:
            dec = int(self.decimals.get())
        except (ValueError, tk.TclError):
            return
        if not 0 <= dec <= 8:
            return
        sz = bool(self.strip_zeros.get())
        try:
            h = float(str(self.txt_h.get()).replace(",", "."))
        except ValueError:
            return
        if not 0.05 <= h <= 1000:
            return
        want = {"dimdec": dec, "dimzin": 8 if sz else 0, "dimadec": min(dec, 4), "dimazin": 2 if sz else 0,
                "dimtxt": h, "dimasz": h, "dimexe": h * 0.5, "dimexo": h * 0.5, "dimgap": h * 0.25}
        msp = self.doc.modelspace()
        removed, added = [], []
        for d in list(msp.query("DIMENSION")):
            ov = d.override()
            if all(ov.get(k, None) is not None and abs(ov.get(k) - v) < 1e-9 for k, v in want.items()) \
                    and (not ov.get("dimtol", 0)
                                                                       or ov.get("dimtdec", dec) == dec):
                continue
            try:
                n = d.copy()
                msp.add_entity(n)
                o2 = n.override()
                for k, v in want.items():
                    o2[k] = v
                if o2.get("dimtol", 0):
                    o2["dimtdec"] = dec
                    o2["dimtzin"] = 8 if sz else 0
                o2.commit()
                o2.render()
            except Exception:
                try:
                    msp.delete_entity(n)
                except Exception:
                    pass
                continue
            removed.append(d)
            added.append(n)
        if not added:
            return
        for e in removed:
            msp.unlink_entity(e)
        self.added_dims.append(("replace", removed, added))
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()
        self.set_status(f"{len(added)} cote actualizate: text {h:g} mm, {dec} zecimale"
                        + (", fara zerouri finale" if sz else "") + ".  Ctrl+Z = anuleaza")

    def dim_override(self):
        try:
            h = float(self.txt_h.get().replace(",", "."))
        except ValueError:
            h = 3.5
        return dim_override(h, int(self.decimals.get()), self.strip_zeros.get())

    def _finish_dim(self, ov):
        ov.render()
        self.added_dims.append(ov.dimension)
        self.modified = True
        self.render(keep_view=True)
        self.update_info()

    def create_linear(self, m, p1, p2, p3):
        if math.dist(p1, p2) < 1e-9:
            self.set_status("Punctele coincid – cota anulata")
            return
        msp = self.doc.modelspace()
        attr = {"layer": "COTE"}
        try:
            if m == "aligned":
                dx, dy = p2[0] - p1[0], p2[1] - p1[1]
                L = math.hypot(dx, dy)
                dist = (dx * (p3[1] - p1[1]) - dy * (p3[0] - p1[0])) / L
                ov = msp.add_aligned_dim(p1=p1, p2=p2, distance=dist, dimstyle="EZDXF",
                                         override=self.dim_override(), dxfattribs=attr)
            else:
                ang = 0 if m == "horiz" else 90
                ov = msp.add_linear_dim(base=p3, p1=p1, p2=p2, angle=ang, dimstyle="EZDXF",
                                        override=self.dim_override(), dxfattribs=attr)
            self._finish_dim(ov)
        except Exception as ex:
            messagebox.showerror("Eroare cota", str(ex))

    def angle_click(self, x, y):
        """Cota unghiulara: linia 1, linia 2, apoi pozitia arcului cotei."""
        if len(self.picks) < 2:
            r = self._seg_pick(x, y)
            if r is None or r == "arc":
                self.set_status("Cota unghiulara: click pe o LINIE (sau latura dreapta a unei polilinii)")
                return
            e, k, _ = r
            P = ent_prims(e)[k]
            if self.picks and line_x(self.picks[0][0], P) is None:
                self.set_status("Liniile sunt paralele – nu au unghi. Alegeti alta a doua linie")
                return
            self.picks.append((P, (x, y)))
            self.set_status("Cota unghiulara: click pe a doua linie" if len(self.picks) == 1 else
                            "Cota unghiulara: click unde sa fie arcul cotei (alege si unghiul masurat)")
            return
        P1, P2 = self.picks[0][0], self.picks[1][0]
        self.picks = []
        if self._preview is not None:
            self._preview.set_data([], [])
        self.create_angular(P1, P2, (x, y))

    def create_angular(self, P1, P2, loc):
        res = angle_rays(P1, P2, loc)
        if res is None:
            self.set_status("Liniile sunt paralele – cota anulata")
            return
        V, p1, p2, ang = res
        if math.dist(V, loc) < 1e-9:
            self.set_status("Click prea aproape de varf – alegeti o pozitie mai departe")
            return
        try:
            ov = self.doc.modelspace().add_angular_dim_3p(
                base=loc, center=V, p1=p1, p2=p2, dimstyle="EZDXF", override=self.dim_override(),
                dxfattribs={"layer": "COTE"})
            self._finish_dim(ov)
            self.set_status(f"Cota unghiulara {ang:.4f}° adaugata.  " + MODE_HINT["angle"])
        except Exception as ex:
            messagebox.showerror("Eroare cota", str(ex))

    def pick_circle(self, x, y, m):
        if not self.circles:
            self.set_status("Nu exista cercuri/arce in desen")
            return
        c = np.array(self.circles)
        d = np.hypot(c[:, 0] - x, c[:, 1] - y)
        err = np.abs(d - c[:, 2])
        i = int(np.argmin(err))
        if err[i] > self.px_tol(15):
            inside = np.where(d < c[:, 2])[0]
            if not len(inside):
                self.set_status("Click mai aproape de conturul unui cerc/arc")
                return
            i = int(inside[np.argmin(c[inside, 2])])
        cx, cy, r = self.circles[i]
        ang = math.degrees(math.atan2(y - cy, x - cx)) if (x, y) != (cx, cy) else 45
        msp = self.doc.modelspace()
        try:
            if m == "diam":
                ov = msp.add_diameter_dim(center=(cx, cy), radius=r, angle=ang, dimstyle="EZDXF",
                                          override=self.dim_override(), dxfattribs={"layer": "COTE"})
            else:
                ov = msp.add_radius_dim(center=(cx, cy), radius=r, angle=ang, dimstyle="EZDXF",
                                        override=self.dim_override(), dxfattribs={"layer": "COTE"})
            self._finish_dim(ov)
        except Exception as ex:
            messagebox.showerror("Eroare cota", str(ex))

    def undo_dim(self):
        if not self.added_dims:
            self.set_status("Nu sunt cote de anulat (doar cele adaugate in sesiunea curenta)")
            return
        item = self.added_dims.pop()
        if isinstance(item, tuple) and item[0] == "erased":
            self.doc.modelspace().add_entity(item[1])       # readuce obiectul sters
        elif isinstance(item, tuple) and item[0] == "replace":
            msp = self.doc.modelspace()
            for e in item[2]:
                try:
                    msp.delete_entity(e)
                except Exception:
                    pass
            for e in item[1]:
                msp.add_entity(e)
        else:
            for dim in (item if isinstance(item, list) else [item]):
                try:
                    self.doc.modelspace().delete_entity(dim)
                except Exception:
                    pass
        self.collect_geometry()
        self.modified = True
        self.render(keep_view=True)
        self.update_info()

    # ------------------------------------------------------------ selectie contur + export masina
    def select_click(self, x, y, single=False):
        e = self.pick_entity(x, y, types=GEOM_TYPES, filt=is_profile_entity)
        if e is None:                                   # element de constructie: se alege cate unul
            c_ = self.pick_entity(x, y, types=GEOM_TYPES + INF_TYPES, filt=is_cons_entity)
            if c_ is not None:
                if c_ in self.sel:
                    self.sel.remove(c_)
                else:
                    self.sel.append(c_)
                self.draw_selection()
                nc_ = sum(1 for o in self.sel if is_cons_entity(o))
                self.set_status(f"Selectate: {len(self.sel)} obiecte ({nc_} de constructie). Constructie = "
                                "inapoi in contur; Profil + click intr-o zona = conturul ei.")
                return
        if e is None:
            if self.sel and not single:
                self.clear_selection()
            self.set_status("Selectare: click pe contur = tot conturul legat;  Ctrl+click = un obiect;  "
                            "Esc = deselecteaza.  Dublu-click pe cota = editare.")
            return
        if single:
            if e in self.sel:
                self.sel.remove(e)
            else:
                self.sel.append(e)
        else:
            chain = chain_of(e, [o for o in self.doc.modelspace() if is_profile_entity(o)], stop=True)
            ids = {id(o) for o in self.sel}
            if all(id(o) in ids for o in chain):          # click pe un contur deja selectat -> il scoate
                self.sel = [o for o in self.sel if id(o) not in {id(c) for c in chain}]
            else:
                self.sel += [o for o in chain if id(o) not in ids]
        self.draw_selection()
        prims = profile_prims([o for o in self.sel if is_profile_entity(o)])
        op = open_ends(prims)
        self.set_status(f"Selectate: {len(self.sel)} obiecte  –  contur "
                        + ("INCHIS" if not op else f"DESCHIS ({len(op)} capete libere)")
                        + ".  Export profil salveaza selectia.")

    # ---- click dreapta pe profilul selectat: proprietati
    def props_lines(self, ents):
        p = profile_props(ents)
        f = lambda v, d=6: f"{v:.{d}f}".replace(".", ",")
        cl = [lp for lp in p["loops"] if lp["closed"]]
        op = [lp for lp in p["loops"] if not lp["closed"]]
        L = [("Profil selectat: " + (f"{len(p['loops'])} contururi" if len(p["loops"]) != 1 else "1 contur")
              + f", {p['prims']} segmente", None)]
        if not p["loops"]:
            return [("Selectia nu are geometrie de profil (doar cote, texte, constructie)", None)], p
        if p["closed"]:
            L.append(("Contur: INCHIS" + (f" ({p['holes']} gauri / insule)" if p["holes"] else ""), None))
        else:
            L.append((f"Contur: DESCHIS ({p['free']} capete libere)" + (f"; {len(cl)} contururi inchise" if cl else ""),
                      None))
        L.append((f"Perimetru: {f(p['perim'])} mm", f(p["perim"])))
        if p["area_net"] is not None:
            if p["holes"]:
                L.append((f"Arie neta (fara gauri): {f(p['area_net'])} mm²", f(p["area_net"])))
                L.append((f"Arie contur exterior: {f(p['area_outer'])} mm²", f(p["area_outer"])))
            else:
                L.append((f"Arie: {f(p['area_net'])} mm²", f(p["area_net"])))
        elif op:
            L.append(("Arie: - (conturul nu e inchis)", None))
        if len(p["loops"]) > 1:
            for i, lp in enumerate(sorted(p["loops"], key=lambda q: -(q["area"] or 0)), 1):
                L.append((f"   {i}) " + ("inchis" if lp["closed"] else "deschis") + f", lungime {f(lp['length'], 4)}"
                          + (f", arie {f(lp['area'], 4)}" if lp["area"] is not None else ""), None))
        if p["bbox"]:
            L.append((f"Gabarit: {f(p['bbox'][0], 4)} x {f(p['bbox'][1], 4)} mm", None))
        return L, p

    def props_menu(self, xr, yr):
        ents = [e for e in self.sel if e.is_alive]
        lines, p = self.props_lines(ents)
        mnu = tk.Menu(self, tearoff=0)
        mnu.add_command(label=lines[0][0], state="disabled")
        mnu.add_separator()

        def copy(t):
            self.clipboard_clear()
            self.clipboard_append(t)
            self.set_status(f"Copiat in clipboard: {t}")
        for txt, val in lines[1:]:
            if val is not None:
                mnu.add_command(label=txt + "   (click = copiaza)", command=lambda v=val: copy(v))
            else:
                mnu.add_command(label=txt, state="disabled")
        mnu.add_separator()
        mnu.add_command(label="Copiaza toate proprietatile", command=lambda: copy("\n".join(t for t, _ in lines)))
        mnu.add_command(label="Deselecteaza", command=self.clear_selection)
        self._props_menu = mnu
        mnu.tk_popup(int(xr), int(yr))

    def export_profile(self):
        if self.doc is None:
            messagebox.showinfo("Export profil", "Deschideti sau desenati intai un profil.")
            return
        ents = [e for e in self.sel if e.is_alive and is_profile_entity(e)]
        source = "selectia"
        if self.sel and not ents:
            messagebox.showinfo("Export profil", "Selectia nu contine geometrie de profil (doar cote, axe, "
                                                 "texte sau tabele). Selectati conturul sau apasati Esc pentru "
                                                 "a exporta tot desenul.")
            return
        if not ents:
            ents = [e for e in self.doc.modelspace() if is_profile_entity(e)]
            source = "tot desenul (fara cote, texte, axe, tabele)"
        if not ents:
            messagebox.showinfo("Export profil", "Nu exista geometrie de exportat.")
            return
        ExportProfileDialog(self, ents, source)

    # ------------------------------------------------------------ editare cote (parametric)
    def open_dim_editor(self, dim):
        if getattr(self, "dim_dialog", None) is not None and self.dim_dialog.winfo_exists():
            self.dim_dialog.close()
        self.dim_dialog = DimEditDialog(self, dim)

    def _angular_edit(self, dim, g, new_value, side, removed, added, mapping):
        """Unghi nou: latura aleasa se roteste in jurul varfului; elementul legat la capatul ei
        (o linie) isi pastreaza directia si se lungeste/scurteaza, deci conturul ramane inchis."""
        if g["vertex"] is None:
            raise ValueError("cota unghiulara venita din alt program: se pot modifica doar textul si formatul")
        if not 0 < new_value < 180:
            raise ValueError("unghiul trebuie sa fie intre 0° si 180°")
        msp = self.doc.modelspace()
        V, p1, p2 = g["vertex"], g["p1"], g["p2"]
        delta = new_value - g["value"]
        arms = {"2": [(p2, delta)], "1": [(p1, -delta)], "sym": [(p2, delta / 2), (p1, -delta / 2)]}[
            side if side in ("1", "2", "sym") else "2"]
        items = []
        for e in msp:
            if e.dxftype() in ("LINE", "ARC", "LWPOLYLINE", "POLYLINE") and is_profile_entity(e):
                try:
                    items.append((e, ent_prims(e)))
                except Exception:
                    pass
        lists = {id(e): [e, list(p)] for e, p in items}
        ends = {}
        for e, prims in items:
            for k, P in enumerate(prims):
                for q in _prim_ends(P):
                    ends.setdefault(_nkey(q), []).append((id(e), k))
        near = lambda a, b: math.dist(a, b) < 1e-6
        moved, newpts, changed = {}, {}, set()
        for pa, dang in arms:
            a = math.radians(dang)
            ca, sa = math.cos(a), math.sin(a)
            rot = lambda p: (V[0] + (p[0] - V[0]) * ca - (p[1] - V[1]) * sa, V[1] + (p[0] - V[0]) * sa + (p[1] - V[1]) * ca)
            arm = None
            for e, prims in items:
                for k, P in enumerate(prims):
                    if P[0] != "L" or prim_dist(P, pa) > 1e-6:
                        continue
                    dx, dy = P[2][0] - P[1][0], P[2][1] - P[1][1]
                    if abs(dx * (V[1] - P[1][1]) - dy * (V[0] - P[1][0])) <= 1e-6 * math.hypot(dx, dy):
                        arm = (id(e), k, P)                   # linia de pe raza cotei (trece prin varf)
            if arm is None:
                raise ValueError("latura cotei nu mai este o linie a desenului")
            ie, k, P = arm
            Nn, F = (P[1], P[2]) if math.dist(P[1], V) <= math.dist(P[2], V) else (P[2], P[1])
            others_N = [x for x in ends.get(_nkey(Nn), []) if x != (ie, k)]
            if not near(Nn, V) and others_N:
                raise ValueError("la varful unghiului este o racordare sau alt element – "
                                 "faceti intai coltul ascutit (racordare R0), apoi modificati unghiul")
            Fn = rot(F)
            others_F = [x for x in ends.get(_nkey(F), []) if x != (ie, k)]
            if len(others_F) > 1:
                raise ValueError("la capatul laturii se intalnesc mai multe elemente – nu se poate roti automat")
            if others_F:
                jc, kc = others_F[0]
                L3 = lists[jc][1][kc]
                if L3[0] != "L":
                    raise ValueError("capatul laturii este legat de un arc (racordare) – faceti intai coltul "
                                     "ascutit (R0) sau modificati unghiul din cealalta latura")
                G = L3[2] if near(L3[1], F) else L3[1]
                X = line_x(("L", V, Fn), L3)
                if X is None or (X[0] - V[0]) * (Fn[0] - V[0]) + (X[1] - V[1]) * (Fn[1] - V[1]) <= 0:
                    raise ValueError("latura rotita nu mai intalneste elementul urmator")
                if (G[0] - F[0]) * (G[0] - X[0]) + (G[1] - F[1]) * (G[1] - X[1]) <= 1e-9 or math.dist(G, X) < 1e-6:
                    raise ValueError("unghiul cerut ar intoarce latura urmatoare peste ea – valoare prea mare")
                Fn = (round(X[0], 10) + 0.0, round(X[1], 10) + 0.0)
                lists[jc][1][kc] = ("L", Fn, G)
                changed.add(jc)
            Nnew = Nn if near(Nn, V) else rot(Nn)
            lists[ie][1][k] = ("L", (round(Nnew[0], 10) + 0.0, round(Nnew[1], 10) + 0.0), Fn)
            changed.add(ie)
            moved[_nkey(F)] = Fn
            if not near(Nn, V):
                moved[_nkey(Nn)] = Nnew
            newpts[pa] = Fn if near(pa, F) else rot(pa)
        # cotele impuse legate de punctele mutate
        for d in msp:
            if d.dxftype() == "DIMENSION" and d is not dim and is_locked(d):
                if any(d.dxf.hasattr(a) and _nkey(d.dxf.get(a)) in moved for a in ("defpoint2", "defpoint3", "defpoint4")):
                    gg = dim_geom(d)
                    raise ValueError(f"cota impusa {gg['kind']} {gg['value']:.6g} e legata de latura rotita "
                                     "si s-ar modifica. Debifati 'Cota impusa' la ea sau rotiti cealalta latura.")
        for i in changed:
            e, prims = lists[i]
            removed.append(e)
            added.extend(self._rebuild(e, prims))
            mapping[id(e)] = None
        for d in list(msp):                                  # alte cote legate de punctele mutate
            if d.dxftype() != "DIMENSION" or d is dim:
                continue
            hits = [a for a in DIM_PTS if d.dxf.hasattr(a) and _nkey(d.dxf.get(a)) in moved]
            if hits:
                n = d.copy()
                msp.add_entity(n)
                for a_ in hits:
                    q = moved[_nkey(d.dxf.get(a_))]
                    n.dxf.set(a_, (q[0], q[1], 0.0))
                removed.append(d)
                added.append(n)
                mapping[id(d)] = n
        nd = dim.copy()
        msp.add_entity(nd)
        nd.dxf.defpoint2 = (*newpts.get(p1, p1), 0.0)
        nd.dxf.defpoint3 = (*newpts.get(p2, p2), 0.0)
        loc = nd.dxf.defpoint
        half = math.radians(sum(dg for _, dg in arms) / 2)
        lx, ly = loc.x - V[0], loc.y - V[1]
        nd.dxf.defpoint = (V[0] + lx * math.cos(half) - ly * math.sin(half),
                           V[1] + lx * math.sin(half) + ly * math.cos(half), 0.0)
        removed.append(dim)
        added.append(nd)
        mapping[id(dim)] = nd
        which = {"2": "latura 2", "1": "latura 1", "sym": "ambele laturi"}[side if side in ("1", "2", "sym") else "2"]
        return f"unghi {g['value']:.6g}° → {new_value:.6g}° ({which} rotita in jurul varfului)"

    def _free_arm_edit(self, dim, g, new_value, side, removed, added, mapping, attached=False):
        # attached=True: doar linia care PORNESTE din varf, varful fiind pe profil (linia e legata de piesa in
        # acel punct) - are prioritate fata de crestatura pe disc
        """Cota unghiulara cu o latura = LINIE LIBERA (capatul ei departe de varf nu e legat de alt element; in
        varf poate fi legata de profil - capat comun sau pe o latura): se roteste doar linia, in jurul varfului,
        profilul ramane neschimbat. -> mesaj sau None."""
        from ezdxf.math import Matrix44
        if g.get("vertex") is None or (dim.dimtype & 7) != 5 or not 0 < new_value < 360:
            return None
        msp = self.doc.modelspace()
        V, p1, p2 = g["vertex"], g["p1"], g["p2"]
        items = self._profile_items()
        K = lambda q: _key(q, 6)
        ends = {}
        for e, prims in items:
            for P in prims:
                if P[0] == "A" and P[5]:
                    continue
                for q in _prim_ends(P):
                    ends.setdefault(K(q), set()).add(id(e))

        def free_line(pa):
            for e, prims in items:
                if e.dxftype() != "LINE" or len(prims) != 1:
                    continue
                P = prims[0]
                if prim_dist(P, pa) > 1e-6:
                    continue
                dx, dy = P[2][0] - P[1][0], P[2][1] - P[1][1]
                if abs(dx * (V[1] - P[1][1]) - dy * (V[0] - P[1][0])) > 1e-6 * math.hypot(dx, dy):
                    continue
                if any(ends.get(K(q), set()) - {id(e)} for q in _prim_ends(P) if math.dist(q, V) > 1e-6):
                    continue                              # legata de alt element si la celalalt capat = profil
                if attached and not (min(math.dist(q, V) for q in _prim_ends(P)) < 1e-6 and any(
                        o is not e and any(prim_dist(Q, V) < 1e-6 for Q in pr) for o, pr in items)):
                    continue
                return e, P
            return None

        g0 = ang_value(V, p1, p2)
        meas = (lambda a, b: ang_value(V, a, b)) if abs(g0 - g["value"]) < 1e-6 else \
            (lambda a, b: 360 - ang_value(V, a, b))
        order = ([side] if side in ("1", "2") else []) + [x for x in ("2", "1") if x != side]
        for arm_side in order:
            pa = p2 if arm_side == "2" else p1
            fl = free_line(pa)
            if fl is None:
                continue
            e, P = fl
            for th in (new_value - g["value"], g["value"] - new_value):
                c_, s_ = math.cos(math.radians(th)), math.sin(math.radians(th))
                rotp = lambda p, c_=c_, s_=s_: (V[0] + (p[0] - V[0]) * c_ - (p[1] - V[1]) * s_,
                                               V[1] + (p[0] - V[0]) * s_ + (p[1] - V[1]) * c_)
                par = rotp(pa)
                val = meas(p1, par) if arm_side == "2" else meas(par, p2)
                if abs(val - new_value) > 1e-6:
                    continue
                moved = {K(q): rotp(q) for q in _prim_ends(P) if math.dist(q, V) > 1e-6}
                for d in msp:                             # cotele impuse legate de linie nu au voie sa se schimbe
                    if d.dxftype() != "DIMENSION" or d is dim or not is_locked(d):
                        continue
                    if any(K(q) in moved for q in (dim_meas_points(d) or [])):
                        gg = dim_geom(d)
                        raise ValueError(f"cota impusa {gg['kind']} {gg['value']:.6g} e legata de linia care s-ar "
                                         "roti. Debifati 'Cota impusa' la ea.")
                mtx = Matrix44.chain(Matrix44.translate(-V[0], -V[1], 0), Matrix44.z_rotate(math.radians(th)),
                                     Matrix44.translate(V[0], V[1], 0))
                c = e.copy()
                msp.add_entity(c)
                c.transform(mtx)
                clean_entity(c)
                removed.append(e)
                added.append(c)
                mapping[id(e)] = c
                for d in list(msp):                       # alte cote legate de capetele liniei
                    if d.dxftype() != "DIMENSION" or d is dim or any(d is x for x in added):
                        continue
                    mp = dim_meas_points(d) or []
                    hit = [K(q) in moved for q in mp]
                    if not any(hit):
                        continue
                    n = d.copy()
                    msp.add_entity(n)
                    for a_ in DIM_PTS:
                        if n.dxf.hasattr(a_) and K(n.dxf.get(a_)) in moved:
                            q = moved[K(n.dxf.get(a_))]
                            n.dxf.set(a_, (q[0], q[1], 0.0))
                    removed.append(d)
                    added.append(n)
                    mapping[id(d)] = n
                nd = dim.copy()
                msp.add_entity(nd)
                if arm_side == "2":
                    nd.dxf.defpoint3 = (par[0], par[1], 0.0)
                else:
                    nd.dxf.defpoint2 = (par[0], par[1], 0.0)
                loc = nd.dxf.defpoint
                h_ = math.radians(th / 2)
                lx, ly = loc.x - V[0], loc.y - V[1]
                nd.dxf.defpoint = (V[0] + lx * math.cos(h_) - ly * math.sin(h_),
                                   V[1] + lx * math.sin(h_) + ly * math.cos(h_), 0.0)
                removed.append(dim)
                added.append(nd)
                mapping[id(dim)] = nd
                return (f"unghi {g['value']:.6g}° → {new_value:.6g}°: linia libera rotita cu {th:+.6g}° in jurul "
                        f"varfului ({V[0]:.6f}; {V[1]:.6f}); profilul a ramas neschimbat")
        return None

    @staticmethod
    def _notch_feature(items, arm):
        """Crestatura pe un disc: pornind de la latura arm=(ie, k), elementele legate de ea pana la arcele
        discului (arcele cu raza cea mai mare si acelasi centru). -> (centru, {(ie, k)} crestatura,
        [(ie, k, capat 3/4)] arcele discului atinse) sau None."""
        K = lambda q: _key(q, 6)
        flat = {(ie, k): P for ie, (e, prims) in enumerate(items) for k, P in enumerate(prims)}
        ends = {}
        for idx, P in flat.items():
            if P[0] == "A" and P[5]:
                continue
            for q in _prim_ends(P):
                ends.setdefault(K(q), []).append(idx)
        comp, stack = {arm}, [arm]                         # contururile legate de latura
        while stack:
            i = stack.pop()
            P = flat[i]
            for q in ([] if (P[0] == "A" and P[5]) else _prim_ends(P)):
                for j in ends.get(K(q), []):
                    if j not in comp:
                        comp.add(j)
                        stack.append(j)
        arcs = [flat[i] for i in comp if flat[i][0] == "A"]
        if not arcs:
            return None
        R = max(a[2] for a in arcs)
        C = next(a[1] for a in arcs if abs(a[2] - R) < 1e-9)
        rim = {i for i in comp if flat[i][0] == "A" and abs(flat[i][2] - R) < 1e-6 and math.dist(flat[i][1], C) < 1e-6}
        if sum(360.0 if flat[i][5] else _span(flat[i]) for i in rim) < 180:
            return None                                    # nu e un disc (ex. racordarile unui profil)
        feat, stack, contacts = {arm}, [arm], []
        while stack:
            i = stack.pop()
            for q in _prim_ends(flat[i]):
                for j in ends.get(K(q), []):
                    if j in rim:
                        A = flat[j]
                        end = 3 if math.dist(_pt_at(A, A[3]), q) < 1e-6 else 4
                        if (j, end) not in [(c[0], c[1]) for c in contacts]:
                            contacts.append((j, end))
                    elif j not in feat:
                        feat.add(j)
                        stack.append(j)
        if len(contacts) != 2 or len(feat) > 40:
            return None
        return tuple(C), feat, contacts

    def _disc_notch_edit(self, dim, g, new_value, side, removed, added, mapping):
        """Cota unghiulara a unei crestaturi de pe un disc: crestatura se roteste in jurul centrului discului
        (latimea si adancimea raman), arcele discului de langa ea se lungesc / scurteaza. -> mesaj sau None."""
        from ezdxf.math import Matrix44
        if g.get("vertex") is None or (dim.dimtype & 7) != 5:
            return None
        msp = self.doc.modelspace()
        V, p1, p2 = g["vertex"], g["p1"], g["p2"]
        items = self._profile_items()
        K = lambda q: _key(q, 6)
        order = ([side] if side in ("1", "2") else []) + [x for x in ("2", "1") if x != side]
        for arm_side in order:
            pa, pfix = (p2, p1) if arm_side == "2" else (p1, p2)
            arm = None
            for ie, (e, prims) in enumerate(items):
                for k, P in enumerate(prims):
                    if P[0] == "L" and prim_dist(P, pa) <= 1e-6:
                        dx, dy = P[2][0] - P[1][0], P[2][1] - P[1][1]
                        if abs(dx * (V[1] - P[1][1]) - dy * (V[0] - P[1][0])) <= 1e-6 * math.hypot(dx, dy):
                            arm = (ie, k)
            if arm is None:
                continue
            res = self._notch_feature(items, arm)
            if not res:
                continue
            C, feat, contacts = res
            for th in (new_value - g["value"], g["value"] - new_value):
                c_, s_ = math.cos(math.radians(th)), math.sin(math.radians(th))
                rotp = lambda p, c_=c_, s_=s_: (round(C[0] + (p[0] - C[0]) * c_ - (p[1] - C[1]) * s_, 10) + 0.0,
                                               round(C[1] + (p[0] - C[0]) * s_ + (p[1] - C[1]) * c_, 10) + 0.0)
                Vr, par = rotp(V), rotp(pa)
                Vn = line_x(("L", V, pfix), ("L", Vr, par))
                if Vn is None:
                    continue
                val = ang_value(Vn, pfix, par) if arm_side == "2" else ang_value(Vn, par, pfix)
                if abs(val - new_value) > 1e-6:
                    continue
                newp = {}
                moved = {}
                for i in feat:
                    P = items[i[0]][1][i[1]]
                    if P[0] == "L":
                        newp[i] = ("L", rotp(P[1]), rotp(P[2]))
                    else:
                        newp[i] = ("A", rotp(P[1]), P[2], (P[3] + th) % 360, (P[4] + th) % 360, P[5])
                        moved[K(P[1])] = rotp(P[1])
                    for q in _prim_ends(P):
                        moved[K(q)] = rotp(q)
                bad = False
                spans = {}
                for j, end in contacts:
                    A = newp.get(j, items[j[0]][1][j[1]])
                    sp = spans.get(j, _span(items[j[0]][1][j[1]]))
                    if end == 3:
                        A = ("A", A[1], A[2], (A[3] + th) % 360, A[4], A[5])
                        sp -= th
                    else:
                        A = ("A", A[1], A[2], A[3], (A[4] + th) % 360, A[5])
                        sp += th
                    spans[j] = sp
                    newp[j] = A
                if any(not 1e-6 < sp < 360 - 1e-6 for sp in spans.values()):
                    continue                                  # crestatura ar trece peste alt element
                for d in msp:                                 # cotele impuse nu au voie sa se schimbe
                    if d.dxftype() != "DIMENSION" or d is dim or not is_locked(d):
                        continue
                    mp = dim_meas_points(d) or []
                    hit = [K(q) in moved for q in mp]
                    if any(hit) and not all(hit):
                        bad = True
                        break
                if bad:
                    raise ValueError("o cota impusa leaga crestatura de restul piesei si s-ar modifica. Debifati "
                                     "'Cota impusa' la ea.")
                # aplicare
                by_e = {}
                for (ie, k), P in newp.items():
                    by_e.setdefault(ie, {})[k] = P
                for ie, ch in by_e.items():
                    e, prims = items[ie]
                    removed.append(e)
                    added.extend(self._rebuild(e, [ch.get(k, P) for k, P in enumerate(prims)]))
                    mapping[id(e)] = None
                mtx = Matrix44.chain(Matrix44.translate(-C[0], -C[1], 0), Matrix44.z_rotate(math.radians(th)),
                                     Matrix44.translate(C[0], C[1], 0))
                for d in list(msp):
                    if d.dxftype() != "DIMENSION" or d is dim:
                        continue
                    mp = dim_meas_points(d) or []
                    gg = dim_geom(d)
                    hit = [K(q) in moved for q in mp]
                    whole = (mp and all(hit)) or ((d.dimtype & 7) in (3, 4) and gg.get("center") is not None
                                                  and K(gg["center"]) in moved)
                    if not whole and not any(hit):
                        continue
                    n = d.copy()
                    msp.add_entity(n)
                    if whole:
                        n.transform(mtx)                      # cota crestaturii se roteste cu ea
                    else:
                        for a_ in DIM_PTS:
                            if n.dxf.hasattr(a_) and K(n.dxf.get(a_)) in moved:
                                q = moved[K(n.dxf.get(a_))]
                                n.dxf.set(a_, (q[0], q[1], 0.0))
                    removed.append(d)
                    added.append(n)
                    mapping[id(d)] = n
                nd = dim.copy()
                msp.add_entity(nd)
                nd.dxf.defpoint4 = (Vn[0], Vn[1], 0.0)
                if arm_side == "2":
                    nd.dxf.defpoint3 = (par[0], par[1], 0.0)
                else:
                    nd.dxf.defpoint2 = (par[0], par[1], 0.0)
                loc = nd.dxf.defpoint
                h_ = math.radians(th / 2)
                lx, ly = loc.x - V[0], loc.y - V[1]
                nd.dxf.defpoint = (Vn[0] + lx * math.cos(h_) - ly * math.sin(h_),
                                   Vn[1] + lx * math.sin(h_) + ly * math.cos(h_), 0.0)
                removed.append(dim)
                added.append(nd)
                mapping[id(dim)] = nd
                return (f"unghi {g['value']:.6g}° → {new_value:.6g}°: crestatura rotita cu {th:+.6g}° in jurul "
                        f"centrului discului ({C[0]:.4f}; {C[1]:.4f}), latimea si adancimea raman")
        return None

    def _inner_group(self, pm, pf):
        """Conturul INTERIOR (buzunar, gaura, insula - inchis si aflat in alt contur) pe care sta punctul pm
        (pe margine sau in centrul unui cerc), daca pf e in afara lui -> (zona, elementele din el) sau None."""
        from shapely.geometry import Polygon, Point, LineString
        from shapely.ops import unary_union
        from shapely.validation import make_valid
        msp = self.doc.modelspace()
        geo = [o for o in msp if is_profile_entity(o) and o.dxftype() in self.CO_GEO
               and o.dxf.get("layer", "") not in (POCKET_LAYER, "TROCOIDAL")
               and o.dxf.get("layer", "0").upper() != AXES_LAYER]
        conts = []
        for ents, ring in closed_contours(geo):
            try:
                P_ = make_valid(Polygon(ring))
            except Exception:
                continue
            if P_.area > 1e-9:
                conts.append((ents, P_))
        Pm, Pf = Point(pm), Point(pf)
        cands = []
        for ents, P_ in conts:
            b_ = P_.bounds
            tol = 1e-4 + 2e-3 * math.hypot(b_[2] - b_[0], b_[3] - b_[1])
            on = P_.boundary.distance(Pm) <= max(1e-6, tol * 0.05)
            cen = len(ents) == 1 and ents[0].dxftype() == "CIRCLE" and math.dist(
                (ents[0].dxf.center.x, ents[0].dxf.center.y), pm) < 1e-6
            if (on or cen) and not P_.buffer(tol).contains(Pf):
                inside = [Q for _, Q in conts if Q.area > P_.area * (1 + 1e-9) and Q.buffer(tol).contains(P_)]
                if inside:
                    cands.append((P_, tol))
        if not cands:
            return None
        C, tol = max(cands, key=lambda c: c[0].area)
        zone = C.buffer(tol)
        grp = []
        for o in msp:
            if o.dxftype() == "DIMENSION" or o.dxf.get("layer", "0").upper() == AXES_LAYER:
                continue
            parts = []
            try:
                for P in ent_prims(o):
                    u, v = prim_xy(P, 48)
                    pts = list(zip(u, v))
                    parts.append(LineString(pts) if len(pts) > 1 else Point(pts[0]))
            except Exception:
                parts = []
            if not parts:
                try:
                    bb = bbox.extents([o])
                    if bb.has_data:
                        parts = [Point(bb.extmin.x, bb.extmin.y), Point(bb.extmax.x, bb.extmax.y)]
                except Exception:
                    pass
            if parts and zone.contains(unary_union(parts)):
                grp.append(o)
        return (zone, grp) if grp else None

    def _rigid_dim(self, dim, g, new_value, sides, removed, added, mapping):
        """Cota de la piesa la un contur interior (buzunar, gaura): conturul se muta INTREG (cu ce e in el si
        cotele lui), daca asa se respecta toate cotele impuse. -> mesaj sau None (nu se aplica)."""
        from shapely.geometry import Point
        msp = self.doc.modelspace()
        u = g["u"]
        delta = new_value - g["value"]
        lockd = [(d, dim_geom(d)) for d in msp
                 if d.dxftype() == "DIMENSION" and d is not dim and is_locked(d)]
        lockd = [(d, gg) for d, gg in lockd if gg["linear"] or (gg.get("angular") and gg["vertex"])]

        def pred(gg, svf):
            mv_ = lambda p: (p[0] + svf(p)[0], p[1] + svf(p)[1])
            if gg.get("angular"):
                return ang_value(mv_(gg["vertex"]), mv_(gg["p1"]), mv_(gg["p2"]))
            a2, b2 = mv_(gg["p1"]), mv_(gg["p2"])
            if gg["kind"] == "aliniata":
                return math.dist(a2, b2)
            return abs((b2[0] - a2[0]) * gg["u"][0] + (b2[1] - a2[1]) * gg["u"][1])
        for sd in sides:
            pm, pf = (g["p2"], g["p1"]) if sd == "2" else (g["p1"], g["p2"])
            res = self._inner_group(pm, pf)
            if not res:
                continue
            zone, grp = res
            s_ = 1.0 if (pm[0] - pf[0]) * u[0] + (pm[1] - pf[1]) * u[1] >= 0 else -1.0
            mv = (u[0] * s_ * delta, u[1] * s_ * delta)
            inz = lambda p, zone=zone: zone.contains(Point(p[0], p[1]))
            svf = lambda p, inz=inz, mv=mv: mv if inz(p) else (0.0, 0.0)
            if abs(pred(g, svf) - new_value) > 1e-6:
                continue
            if any(abs(pred(gg, svf) - gg["value"]) > 1e-6 for d, gg in lockd):
                continue
            shift = lambda p, mv=mv: (round(p[0] + mv[0], 10) + 0.0, round(p[1] + mv[1], 10) + 0.0)
            ids = {id(o) for o in grp}
            for e in list(grp):
                n = e.copy()
                msp.add_entity(n)
                map_entity(n, shift)
                removed.append(e)
                added.append(n)
                mapping[id(e)] = n
            for d in list(msp.query("DIMENSION")):
                if id(d) in ids:
                    continue
                mp = dim_meas_points(d) or []
                ins = [inz(q) for q in mp]
                if not any(ins):
                    continue
                if (d.dimtype & 7) in (3, 4) or all(ins):
                    fn = shift                                  # cota buzunarului: se muta cu el
                else:
                    keys = {_nkey(q) for q, i_ in zip(mp, ins) if i_}
                    fn = lambda p, keys=keys, shift=shift: shift(p) if _nkey(p) in keys else (p[0], p[1])
                n = d.copy()
                msp.add_entity(n)
                map_entity(n, fn)
                removed.append(d)
                added.append(n)
                mapping[id(d)] = n
            return (f"conturul interior s-a mutat intreg cu {delta:+.7g} mm ({len(grp)} elemente, impreuna cu ce e in "
                    f"el si cotele lui)" + (f"; {len(lockd)} cote impuse respectate" if lockd else ""))
        return None

    def _dim_scope(self, g):
        """id-urile elementelor pieselor pe care sta cota liniara g (capete pe contur sau centre de cerc / arc),
        ca intinderea sa nu modifice alte piese din desen. None = nu s-a gasit nimic (tot desenul, ca inainte)."""
        msp = self.doc.modelspace()
        geo = [o for o in msp if is_profile_entity(o) and o.dxftype() in self.CO_GEO
               and o.dxf.get("layer", "") not in (POCKET_LAYER, "TROCOIDAL")
               and o.dxf.get("layer", "0").upper() != AXES_LAYER]
        from shapely.geometry import Polygon, Point, LineString
        from shapely.ops import unary_union
        from shapely.validation import make_valid
        conts = []                                  # contururile inchise: (id-urile lor, poligon)
        for ents, ring in closed_contours(geo):
            try:
                P_ = make_valid(Polygon(ring))
            except Exception:
                continue
            if P_.area > 1e-9:
                conts.append(({id(o) for o in ents}, P_))
        p1, p2 = g["p1"], g["p2"]
        regions, loose = [], set()
        for p in (p1, p2):
            for o in geo:
                try:
                    prims = ent_prims(o)
                except Exception:
                    continue
                if not any(prim_dist(P, p) < 1e-5 or (P[0] == "A" and math.dist(P[1], p) < 1e-5) for P in prims):
                    continue
                # conturul pe care sta capatul cotei (NU un contur mai mare din jur, ex. un chenar)
                own = [P_ for ids, P_ in conts if id(o) in ids]
                if own:
                    regions.append(max(own, key=lambda q: q.area))
                else:                               # profil deschis: elementele legate de el
                    loose |= {id(x) for x in join_group(o, [x for x in geo if x.dxftype() != "CIRCLE"], 0.01)}
        if not regions and not loose:
            return None

        def tol_(R):
            b_ = R.bounds
            return 1e-4 + 2e-3 * math.hypot(b_[2] - b_[0], b_[3] - b_[1])
        both = [R for R in regions if all(R.buffer(tol_(R)).contains(Point(p)) for p in (p1, p2))]
        if both:                                    # un contur contine ambele capete: doar piesa lui
            use, loose = [max(both, key=lambda q: q.area)], set()
        else:
            use = regions
        zones = [R.buffer(tol_(R)) for R in use]
        scope = set(loose)
        for o in msp:
            if o.dxftype() == "DIMENSION" or o.dxf.get("layer", "0").upper() == AXES_LAYER or id(o) in scope:
                continue
            parts = []
            try:
                for P in ent_prims(o):
                    u, v = prim_xy(P, 48)
                    pts = list(zip(u, v))
                    parts.append(LineString(pts) if len(pts) > 1 else Point(pts[0]))
            except Exception:
                parts = []
            if not parts:
                try:
                    bb = bbox.extents([o])
                    if bb.has_data:
                        parts = [Point(bb.extmin.x, bb.extmin.y), Point(bb.extmax.x, bb.extmax.y)]
                except Exception:
                    pass
            if not parts:
                continue
            sh = unary_union(parts)
            if any(z.contains(sh) for z in zones):
                scope.add(id(o))
        return scope or None

    def _key_group(self, uid):
        """Conturul si cotele alezajului uid; None daca conturul lipseste sau nu mai are forma de alezaj."""
        msp = self.doc.modelspace()
        grp = [e for e in msp if (key_info(e) or (None,))[0] == uid]
        pl = [e for e in grp if key_info(e)[1] == "P"]
        if len(pl) != 1 or key_geom(pl[0]) is None:
            return None
        return pl[0], [e for e in grp if e.dxftype() == "DIMENSION"]

    def _key_edit(self, dim, kinf, new_value, removed, added, mapping):
        """Cota unui alezaj cu pana: Ø, b sau d + t2 (d - t1) -> conturul se reface, cotele lui il urmeaza."""
        msp = self.doc.modelspace()
        pl, dims = self._key_group(kinf[0])
        G = key_geom(pl)
        std = key_info(pl)[2]
        role = kinf[1]
        N = dict(G)
        if new_value <= 0:
            raise ValueError("valoarea trebuie > 0")
        if role == "D":
            N["d"] = new_value
            st = key_std(new_value) if std else None
            if st:
                N["b"], N["depth"] = st[0], (st[3] if G["depth"] > 0 else -st[2])
        elif role == "B":
            N["b"], std = new_value, False
        elif role == "T":
            N["depth"], std = new_value - G["d"], False
            if G["depth"] > 0 and N["depth"] <= 0:
                raise ValueError(f"d + t2 trebuie sa fie mai mare decat diametrul {G['d']:.6g}")
            if G["depth"] < 0 and N["depth"] >= 0:
                raise ValueError(f"d - t1 trebuie sa fie mai mic decat diametrul {G['d']:.6g}")
        else:
            raise ValueError("cota necunoscuta a alezajului")
        V = key_profile(N["d"], N["b"], N["depth"], G["cx"], G["cy"], G["ang"])
        a = math.radians(G["ang"])
        u, w = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        c = (G["cx"], G["cy"])
        loc = lambda p: ((p[0] - c[0]) * u[0] + (p[1] - c[1]) * u[1], (p[0] - c[0]) * w[0] + (p[1] - c[1]) * w[1])
        glo = lambda s_, t_: (c[0] + u[0] * s_ + w[0] * t_, c[1] + u[1] * s_ + w[1] * t_, 0.0)
        r0, r1 = G["d"] / 2, N["d"] / 2
        yt0, yt1, b1 = r0 + G["depth"], r1 + N["depth"], N["b"] / 2
        np_ = pl.copy()
        msp.add_entity(np_)
        np_.set_points(V, format="xyb")
        key_tag(self.doc, np_, kinf[0], "P", std)
        removed.append(pl)
        added.append(np_)
        mapping[id(pl)] = np_
        for d in dims:
            rl = key_info(d)[1]
            n = d.copy()
            msp.add_entity(n)
            if rl == "B":
                s_, t_ = loc(d.dxf.defpoint)
                n.dxf.defpoint = glo(s_ - yt0 + yt1, t_)
                n.dxf.defpoint2 = glo(yt1, -b1)
                n.dxf.defpoint3 = glo(yt1, b1)
            elif rl == "T":
                s_, t_ = loc(d.dxf.defpoint)
                n.dxf.defpoint = glo(s_, t_ + r0 - r1)
                n.dxf.defpoint2 = glo(-r1, 0)
                n.dxf.defpoint3 = glo(yt1, -b1)
            elif rl == "D":
                for at in ("defpoint", "defpoint4"):
                    if d.dxf.hasattr(at):
                        s_, t_ = loc(d.dxf.get(at))
                        n.dxf.set(at, glo(s_ * r1 / r0, t_ * r1 / r0))
            removed.append(d)
            added.append(n)
            mapping[id(d)] = n
        f = lambda v: f"{v:.6g}".replace(".", ",")
        k = "d + t2" if N["depth"] > 0 else "d - t1"
        return (f"alezaj Ø{f(N['d'])}, canal b = {f(N['b'])}, {k} = {f(N['d'] + N['depth'])}"
                + (" (pana standard DIN 6885-1)" if std and role == "D" else ""))

    def edit_dimension(self, dim, new_value=None, side="2", fmt=None, move_to=None, rmode="auto"):
        """Modifica o cota. Daca new_value e dat, desenul se recalculeaza:
        cote liniare -> intindere (stretch) a tot ce e dincolo de capatul mobil;
        cote Ø/R -> cercul/arcul/gaura cotata isi schimba raza.
        Returneaza cota noua (copie) sau ridica ValueError."""
        msp = self.doc.modelspace()
        g = dim_geom(dim)
        removed, added, mapping = [], [], {}
        msg = ""
        kinf = key_info(dim) if new_value is not None else None
        if kinf and abs(new_value - g["value"]) > 1e-12 and self._key_group(kinf[0]):
            msg = self._key_edit(dim, kinf, new_value, removed, added, mapping)
        elif new_value is not None and abs(new_value - g["value"]) > 1e-12:
            if new_value <= 0:
                raise ValueError("valoarea trebuie > 0")
            rig_ = None
            if g["linear"] and side in ("1", "2"):          # cota spre un buzunar / gaura: il mutam intreg
                rig_ = self._rigid_dim(dim, g, new_value, [side], removed, added, mapping)
            if g.get("angular"):
                msg = (self._free_arm_edit(dim, g, new_value, side, removed, added, mapping, attached=True)
                       or self._disc_notch_edit(dim, g, new_value, side, removed, added, mapping)
                       or self._free_arm_edit(dim, g, new_value, side, removed, added, mapping)
                       or self._angular_edit(dim, g, new_value, side, removed, added, mapping))
            elif rig_:
                msg = rig_
            elif g["linear"]:
                u = g["u"]
                ext = bbox.extents(msp)
                tol = 1e-7 * max(1.0, ext.size.x if ext.has_data else 1.0, ext.size.y if ext.has_data else 1.0)
                delta = new_value - g["value"]
                p1, p2 = g["p1"], g["p2"]
                dot = lambda a, b: a[0] * b[0] + a[1] * b[1]
                sub = lambda a, b: (a[0] - b[0], a[1] - b[1])

                def outward(pm, pf):
                    s = 1.0 if dot(sub(pm, pf), u) >= 0 else -1.0
                    return (u[0] * s, u[1] * s)
                # ---- rezolvare cu cote impuse: se cauta linia (liniile) de intindere care lasa
                # neschimbate toate cotele impuse; preferinta = capatul ales, cat mai aproape de el
                tlinks = tangent_links(self._profile_items())     # tangentele de pastrat
                scope = self._dim_scope(g)                        # doar piesele pe care sta cota
                prep = stretch_prep(msp if scope is None else [e for e in msp if id(e) in scope])
                pts_, arcs_, lines_ = prep
                lockd = [(d, dim_geom(d)) for d in msp
                         if d.dxftype() == "DIMENSION" and d is not dim and is_locked(d)]
                if scope is not None:                             # cotele impuse ale altor piese nu conteaza
                    keys_ = set(pts_) | {_nkey(P[1]) for P, _ in arcs_}      # capete + centre de cerc / arc
                    lockd = [(d, gg) for d, gg in lockd
                             if any(_nkey(q) in keys_ for q in (dim_meas_points(d) or []))]
                lockd = [(d, gg) for d, gg in lockd if gg["linear"] or (gg.get("angular") and gg["vertex"])]
                # punctele fixe aflate pe geometria intinsa (nod sau pe un element) nu au voie sa se miste
                keyset_ = set(pts_) | {_nkey(P[1]) for P, _ in arcs_}
                fix_block = [False]
                fixp = [p for p in fixed_points(self.doc)
                        if _nkey(p) in keyset_ or any(prim_dist(P, p) < 1e-6 for P in lines_)
                        or any(prim_dist(P, p) < 1e-6 for P, _ in arcs_)]

                def rsh(mv, p):
                    sx = sy = 0.0
                    for pm, uo, d in mv:
                        if dot(sub(p, pm), uo) >= -tol:
                            sx, sy = sx + uo[0] * d, sy + uo[1] * d
                    return sx, sy

                def pred(gg, svf):
                    if gg.get("angular"):
                        mv_ = lambda p: (p[0] + svf(p)[0], p[1] + svf(p)[1])
                        return ang_value(mv_(gg["vertex"]), mv_(gg["p1"]), mv_(gg["p2"]))
                    a, b = gg["p1"], gg["p2"]
                    sa, sb = svf(a), svf(b)
                    a2, b2 = (a[0] + sa[0], a[1] + sa[1]), (b[0] + sb[0], b[1] + sb[1])
                    if gg["kind"] == "aliniata":
                        return math.dist(a2, b2)
                    return abs(dot(sub(b2, a2), gg["u"]))

                def evaluate(mv):
                    nd, ash = stretch_plan(msp, mv, tol, prep)
                    svf = lambda p: nd.get(_nkey(p)) or rsh(mv, p)
                    bad = [d for d, gg in lockd if abs(pred(gg, svf) - gg["value"]) > 1e-6]
                    fixmv = any(abs(svf(p)[0]) > 1e-9 or abs(svf(p)[1]) > 1e-9 for p in fixp)
                    if fixmv and abs(pred(g, svf) - new_value) <= 1e-6:
                        fix_block[0] = True                  # varianta buna, dar ar muta un punct fix
                    ok = abs(pred(g, svf) - new_value) <= 1e-6 and not bad and not fixmv
                    if ok:                                     # liniile nu au voie sa se intoarca / anuleze
                        for P in lines_:
                            a, b = P[1], P[2]
                            sa, sb = svf(a), svf(b)
                            a2, b2 = (a[0] + sa[0], a[1] + sa[1]), (b[0] + sb[0], b[1] + sb[1])
                            if math.dist(a2, b2) < 1e-6 or any(
                                    dot(sub(b, a), uo) * dot(sub(b2, a2), uo) < -1e-12 for _, uo, _ in mv):
                                ok = False
                                break
                    return ok, bad, (nd, ash)

                def cut_list(pm, pf):
                    uo = outward(pm, pf)
                    tm, tf = dot(pm, uo), dot(pf, uo)
                    ts = {tm}
                    for p in list(pts_.values()) + [P[1] for P, _ in arcs_]:
                        t = dot(p, uo)
                        if tf + tol < t < tm - tol:
                            ts.add(t)
                    return [((pm[0] - uo[0] * (tm - t), pm[1] - uo[1] * (tm - t)), uo) for t in sorted(ts, reverse=True)]

                c2, c1 = cut_list(p2, p1), cut_list(p1, p2)
                single2 = [("2", [(pm, uo, delta)]) for pm, uo in c2]
                single1 = [("1", [(pm, uo, delta)]) for pm, uo in c1]
                pairs = sorted(((i + j, i, j) for i in range(min(len(c2), 40)) for j in range(min(len(c1), 40))))
                symm = [("sym", [(c2[i][0], c2[i][1], delta / 2), (c1[j][0], c1[j][1], delta / 2)])
                        for _, i, j in pairs]
                order = {"2": single2 + single1 + symm, "1": single1 + single2 + symm,
                         "sym": symm + single2 + single1}[side if side in ("1", "2", "sym") else "2"]
                chosen, fails = None, []
                for k_, (sd, mv) in enumerate(order[:2000]):
                    ok, bad, plan_ = evaluate(mv)
                    if ok:
                        chosen = (k_, sd, mv, plan_)
                        break
                    if bad:
                        fails.append({id(d) for d in bad})
                if chosen is None:
                    # FASIE: se muta doar portiunea dintre capatul cotei si o a doua taietura mai departe (ex. o
                    # crestatura in marginea piesei); marginile raman pe loc, liniile care trec prin taieturi se
                    # lungesc / scurteaza. Dintre solutiile bune: cea care schimba cele mai putine alte cote.
                    alld = [(d, dim_geom(d)) for d in msp
                            if d.dxftype() == "DIMENSION" and d is not dim and not is_locked(d)]
                    alld = [(d, gg) for d, gg in alld if gg["linear"] or (gg.get("angular") and gg["vertex"])]
                    if scope is not None:
                        alld = [(d, gg) for d, gg in alld
                                if any(_nkey(q) in keys_ for q in (dim_meas_points(d) or []))]

                    def band_list(pm, pf):
                        uo = outward(pm, pf)
                        tm = dot(pm, uo)
                        ts = sorted({round(dot(p, uo), 9) for p in list(pts_.values()) + [P[1] for P, _ in arcs_]
                                     if dot(p, uo) > tm + tol})
                        out_, prev = [], tm
                        for t in ts:
                            c = (prev + t) / 2
                            prev = t
                            out_.append([(pm, uo, delta), ((pm[0] + uo[0] * (c - tm), pm[1] + uo[1] * (c - tm)),
                                                           uo, -delta)])
                        return out_
                    sides_ = [side, {"1": "2", "2": "1"}[side]] if side in ("1", "2") else ["2", "1"]
                    best = None
                    for sd in sides_:
                        pm_, pf_ = (p2, p1) if sd == "2" else (p1, p2)
                        for i_, mv in enumerate(band_list(pm_, pf_)[:60]):
                            ok, bad, plan_ = evaluate(mv)
                            if not ok:
                                if bad:
                                    fails.append({id(d) for d in bad})
                                continue
                            nd_, _ash = plan_
                            svf = lambda p, nd_=nd_, mv=mv: nd_.get(_nkey(p)) or rsh(mv, p)
                            changed = sum(1 for d, gg in alld if abs(pred(gg, svf) - gg["value"]) > 1e-6)
                            key = (changed, sides_.index(sd), i_)
                            if best is None or key < best[0]:
                                best = (key, sd, mv, plan_)
                    if best:
                        chosen = (0, best[1], best[2], best[3])
                if chosen is None:                 # intinderea nu merge: buzunarul de la celalalt capat, intreg
                    other_ = {"1": ["2"], "2": ["1"], "sym": ["2", "1"]}.get(side, ["2", "1"])
                    rig2 = self._rigid_dim(dim, g, new_value, other_, removed, added, mapping)
                    if rig2:
                        chosen = "rigid"
                        msg = rig2
                if chosen == "rigid":
                    pass
                elif chosen is None:
                    if fails:
                        common = set.intersection(*fails) or set.union(*fails)
                        names = [f"{gg['kind']} {gg['value']:.6g}".replace(".", ",") for d, gg in lockd if id(d) in common]
                        raise ValueError("nu exista solutie care sa respecte cotele impuse: " + "; ".join(names)
                                         + ". Debifati 'Cota impusa' la una dintre ele sau alegeti alta cota.")
                    if fix_block[0]:
                        raise ValueError("punctele fixe nu lasa nicio parte a piesei sa se miste pentru aceasta cota - "
                                         "scoateti un punct fix (▾ Puncte fixe, click pe el) sau alegeti alta cota")
                    raise ValueError("nu exista o intindere valida (profilul s-ar intoarce peste el)")
                else:
                    k_, sd, moves, (node, arc_sh) = chosen
                    cut_info = ""
                    if len(moves) == 2 and abs(moves[1][2] + moves[0][2]) < 1e-15 and moves[1][2] != 0:
                        pb_ = moves[1][0]
                        cut_info += (f"; s-a mutat doar fasia dintre capatul {sd} si X={pb_[0]:.4f} Y={pb_[1]:.4f} "
                                     "(marginile raman pe loc)")
                    if lockd:
                        cut_info = f"; {len(lockd)} cote impuse respectate"
                        pmv = moves[0][0]
                        if sd != side or (sd != "sym" and math.dist(pmv, p2 if sd == "2" else p1) > tol):
                            cut_info += (f", intindere la X={pmv[0]:.4f} Y={pmv[1]:.4f}"
                                         + (" (capatul " + {"1": "1", "2": "2", "sym": "simetric"}[sd] + ")"))
                    K = _nkey
                    nz = lambda v: abs(v[0]) > 1e-15 or abs(v[1]) > 1e-15

                    def rshift(p):
                        sx = sy = 0.0
                        for pm, uo, d in moves:
                            if dot(sub(p, pm), uo) >= -tol:
                                sx, sy = sx + uo[0] * d, sy + uo[1] * d
                        return sx, sy

                    def sv(p):
                        return node.get(K(p)) or rshift(p)

                    def shift(p):
                        s = sv(p)
                        return round(p[0] + s[0], 10) + 0.0, round(p[1] + s[1], 10) + 0.0

                    for e in list(msp):
                        t = e.dxftype()
                        if scope is not None and t != "DIMENSION" and id(e) not in scope:
                            continue                       # alta piesa: nu se atinge
                        if t in ("ARC", "CIRCLE"):
                            s = arc_sh.get(_akey(ent_prims(e)[0]))
                            if not s:
                                continue
                            fn = lambda p, s=s: (round(p[0] + s[0], 10) + 0.0, round(p[1] + s[1], 10) + 0.0)
                        elif t == "DIMENSION" and (e.dimtype & 7) in (3, 4):
                            gg = dim_geom(e)               # cota Ø/R urmeaza cercul/arcul ei
                            s = sv(gg["center"]) if scope is None else node.get(K(gg["center"]), (0.0, 0.0))
                            if not nz(s):
                                continue
                            fn = lambda p, s=s: (round(p[0] + s[0], 10) + 0.0, round(p[1] + s[1], 10) + 0.0)
                        elif t == "DIMENSION" and scope is not None:
                            mk = {K(q) for q in (dim_meas_points(e) or [])}
                            if not any(nz(node.get(k, (0.0, 0.0))) for k in mk):
                                continue                   # cota altei piese / nemiscata
                            def fn(p, mk=mk):              # punctele masurate: dupa nodul lor; pozitia: ca zona
                                k = K(p)
                                if k in node:
                                    s_ = node[k]
                                elif k in mk:
                                    s_ = (0.0, 0.0)
                                else:
                                    s_ = rshift(p)
                                return round(p[0] + s_[0], 10) + 0.0, round(p[1] + s_[1], 10) + 0.0
                        else:
                            if not any(nz(sv((q[0], q[1]))) for q in ent_points(e)):
                                continue
                            fn = shift
                        n = e.copy()
                        msp.add_entity(n)
                        map_entity(n, fn)
                        removed.append(e)
                        added.append(n)
                        mapping[id(e)] = n
                    nobj = len(added)

                    def predc(P):
                        s = arc_sh.get(_akey(P)) or rshift(P[1])
                        return (round(P[1][0] + s[0], 10) + 0.0, round(P[1][1] + s[1], 10) + 0.0)
                    nt = self._tangents_or_rollback(tlinks, shift, predc, lambda P: P[2], removed, added)
                    msg = (f"desen intins cu {delta:+.7g} mm ({nobj} obiecte modificate, arcele mutate intregi{cut_info}"
                           + (f"; {nt} tangente refacute" if nt else "") + ")")
                    nd_ = mapping.get(id(dim))
                    if nd_ is not None and abs(dim_geom(nd_)["value"] - new_value) > 1e-6:
                        msg += (f" – ATENTIE: cota a iesit {dim_geom(nd_)['value']:.7g}, deoarece un arc legat de "
                                "ambele capete s-a mutat; folositi cealalta parte sau simetric")
            elif g.get("center") is not None:
                c, r0 = g["center"], g["r"]
                r1 = new_value / 2 if g["kind"] == "diametru" else new_value
                k = r1 / r0
                tol = 1e-6 * max(1.0, r0)
                same = lambda cc, rr: math.dist(cc, c) <= tol and abs(rr - r0) <= tol
                sc = lambda p: (round(c[0] + (p[0] - c[0]) * k, 10) + 0.0, round(c[1] + (p[1] - c[1]) * k, 10) + 0.0)
                tlinks = tangent_links(self._profile_items())     # tangentele de pastrat
                items = []
                for e in msp:
                    if e.dxftype() in ("LINE", "ARC", "LWPOLYLINE", "POLYLINE"):
                        try:
                            items.append((e, ent_prims(e)))
                        except Exception:
                            pass
                # mod: "cerc" = centrul ramane fix, tangentele urmeaza; "racordare" = arcul se reface intre laturi
                rm = rmode
                plan = None
                if rm not in ("cerc", "racordare"):
                    if g["kind"] == "diametru" or self.center_anchored(c, r0, tol):
                        rm = "cerc"
                    else:
                        # racordare de colt = arc sub 180° intre doua laturi; capetele de parghie (arc >= 180°,
                        # infasurat de tangente) si cercurile raman "cerc cu centru fix"
                        spans = [_span(P) for _, ps in items for P in ps if P[0] == "A" and same(P[1], P[2])]
                        corner = bool(spans) and all(s < 180 + 1e-4 for s in spans)   # 180° = capat de canal
                        plan = refillet_plan(items, c, r0, r1, tol) if corner else ({}, [])
                        rm = "racordare" if corner and (isinstance(plan, str) or plan[1]) else "cerc"
                        if rm == "cerc":
                            plan = None
                if rm == "racordare":
                    plan = plan or refillet_plan(items, c, r0, r1, tol)
                    if isinstance(plan, str):
                        raise ValueError(plan)
                    lists, moved_arcs = plan
                else:
                    lists, moved_arcs = {}, []
                    radial = lambda p: sc(p) if abs(math.dist(p, c) - r0) <= tol else p
                    for e, prims in self._profile_items():
                        new, ch = [], False
                        for P in prims:
                            if P[0] == "A" and same(P[1], P[2]):
                                new.append(("A", P[1], r1, P[3], P[4], P[5]))
                                ch = True
                            elif P[0] == "L":
                                a2, b2 = radial(P[1]), radial(P[2])
                                ch = ch or a2 != P[1] or b2 != P[2]
                                new.append(("L", a2, b2))
                            else:
                                new.append(P)
                        if ch:
                            lists[id(e)] = [e, new]
                for P_old, _ in moved_arcs:                    # cotele impuse legate de capetele racordarii
                    ends_old = _prim_ends(P_old)
                    for d in msp:
                        if d.dxftype() == "DIMENSION" and d is not dim and is_locked(d):
                            gg = dim_geom(d)
                            if gg["linear"] and any(math.dist(q, x) < 1e-6 for q in (gg["p1"], gg["p2"])
                                                    for x in ends_old):
                                raise ValueError(f"cota impusa {gg['kind']} {gg['value']:.6g} e legata de capatul "
                                                 "racordarii si s-ar modifica. Debifati 'Cota impusa' la ea.")
                for e, prims in lists.values():
                    removed.append(e)
                    added += self._rebuild(e, prims)
                    mapping[id(e)] = None
                new_ids = {id(n) for n in added}
                for e in list(msp):
                    t = e.dxftype()
                    hit = False
                    if id(e) in mapping or id(e) in new_ids:
                        continue
                    if t == "DIMENSION" and (e.dimtype & 7) in (3, 4) and moved_arcs:
                        gg = dim_geom(e)
                        if same(gg["center"], gg["r"]):
                            A = moved_arcs[0][1]                       # cota urmeaza racordarea noua
                            nc, a, b = A[1], e.dxf.defpoint, e.dxf.defpoint4
                            ref = (a.x, a.y) if (e.dimtype & 7) == 4 else gg["center"]
                            dx, dy = b.x - ref[0], b.y - ref[1]
                            L = math.hypot(dx, dy) or 1.0
                            ux, uy = dx / L, dy / L
                            n = e.copy()
                            msp.add_entity(n)
                            if (e.dimtype & 7) == 4:
                                n.dxf.defpoint = (nc[0], nc[1], 0.0)
                            else:
                                n.dxf.defpoint = (nc[0] - ux * r1, nc[1] - uy * r1, 0.0)
                            n.dxf.defpoint4 = (nc[0] + ux * r1, nc[1] + uy * r1, 0.0)
                            removed.append(e)
                            added.append(n)
                            mapping[id(e)] = n
                            continue
                    if t in ("CIRCLE", "ARC"):
                        hit = same((e.dxf.center.x, e.dxf.center.y), e.dxf.radius)
                    elif t in ("LWPOLYLINE", "POLYLINE"):
                        prims = ent_prims(e)
                        hit = bool(prims) and all(P[0] == "A" and same(P[1], P[2]) for P in prims)
                    elif t == "DIMENSION" and (e.dimtype & 7) in (3, 4):
                        gg = dim_geom(e)
                        hit = same(gg["center"], gg["r"])
                    if not hit:
                        continue
                    n = e.copy()
                    msp.add_entity(n)
                    if t in ("CIRCLE", "ARC"):
                        n.dxf.radius = r1
                    elif t == "DIMENSION":
                        for a in ("defpoint", "defpoint4"):
                            n.dxf.set(a, (*sc(n.dxf.get(a)), 0.0))
                    else:
                        map_entity(n, sc)
                    removed.append(e)
                    added.append(n)
                    mapping[id(e)] = n
                nobj = len(added)
                nt = 0
                if rm == "cerc":
                    nt = self._tangents_or_rollback(tlinks, radial, lambda P: P[1],
                                                    lambda P: r1 if same(P[1], P[2]) else P[2], removed, added)
                msg = f"raza {r0:.7g} → {r1:.7g} ({nobj} obiecte modificate"
                msg += (", racordare refacuta tangent)" if moved_arcs else
                        f", centrul fix{f', {nt} tangente refacute' if nt else ''})")
            else:
                raise ValueError("tip de cota nesuportat pentru recalculare")
        newdim = mapping.get(id(dim))
        if newdim is None:
            newdim = dim.copy()
            msp.add_entity(newdim)
            removed.append(dim)
            added.append(newdim)
        if move_to is not None:
            newdim.dxf.defpoint = (move_to[0], move_to[1], 0.0)
        for n in added:
            if n.dxftype() == "DIMENSION":
                ov = n.override()
                if n is newdim and fmt:
                    for k_, v_ in fmt.get("vars", {}).items():
                        ov[k_] = v_
                    tol_ = fmt.get("tol")
                    if tol_:
                        ov.set_tolerance(tol_[0], tol_[1], hfactor=0.7, dec=fmt["vars"].get("dimdec"))
                    else:
                        ov["dimtol"], ov["dimlim"] = 0, 0
                    n.dxf.text = fmt.get("text", "")
                    spec_ = fmt.get("spec")
                    tol_tag(self.doc, n, *(spec_ or (None,)))
                    ov.commit()
                ti_ = tol_info(n)                      # ISO 286 / 2768: abaterile urmeaza valoarea cotei
                if ti_:
                    try:
                        up_, dn_ = tol_dev(ti_[0], ti_[1], dim_geom(n)["value"])
                        cur = self.dim_tol(n)
                        if cur is None or abs(cur[0] - up_) > 1e-9 or abs(cur[1] - dn_) > 1e-9:
                            ov.set_tolerance(up_, -dn_, hfactor=0.7, dec=ov.get("dimdec", 4))
                            ov.commit()
                    except ValueError:
                        pass
                ov.render()
        fv_ = self._fix_violations(removed, added)
        if fv_:                                       # un punct fix s-ar muta: totul se anuleaza
            for n in added:
                try:
                    msp.delete_entity(n)
                except Exception:
                    pass
            raise ValueError(f"punctul fix ({fv_[0][0]:.6g}; {fv_[0][1]:.6g}) s-ar muta - alegeti celalalt capat, "
                             "alta cota sau scoateti punctul fix")
        for e in removed:
            msp.unlink_entity(e)
        self.added_dims.append(("replace", removed, added))
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()
        self.set_status("Cota modificata" + (f": {msg}" if msg else "") + ".  Ctrl+Z = anuleaza")
        return newdim

    def fix_on(self, ents):
        """Punctele fixe aflate pe elementele date (capat / centru) sau care sunt chiar printre ele."""
        fx = fixed_points(self.doc)
        if not fx:
            return []
        nodes = geom_nodes(ents) + [(e.dxf.location.x, e.dxf.location.y) for e in ents if is_fix_point(e)]
        return [p for p in fx if any(abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6 for q in nodes)]

    def fix_moved(self, ents, mtx):
        """Punctele fixe de pe elementele date pe care transformarea mtx le-ar muta."""
        out = []
        for p in self.fix_on(ents):
            q = mtx.transform((p[0], p[1], 0.0))
            if abs(q.x - p[0]) > 1e-6 or abs(q.y - p[1]) > 1e-6:
                out.append(p)
        return out

    def _fix_watch(self, item):
        """Plasa de siguranta pentru orice operatie: daca un punct fix s-ar fi mutat, operatia se anuleaza."""
        if getattr(self, "_fix_skip", False) or self.doc is None:
            return
        _, removed, added = item[:3]
        bad = self._fix_violations(removed, added)
        locs = lambda L: [(e.dxf.location.x, e.dxf.location.y) for e in L if is_fix_point(e)]
        r_, a_ = locs(removed), locs(added)
        bad += [p for p in a_ if not any(abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6 for q in r_)]
        if bad:
            self.after_idle(lambda: self._fix_rollback(item, bad[0]))

    def _fix_rollback(self, item, p):
        if not self.added_dims or self.added_dims[-1] is not item:
            return
        self.undo_dim()
        self.set_status(f"Operatie anulata: punctul fix ({p[0]:.6g}; {p[1]:.6g}) s-ar fi mutat. Punctele fixe raman pe "
                        "loc pana le scoateti (▾ langa Editeaza cota -> Puncte fixe, click pe punct).")

    def _fix_violations(self, removed, added):
        """Punctele fixe care erau capat / centru al unui element scos si nu mai sunt al niciunuia dupa modificare."""
        fx = fixed_points(self.doc)
        if not fx:
            return []
        before = geom_nodes(removed)
        rid = {id(e) for e in removed}
        after = geom_nodes([e for e in self.doc.modelspace() if id(e) not in rid])
        near = lambda p, L: any(abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6 for q in L)
        return [p for p in fx if near(p, before) and not near(p, after)]

    # ------------------------------------------------------------ intindere / comprimare cu mouse-ul
    def fix_click(self, x, y):
        """Puncte fixe: click pe un punct al desenului = punct fix nou; click pe un punct fix = il scoate."""
        msp = self.doc.modelspace()
        tol = self.px_tol(12)
        for e in msp:
            if is_fix_point(e):
                p = e.dxf.location
                if math.hypot(p.x - x, p.y - y) <= tol:
                    msp.unlink_entity(e)
                    self._fix_skip = True
                    try:
                        self.added_dims.append(("replace", [e], []))
                    finally:
                        self._fix_skip = False
                    self._fix_done(f"Punct fix scos ({p.x:.6g}; {p.y:.6g})")
                    return
        sx, sy, sn = self.snap_point(x, y)
        if sn is not True:
            self.set_status("Puncte fixe: click pe un punct al desenului (capat, centru, mijloc, intersectie) - "
                            "agatarea (F3) trebuie sa fie pornita")
            return
        if FIX_LAYER not in self.doc.layers:
            self.doc.layers.add(FIX_LAYER, color=30)
        if FIX_APPID not in self.doc.appids:
            self.doc.appids.new(FIX_APPID)
        e = msp.add_point((sx, sy), dxfattribs={"layer": FIX_LAYER})
        e.set_xdata(FIX_APPID, [(1000, "FIX")])
        self._fix_skip = True
        try:
            self.added_dims.append(("replace", [], [e]))
        finally:
            self._fix_skip = False
        self._fix_done(f"Punct fix pus in ({sx:.6g}; {sy:.6g})")

    def _fix_done(self, msg):
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()
        n = len(fixed_points(self.doc))
        self.set_status(f"{msg}. Puncte fixe: {n}.  Click pe alt punct = inca unul, pe un punct fix = il scoate;  "
                        "apoi Editeaza cota -> trageti capatul unei cote.  Ctrl+Z = anuleaza")

    def draw_fixed(self):
        """Simbolul punctelor fixe pe ecran (triunghi portocaliu cu baza hasurata, ca un reazem)."""
        fx = fixed_points(self.doc)
        if not fx:
            return
        xs, ys = zip(*fx)
        self.ax.plot(xs, ys, linestyle="none", marker="^", ms=12, mfc="#ff8a00", mec="#5a2a00", mew=1.2,
                     zorder=6, scalex=False, scaley=False)
        self.ax.plot(xs, ys, linestyle="none", marker="o", ms=3.5, mfc="#5a2a00", mec="#5a2a00", zorder=7,
                     scalex=False, scaley=False)

    def dim_end_at(self, x, y, px=10):
        """Capatul (p1 / p2) al unei cote liniare aflat la cel mult px pixeli de (x, y) -> (cota, '1'/'2') sau None."""
        best, bd = None, None
        T = self.ax.transData.transform
        cx, cy = T((x, y))
        for d in self.doc.modelspace().query("DIMENSION"):
            if (d.dimtype & 7) not in (0, 1):
                continue
            g = dim_geom(d)
            for side, p in (("1", g["p1"]), ("2", g["p2"])):
                qx, qy = T(p)
                dd = math.hypot(qx - cx, qy - cy)
                if dd <= px and (bd is None or dd < bd):
                    best, bd = (d, side), dd
        return best

    def _stretch_step(self):
        """Pasul de rotunjire la tragere: cel mai mic pas de cel putin ~3 pixeli."""
        bb = self.ax.get_window_extent()
        mmpx = (self.ax.get_xlim()[1] - self.ax.get_xlim()[0]) / max(bb.width, 1)
        for st in (0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 10.0):
            if st >= 3 * mmpx:
                return st
        return 10.0

    def stretch_start(self, dim, side, ev):
        g = dim_geom(dim)
        pm, pf = (g["p2"], g["p1"]) if side == "2" else (g["p1"], g["p2"])
        u = g["u"]
        s0 = 1.0 if (pm[0] - pf[0]) * u[0] + (pm[1] - pf[1]) * u[1] >= 0 else -1.0
        self._sd = dict(dim=dim, g=g, side=side, pm=pm, pf=pf, u=u, s0=s0, px=(ev.x, ev.y), carry=False,
                        cur=g["value"], v0=g["value"], applied=None, job=None)
        nfx = len(fixed_points(self.doc))
        self.set_status(f"Intindere: cota {g['value']:.6g} - trageti capatul (sau click, mutati, click); valoarea se "
                        f"poate tasta in caseta + Enter.  Puncte fixe: {nfx}.  Esc = renunta")
        self.di.reset()

    def stretch_motion(self, ev):
        sd = self._sd
        x, y, sn = self.snap_point(ev.xdata, ev.ydata)
        pf, u, s0 = sd["pf"], sd["u"], sd["s0"]
        v = ((x - pf[0]) * u[0] + (y - pf[1]) * u[1]) * s0
        st = self._stretch_step()
        if sn is not True:
            v = round(v / st) * st
        v = max(v, st)
        sd["cur"] = v
        self._ensure_overlay()
        end = (pf[0] + s0 * u[0] * v, pf[1] + s0 * u[1] * v)
        nx, ny = -u[1], u[0]
        t = 4 * st
        self._preview.set_data([pf[0], end[0], np.nan, end[0] - nx * t, end[0] + nx * t],
                               [pf[1], end[1], np.nan, end[1] - ny * t, end[1] + ny * t])
        self._marker.set_data([x] if sn else [], [y] if sn else [])
        self.di.sync()
        self.di.update_live(x, y)
        self.di.follow_mouse(ev)
        self._blit_overlay()
        if sd["job"]:
            self.after_cancel(sd["job"])
        sd["job"] = self.after(220, lambda v_=v: self.stretch_preview(v_))

    def stretch_preview(self, v):
        """Piesa intinsa la valoarea v, desenata real (se reface la fiecare oprire a mouse-ului)."""
        sd = getattr(self, "_sd", None)
        if not sd:
            return
        sd["job"] = None
        if sd["applied"] is not None and abs(sd["applied"] - v) < 1e-12:
            return
        self._stretch_undo()
        try:
            self.edit_dimension(sd["dim"], v, side=sd["side"])
            sd["applied"] = v
            self.set_status(f"Intindere: {sd['v0']:.6g} -> {v:.6g} (previzualizare).  Click / Enter = gata, "
                            "Esc = renunta")
        except ValueError as ex:
            self.set_status(f"Intindere la {v:.6g}: {ex}")

    def _stretch_undo(self):
        sd = getattr(self, "_sd", None)
        if sd and sd["applied"] is not None:
            self.undo_dim()
            sd["applied"] = None

    def stretch_finish(self, v):
        """Valoarea finala (click, eliberarea mouse-ului sau Enter in caseta)."""
        sd = getattr(self, "_sd", None)
        if not sd:
            return
        if sd["job"]:
            self.after_cancel(sd["job"])
            sd["job"] = None
        ok = True
        if sd["applied"] is None or abs(sd["applied"] - v) > 1e-12:
            self._stretch_undo()
            try:
                self.edit_dimension(sd["dim"], v, side=sd["side"])
            except ValueError as ex:
                ok = False
                self.set_status(f"Intindere la {v:.6g}: {ex}")
        self._sd = None
        if self._preview is not None:
            self._preview.set_data([], [])
        if ok:
            self.set_status(f"Cota {sd['v0']:.6g} -> {v:.6g}: piesa intinsa / comprimata.  Ctrl+Z = anuleaza.  "
                            + MODE_HINT.get("dimedit", ""))
        self.di.reset()
        self.canvas.draw_idle()

    def stretch_cancel(self):
        sd = getattr(self, "_sd", None)
        if not sd:
            return
        if sd["job"]:
            self.after_cancel(sd["job"])
        self._stretch_undo()
        self._sd = None
        if self._preview is not None:
            self._preview.set_data([], [])

    # ------------------------------------------------------------ elemente de constructie + profil
    def cons_menu(self, w):
        mnu = tk.Menu(self, tearoff=0)
        mnu.add_checkbutton(label="Linii infinite si arce -> cercuri intregi", variable=self.cons_inf,
                            onvalue=True, offvalue=False)
        mnu.add_separator()
        mnu.add_command(label="Selecteaza toate elementele de constructie", command=self.cons_select_all)
        mnu.add_command(label="Sterge toate elementele de constructie", command=self.cons_delete_all)
        mnu.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())

    def cons_select_all(self):
        if self.doc is None:
            return
        self.sel = [e for e in self.doc.modelspace() if is_cons_entity(e)]
        self.draw_selection()
        self.set_status(f"{len(self.sel)} elemente de constructie selectate. Constructie = le face din nou contur "
                        "(liniile infinite raman de constructie).")

    def cons_delete_all(self):
        if self.doc is None:
            return
        old = [e for e in self.doc.modelspace() if is_cons_entity(e)]
        if not old:
            self.set_status("Nu exista elemente de constructie in desen.")
            return
        self.replace_entities(old, [], f"{len(old)} elemente de constructie sterse.  Ctrl+Z = anuleaza")
        self.sel = []
        self.draw_selection()

    def cons_toggle(self):
        """Selectia: contur -> elemente de constructie (strat CONSTRUCTIE; optional linii infinite si cercuri
        intregi); daca selectia are numai elemente de constructie: inapoi in contur (strat 0)."""
        if self.doc is None:
            return
        sel = [e for e in self.sel if e.is_alive]
        if not sel:
            self.set_status("Constructie: selectati intai elementele (Selectare: click = tot conturul, Ctrl+click = "
                            "un element), apoi apasati Constructie.")
            return
        msp = self.doc.modelspace()
        ensure_cons_layer(self.doc)
        conv = [e for e in sel if not is_cons_entity(e) and e.dxftype() in ("LINE", "ARC", "CIRCLE", "LWPOLYLINE",
                                                                             "POLYLINE")]
        removed, added, skipped = [], [], 0
        at = {"layer": CONS_LAYER}
        if conv:
            inf = self.cons_inf.get()
            keys = set()
            for o in msp:                                   # ce exista deja (fara dubluri)
                try:
                    if o.dxftype() == "XLINE":
                        (px, py), (dx, dy) = xline_pd(o)
                        if dx < -1e-12 or (abs(dx) <= 1e-12 and dy < 0):
                            dx, dy = -dx, -dy
                        keys.add(("X", round(dx, 7), round(dy, 7), round(px * dy - py * dx, 6)))
                    elif o.dxftype() == "CIRCLE" and is_cons_entity(o):
                        keys.add(("C", round(o.dxf.center.x, 6), round(o.dxf.center.y, 6), round(o.dxf.radius, 6)))
                except Exception:
                    pass
            for e in conv:
                if inf:
                    try:
                        prims = ent_prims(e)
                    except Exception:
                        continue
                    for P in prims:
                        if P[0] == "L":
                            dx, dy = P[2][0] - P[1][0], P[2][1] - P[1][1]
                            L = math.hypot(dx, dy)
                            if L < 1e-12:
                                continue
                            dx, dy = dx / L, dy / L
                            if dx < -1e-12 or (abs(dx) <= 1e-12 and dy < 0):
                                dx, dy = -dx, -dy
                            k = ("X", round(dx, 7), round(dy, 7), round(P[1][0] * dy - P[1][1] * dx, 6))
                            if k not in keys:
                                keys.add(k)
                                added.append(msp.add_xline((P[1][0], P[1][1]), (dx, dy), dxfattribs=at))
                        else:
                            k = ("C", round(P[1][0], 6), round(P[1][1], 6), round(P[2], 6))
                            if k not in keys:
                                keys.add(k)
                                added.append(msp.add_circle(P[1], P[2], dxfattribs=at))
                else:
                    n = e.copy()
                    msp.add_entity(n)
                    n.dxf.layer = CONS_LAYER
                    added.append(n)
                removed.append(e)
            msg = (f"{len(removed)} elemente transformate in {len(added)} elemente de constructie"
                   + (" (linii infinite, cercuri intregi)" if inf else "")
                   + ". Profil + click intr-o zona inchisa = profilul ei.  Ctrl+Z = anuleaza")
        else:
            for e in sel:
                if not is_cons_entity(e):
                    continue
                if e.dxftype() in INF_TYPES:
                    skipped += 1
                    continue
                n = e.copy()
                msp.add_entity(n)
                n.dxf.layer = "0"
                removed.append(e)
                added.append(n)
            msg = (f"{len(removed)} elemente de constructie facute din nou contur"
                   + (f"; {skipped} linii infinite raman de constructie (nu au capete)" if skipped else "")
                   + ".  Ctrl+Z = anuleaza")
        for e in removed:
            msp.unlink_entity(e)
        if removed or added:
            self.added_dims.append(("replace", removed, added))
            self.modified = True
        self.sel = []
        self.draw_selection(draw=False)
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()
        self.set_status(msg)

    def consprof_click(self, x, y):
        """Profil: click intr-o zona inchisa de elementele de constructie -> contur (strat 0)."""
        try:
            rings = region_profile(self.doc, (x, y))
        except ValueError as ex:
            self.set_status(f"Profil: {ex}")
            return
        msp = self.doc.modelspace()
        ents = []
        for r in rings:
            if r[0] == "CIRCLE":
                ents.append(msp.add_circle(r[1], r[2]))
            else:
                ents.append(msp.add_lwpolyline(r[1], format="xyb", close=True))
        self.added_dims.append(ents)
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()
        nseg = sum(len(r[1]) for r in rings if r[0] == "POLY")
        self.set_status(f"Profil generat: contur inchis cu {nseg} segmente" +
                        (f" + {len(rings) - 1} contur(uri) interior(oare)" if len(rings) > 1 else "")
                        + ". Click in alta zona = alt profil; Esc = gata.  Ctrl+Z = anuleaza")

    def thread_place_click(self):
        if getattr(self, "thread_dialog", None) is not None and self.thread_dialog.winfo_exists():
            self.thread_dialog.start_place("click")

    def thread_place_box(self):
        if getattr(self, "thread_dialog", None) is not None and self.thread_dialog.winfo_exists():
            self.thread_dialog.start_place("box")

    def open_thread(self):
        if getattr(self, "thread_dialog", None) is not None and self.thread_dialog.winfo_exists():
            self.thread_dialog.destroy()
        self.thread_dialog = ThreadDialog(self)

    def open_tolerances(self):
        if getattr(self, "tol_dialog", None) is not None and self.tol_dialog.winfo_exists():
            self.tol_dialog.destroy()
        self.tol_dialog = ToleranceDialog(self)

    def tol_menu(self, w):
        mnu = tk.Menu(self, tearoff=0)
        mnu.add_command(label="Baza de tolerante ISO 286 / ISO 2768…", command=self.open_tolerances)
        mnu.add_command(label="Copie a desenului la media tolerantelor (pentru CNC)", command=self.tol_mean_copy)
        mnu.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())

    @staticmethod
    def dim_tol(d):
        """(abatere superioara, abatere inferioara) [mm] ale cotei sau None (fara toleranta / limite)."""
        try:
            ov = d.override()
            if not ov.get("dimtol", 0) or ov.get("dimlim", 0):
                return None
            return float(ov.get("dimtp", 0.0) or 0.0), -float(ov.get("dimtm", 0.0) or 0.0)
        except Exception:
            return None

    def tol_mean_copy(self):
        """Desen nou (copie) in care fiecare cota cu toleranta nesimetrica e adusa la mijlocul tolerantei;
        cotele raman tolerate ±(jumatate din toleranta). Originalul nu se modifica."""
        import io as _io
        if self.doc is None:
            messagebox.showinfo("Media tolerantelor", "Deschideti intai un desen.")
            return
        items, sym, skip = [], 0, 0
        for d in self.doc.modelspace().query("DIMENSION"):
            t = self.dim_tol(d)
            if t is None:
                continue
            g = dim_geom(d)
            off = (t[0] + t[1]) / 2
            if abs(off) < 1e-12:
                sym += 1
                continue
            if not (g["linear"] or g.get("center") is not None) or g.get("angular"):
                skip += 1
                continue
            items.append((d.dxf.handle, g["value"], g["value"] + off, t))
        if not items:
            messagebox.showinfo("Media tolerantelor",
                                "Nu exista cote cu toleranta nesimetrica (ex. H7, g6, +0,05/0)."
                                + (f"\n{sym} cote au toleranta simetrica (±) - media este chiar valoarea lor."
                                   if sym else ""))
            return
        if not self.confirm_discard():
            return
        src = os.path.basename(self.doc_path) if self.doc_path else "desen"
        buf = _io.StringIO()
        self.doc.write(buf)
        buf.seek(0)
        new = ezdxf.read(buf)
        MID = "DXFMGR_MEDIE"
        if MID not in new.appids:
            new.appids.new(MID)
        locked0 = {}
        for k, (hnd, v0, v1, t) in enumerate(items):
            e = new.entitydb.get(hnd)
            if e is None:
                continue
            e.set_xdata(MID, [(1000, str(k))])
            locked0[k] = is_locked(e)
        self._cancel_fmt()
        self.doc, self.doc_path, self.current_id = new, None, None
        self.added_dims, self.picks, self.sel = [], [], []
        self.collect_geometry()

        def find(k):
            for e in self.doc.modelspace().query("DIMENSION"):
                try:
                    if e.has_xdata(MID) and e.get_xdata(MID)[0].value == str(k):
                        return e
                except Exception:
                    pass
            return None
        done, fails = {}, {}
        for _pass in range(3):
            for k, (hnd, v0, v1, t) in enumerate(items):
                d = find(k)
                if d is None or abs(dim_geom(d)["value"] - v1) <= 1e-9:
                    if d is not None:
                        done[k] = True
                        set_locked(self.doc, d, True)       # nu se mai strica la urmatoarele cote
                    continue
                try:
                    nd = self.edit_dimension(d, new_value=v1, side="2")
                    set_locked(self.doc, nd, True)
                    done[k] = True
                    fails.pop(k, None)
                except Exception as ex:
                    fails[k] = str(ex)
            if all(find(k) is not None and abs(dim_geom(find(k))["value"] - items[k][2]) <= 1e-9
                   for k in range(len(items)) if k not in fails):
                break
        lines = []
        for k, (hnd, v0, v1, t) in enumerate(items):
            d = find(k)
            if d is None:
                continue
            set_locked(self.doc, d, locked0.get(k, False))
            d.discard_xdata(MID)
            ok_ = k not in fails and abs(dim_geom(d)["value"] - v1) <= 1e-9
            if ok_:                                         # toleranta devine simetrica in jurul mediei
                h_ = (t[0] - t[1]) / 2
                ov = d.override()
                ov.set_tolerance(h_, h_, hfactor=0.7, dec=ov.get("dimdec", 4))
                d.dxf.text = ""
                tol_tag(self.doc, d, None)
                ov.commit()
                ov.render()
            f = lambda v: f"{v:.6f}".rstrip("0").rstrip(".").replace(".", ",")
            lines.append(f"{'✔' if ok_ else '✖'} {dim_geom(d)['kind']} {f(v0)} -> {f(v1)}"
                         + ("" if ok_ else f"  ({fails.get(k, 'nu s-a putut')})"))
        self.added_dims = []
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()
        nok = sum(1 for s_ in lines if s_.startswith("✔"))
        self.set_status(f"Copie la media tolerantelor (din {src}): {nok} din {len(items)} cote modificate. "
                        "Desen NOU, nesalvat - Salveaza ca… / In baza. Originalul a ramas neschimbat.")
        messagebox.showinfo("Media tolerantelor",
                            f"Copie a desenului {src} la media tolerantelor.\n\n" + "\n".join(lines[:40])
                            + ("\n…" if len(lines) > 40 else "")
                            + (f"\n\n{sym} cote cu toleranta simetrica (±) raman la fel." if sym else "")
                            + (f"\n{skip} cote unghiulare nu se modifica." if skip else "")
                            + "\n\nCopia NU este salvata: Salveaza ca… sau In baza.")

    def open_gear(self):
        if getattr(self, "gear_dialog", None) is not None and self.gear_dialog.winfo_exists():
            self.gear_dialog.lift()
            return
        self.gear_dialog = GearDialog(self)

    def open_polygon(self):
        if getattr(self, "poly_dialog", None) is not None and self.poly_dialog.winfo_exists():
            self.poly_dialog.destroy()
        self.poly_dialog = PolygonDialog(self)

    def open_key(self):
        if getattr(self, "key_dialog", None) is not None and self.key_dialog.winfo_exists():
            self.key_dialog.destroy()
        self.key_dialog = KeyDialog(self)

    def open_coords(self):
        if self.doc is None:
            self.new_drawing()
            if self.doc is None:
                return
        if getattr(self, "coord_dialog", None) is not None and self.coord_dialog.winfo_exists():
            self.coord_dialog.lift()
            return
        self.coord_dialog = CoordDialog(self)

    def manual_path(self):
        """Manualul PDF: langa program (copia de lucru) sau in folderul manual/ (clona din GitHub)."""
        for p in (os.path.join(BASE, MANUAL_NAME), os.path.join(BASE, "manual", MANUAL_NAME)):
            if os.path.isfile(p):
                return p
        return None

    def open_manual(self):
        p = self.manual_path()
        if not p:
            messagebox.showwarning("Manual", f"Nu gasesc manualul {MANUAL_NAME} langa program\n({BASE})\n"
                                             "si nici in subfolderul manual.")
            return
        try:
            os.startfile(p)
            self.set_status(f"Manual deschis: {p}")
        except Exception as ex:
            messagebox.showerror("Manual", f"Nu pot deschide manualul:\n{p}\n\n{ex}")

    def open_tutorials(self):
        if getattr(self, "tut_dialog", None) is not None and self.tut_dialog.winfo_exists():
            self.tut_dialog.lift()
            return
        self.tut_dialog = TutorialDialog(self)

    def open_stanta(self):
        """Fereastra Stanta (modulul stanta.py) pentru piesa din desenul curent (selectia sau tot desenul)."""
        if self.doc is None:
            messagebox.showinfo("Stanta", "Deschideti intai desenul piesei.")
            return
        stanta = load_stanta()
        if stanta is None:
            messagebox.showinfo("Stanta", "Modulul Stanta (stanta.py) nu este instalat in aceasta varianta.")
            return
        d = getattr(self, "stanta_dialog", None)
        if d is not None and d.winfo_exists():
            d.from_app(quiet=True)
            d.lift()
            return
        self.stanta_dialog = stanta.StantaWindow(self, self)

    def demo_stanta(self):
        """Tutorial / verificari: piesa exemplu pentru stanta (placuta cu capat rotunjit si 3 gauri) pe desen nou."""
        stanta = load_stanta()
        if stanta is None:
            return
        if self.doc is None:
            self.new_drawing()
        stanta.demo_add(self.doc.modelspace())
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()

    def open_dxf_check(self, clean=False):
        """Verificare DXF (clean=False) sau Curatare DXF (clean=True) pentru desenul deschis."""
        if self.doc is None:
            messagebox.showinfo("Verificare DXF", "Deschideti intai un desen.")
            return
        d = getattr(self, "dxf_dialog", None)
        if d is not None and d.winfo_exists():
            d.set_mode(clean)
            d.report = []
            d.refresh()
            d.lift()
            return
        self.dxf_dialog = DxfCheckDialog(self, clean)

    def demo_bad_dxf(self):
        """Desen demonstrativ cu probleme tipice de DXF importat (tutorial / verificari)."""
        if self.doc is None:
            self.new_drawing()
        msp = self.doc.modelspace()
        for a, b in (((0, 0), (100, 0)), ((100, 0), (100, 60)), ((100, 60), (0, 60)), ((0, 60), (0, 0.005)),
                     ((100, 0), (0, 0)), ((20, 30), (50, 30)), ((40, 30), (70, 30))):
            msp.add_line(a, b)
        msp.add_line((10, 10, 3), (30, 10, 3))
        msp.add_arc((-30, 45), 8, 0, 90, dxfattribs={"extrusion": (0, 0, -1)})
        if "DEMO_BLOC" not in self.doc.blocks:
            blk = self.doc.blocks.new("DEMO_BLOC")
            blk.add_circle((0, 0), 4)
        msp.add_blockref("DEMO_BLOC", (80, 45))
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()

    def open_dxf_clean(self):
        self.open_dxf_check(clean=True)

    def convert_pld_folder(self, folder=None, ask=True):
        """Conversie in masa: fiecare .pld din folder (si subfoldere) -> .dxf alaturi; raport in folder."""
        if folder is None:
            folder = filedialog.askdirectory(title="Folderul cu fisiere .pld (se cauta si in subfoldere)")
        if not folder:
            return None
        n = sum(1 for _r, _d, f in os.walk(folder) for x in f if x.lower().endswith(".pld"))
        if not n:
            messagebox.showinfo("Conversie PLD", "Nu am gasit fisiere .pld in folderul ales.")
            return None
        if ask and not messagebox.askyesno(
                "Conversie PLD", f"Am gasit {n} fisiere .pld. Le convertesc in DXF?\n\n"
                "DXF-ul se scrie langa fiecare .pld, cu acelasi nume. Fisierele .pld si DXF-urile existente nu se "
                "modifica (daca exista deja nume.dxf, se scrie nume_pld.dxf)."):
            return None
        self.config(cursor="watch")

        def prog(i, k, path):
            if i % 10 == 0 or i == k:
                self.set_status(f"Conversie PLD: {i} / {k}  {os.path.basename(path)}")
                self.update()
        try:
            rep = pld_convert_folder(folder, prog)
        finally:
            self.config(cursor="")
        lines = [f"Conversie PLD -> DXF  {datetime.datetime.now():%d.%m.%Y %H:%M}", f"Folder: {folder}", "",
                 f"Fisiere .pld: {rep['total']}", f"Convertite: {rep['ok']}",
                 f"Sarite (exista deja nume.dxf si nume_pld.dxf): {rep['sarite']}",
                 f"Fara geometrie: {rep['goale']}", f"Erori: {len(rep['erori'])}", ""]
        if rep["cu_intreruperi"]:
            lines += ["De verificat (conturul are intreruperi):"] + rep["cu_intreruperi"] + [""]
        if rep["fara_geometrie"]:
            lines += ["Fara geometrie (nu s-a scris DXF):"] + rep["fara_geometrie"] + [""]
        if rep["erori"]:
            lines += ["Erori:"] + [f"{a}: {b}" for a, b in rep["erori"]]
        rp = os.path.join(folder, "conversie_pld_raport.txt")
        try:
            with open(rp, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
        except OSError:
            rp = None
        msg = (f"Convertite: {rep['ok']} din {rep['total']}\nFara geometrie: {rep['goale']}\n"
               f"De verificat (intreruperi): {len(rep['cu_intreruperi'])}\nErori: {len(rep['erori'])}")
        self.set_status("Conversie PLD terminata: " + msg.replace("\n", "; "))
        if ask:
            messagebox.showinfo("Conversie PLD", msg + (f"\n\nRaport: {rp}" if rp else ""))
        return rep

    def demo_pld(self):
        """Tutorial / verificari: deseneaza in desenul curent exemplul exemplu_kovoprog.pld (convertit)."""
        if self.doc is None:
            self.new_drawing()
        src, _info = pld_doc(os.path.join(BASE, PLD_EXAMPLE))
        msp = self.doc.modelspace()
        for e in src.modelspace():
            a = {"layer": e.dxf.layer}
            if a["layer"] not in self.doc.layers:
                self.doc.layers.add(a["layer"], color=8)
            if e.dxftype() == "LINE":
                msp.add_line(e.dxf.start, e.dxf.end, dxfattribs=a)
            elif e.dxftype() == "ARC":
                msp.add_arc(e.dxf.center, e.dxf.radius, e.dxf.start_angle, e.dxf.end_angle, dxfattribs=a)
            elif e.dxftype() == "CIRCLE":
                msp.add_circle(e.dxf.center, e.dxf.radius, dxfattribs=a)
        self.modified = True
        self.collect_geometry()
        self.render(keep_view=True)
        self.update_info()

    def open_holes(self):
        if self.doc is None:
            messagebox.showinfo("Tabel gauri", "Deschideti intai un desen.")
            return
        if self.hole_dialog is not None:
            self.hole_dialog.refresh()
            self.hole_dialog.lift()
            return
        self.hole_dialog = HoleDialog(self)

    def hole_table_at(self, x, y):
        """Click dreapta pe tabelul de gauri (sau pe un numar de langa gauri) -> fereastra Tabel gauri pentru
        editare (marime, zecimale, Ø burghiu, Filet); randul gaurii atinse e selectat. True daca a fost tabelul."""
        e = self.pick_entity(x, y, px=6, filt=lambda o: o.dxftype() in ("LINE", "TEXT")
                             and o.dxf.get("layer", "0").upper() == "TABEL_GAURI")
        if e is None:
            return False
        self.open_holes()
        dlg = self.hole_dialog
        if dlg is None:
            return False
        dlg.load_settings()
        dlg.refresh()
        nr = e.dxf.text.strip() if e.dxftype() == "TEXT" else ""
        if nr.isdigit() and dlg.tree.exists(nr):
            dlg.tree.selection_set(nr)
            dlg.tree.see(nr)
        dlg.lift()
        dlg.focus_set()
        self.set_status("Tabel gauri: dublu click pe Ø burghiu / Filet = editare; A− / A+ = marime; Zecimale. "
                        "Tabelul din desen se actualizeaza imediat (Ctrl+Z = anuleaza).")
        return True

    def open_drill(self):
        """Postprocesor Fidia: fereastra Gaurire G8x (pozitii din tabelul de gauri, ciclu, scula)."""
        if self.doc is None:
            messagebox.showinfo("Gaurire", "Deschideti intai un desen cu gauri.")
            return
        self.show_panel("post")
        if self.drill_dialog is not None and self.drill_dialog.winfo_exists():
            self.drill_dialog.load_rows()
            self.drill_dialog.lift()
            return
        if not find_holes(self.doc):
            messagebox.showinfo("Gaurire", "Nu am gasit gauri rotunde in desen.")
            return
        self.drill_dialog = DrillDialog(self)

    def open_mill(self):
        """Postprocesor Fidia: fereastra Frezare contur exterior / interior / pocket (traseul centrului frezei)."""
        if self.doc is None:
            messagebox.showinfo("Frezare", "Deschideti intai un desen cu contururi inchise.")
            return
        self.show_panel("post")
        if self.mill_dialog is not None and self.mill_dialog.winfo_exists():
            self.mill_dialog.lift()
            return
        self.mill_dialog = MillDialog(self)

    def post_new_program(self):
        """Program nou in postprocesor, fara intrebare (tutoriale)."""
        self.post_ops.clear()
        self.post_tab.refresh()
        self.show_panel("post")

    # ------------------------------------------------------------ export
    def _load_rec_doc(self, rec):
        if rec["id"] == self.current_id and self.doc is not None:
            return self.doc        # include cotele inca nesalvate
        return read_dxf(os.path.join(STORE, rec["fisier"]))

    def _export_sheets(self, recs, folder, fmt, bw):
        files, errors = [], []
        for k, rec in enumerate(recs, 1):
            self.set_status(f"Export {k}/{len(recs)}: {rec['cod']}")
            self.update_idletasks()
            try:
                doc = self._load_rec_doc(rec)
                p = os.path.join(folder, f"{safe_name(rec['cod'])}_{safe_name(rec['denumire'])[:40]}.pdf")
                sheet_to_pdf(doc, rec, p, fmt, bw)
                files.append(p)
            except Exception as ex:
                errors.append(f"{rec['cod']}: {ex}")
        return files, errors

    def export_pdf(self):
        recs = self.target_records()
        if not recs:
            messagebox.showinfo("Export PDF", "Nu exista desene in lista.")
            return
        opt = ExportDialog(self, len(recs)).result
        if not opt:
            return
        folder = os.path.join(OUT, f"Desene_{datetime.datetime.now():%Y%m%d_%H%M%S}")
        os.makedirs(folder, exist_ok=True)
        self.config(cursor="watch")
        try:
            files, errors = self._export_sheets(recs, folder, opt["fmt"], opt["bw"])
            if opt["merge"] and len(files) > 1:
                merge_pdfs(files, os.path.join(folder, "_Toate_desenele.pdf"))
        finally:
            self.config(cursor="")
        msg = f"{len(files)} PDF-uri create in:\n{folder}"
        if errors:
            msg += "\n\nErori:\n" + "\n".join(errors)
        self.set_status(f"Export terminat: {folder}")
        messagebox.showinfo("Export PDF", msg)
        open_path(folder)

    def make_order(self):
        recs = self.target_records()
        if not recs:
            messagebox.showinfo("Nota de comanda", "Nu exista desene in lista.")
            return
        res = OrderDialog(self, self.db, recs).result
        if not res:
            return
        info, items = res["info"], res["items"]
        nr = info["numar"]
        folder = os.path.join(OUT, f"Comanda_{safe_name(nr)}_{datetime.date.today():%Y%m%d}")
        os.makedirs(folder, exist_ok=True)
        self.config(cursor="watch")
        try:
            files, errors = [], []
            if res["attach"]:
                files, errors = self._export_sheets(recs, folder, res["fmt"], res["bw"])
                info["anexe"] = f"{len(files)} desen(e) – " + ", ".join(i["cod"] for i in items)
            nota = os.path.join(folder, f"Nota_comanda_{safe_name(nr)}.pdf")
            order_pdf(nota, info, items)
            final = nota
            if files:
                final = os.path.join(folder, f"Comanda_{safe_name(nr)}_completa.pdf")
                merge_pdfs([nota] + files, final)
        except Exception as ex:
            messagebox.showerror("Eroare", f"Nu am putut genera nota de comanda:\n{ex}")
            return
        finally:
            self.config(cursor="")
        # memoreaza setarile si numarul urmator
        self.db.set_setting("beneficiar", info["beneficiar"])
        self.db.set_setting("ultim_furnizor", info["furnizor"])
        self.db.set_setting("intocmit", info["intocmit"])
        if nr.isdigit():
            self.db.set_setting("nr_comanda_urmator", int(nr) + 1)
        self.db.add_order(nr, info["data"], info["furnizor"], info["termen"],
                          "; ".join(f"{i['cod']} x {i['cantitate']} {i['um']}" for i in items), final)
        msg = f"Nota de comanda creata:\n{final}"
        if errors:
            msg += "\n\nErori la desene:\n" + "\n".join(errors)
        self.set_status(f"Nota de comanda nr. {nr} creata")
        messagebox.showinfo("Nota de comanda", msg)
        open_path(final)

    def on_close(self):
        if self.confirm_discard():
            self.destroy()
            sync_on_exit()

    def destroy(self):
        if getattr(self, "_tc_job", None):
            try:
                self.after_cancel(self._tc_job)
            except Exception:
                pass
            self._tc_job = None
        if getattr(self, "_fmt_job", None):
            try:
                self.after_cancel(self._fmt_job)
            except Exception:
                pass
            self._fmt_job = None
        super().destroy()


def autotest(report):
    """Verificare rapida, fara ecran (pentru varianta portabila): DXF_Manager.exe --autotest raport.txt"""
    lines, ok = [], True

    def chk(name, fn):
        nonlocal ok
        try:
            r = fn()
            lines.append(f"OK    {name}: {r}")
        except Exception as ex:
            ok = False
            import traceback
            lines.append(f"EROARE {name}: {ex!r}\n{traceback.format_exc()}")
    lines.append(f"BASE={BASE}  DATA={DATA_DIR}  FROZEN={FROZEN}")
    app = App()
    app.attributes("-alpha", 0.0)
    app.update()
    tmp = os.path.join(OUT, "_autotest")
    os.makedirs(tmp, exist_ok=True)

    def draw():
        app.modified = False
        app.new_drawing()
        app.modified = False
        msp = app.doc.modelspace()
        msp.add_lwpolyline([(0, 0), (100, 0), (100, 60), (0, 60)], close=True)
        msp.add_circle((30, 30), 5)
        app.collect_geometry()
        app.render(keep_view=False)
        return len(msp)
    chk("desen nou", draw)
    chk("poligon (shapely)", lambda: round(profile_props(list(app.doc.modelspace()))["area_net"], 6))
    chk("pocket / regiune (shapely)", lambda: len(region_profile.__code__.co_varnames) > 0)

    def mill():
        rect = [{"k": "L", "s": a, "e": b} for a, b in zip([(0, 0), (100, 0), (100, 60), (0, 60)],
                                                           [(100, 0), (100, 60), (0, 60), (0, 0)])]
        plan = mill_plan("pocket", [(rect, "outer"), (circle_segs((30, 30), 5), "island")], 8, 0.2, 4)
        if isinstance(plan, str):
            raise ValueError(plan)
        op = dict(kind="pocket", o=(0, 0), ra=2, zs=25, F=800, FA=240, depth=4, vs=2, plan=plan, D=8,
                  tool="Carbura", z=3, T=1, S=4000, ramp=3, stock_r=0.2)
        n = len(fidia_program([op], dict(name="T", z0=0, zend=100)))
        return f"pocket D8, {n} linii"
    chk("frezare contur / pocket (Fidia)", mill)
    chk("filet / tolerante", lambda: (thread_data(*thread_parse("M10"))["drill"], iso_fit("H7", 25)))
    chk("cota", lambda: (app.doc.modelspace().add_linear_dim(base=(50, -10), p1=(0, 0), p2=(100, 0),
                                                             dimstyle="EZDXF", override=app.dim_override())
                         .render(), "ok")[1])
    p_dxf = os.path.join(tmp, "test.dxf")
    chk("salvare + citire DXF", lambda: (app.doc.saveas(p_dxf), len(read_dxf(p_dxf).modelspace()))[1])
    chk("export profil R12", lambda: write_machine_dxf(os.path.join(tmp, "profil.dxf"),
                                                      [e for e in app.doc.modelspace() if is_profile_entity(e)]))
    rec = {"cod": "TEST", "denumire": "Autotest", "destinatie": "", "descriere": ""}
    chk("PDF desen (matplotlib)", lambda: (sheet_to_pdf(app.doc, rec, os.path.join(tmp, "a.pdf")),
                                           os.path.getsize(os.path.join(tmp, "a.pdf")))[1])
    chk("PDF nota (reportlab)", lambda: (order_pdf(os.path.join(tmp, "n.pdf"), {
        "numar": "1", "data": today(), "furnizor": "", "beneficiar": "", "termen": "", "observatii": "",
        "anexe": ""}, [dict(cod="TEST", denumire="Autotest", destinatie="", descriere="", cantitate="1", um="buc")]),
        os.path.getsize(os.path.join(tmp, "n.pdf")))[1])
    def stanta_chk():
        stanta = load_stanta()
        if stanta is None:
            return "modulul nu este inclus (varianta doar DXF)"
        r = stanta.proiect(stanta.piece_from_doc(stanta.demo_doc()), stanta.params_default())
        files = stanta.export_all(r, os.path.join(tmp, "stanta"), "exemplu")
        assert abs(r["p"] - 31.2) < 1e-9 and len(files) == 11 and r.get("con") and not r["errs"], (r["p"], len(files), r["errs"])
        return f"pas {r['p']} B {r['B']} F {round(r['F'] / 1000, 2)} kN, {len(files)} fisiere"
    chk("stanta progresiva", stanta_chk)
    chk("unire PDF (PyMuPDF)", lambda: (merge_pdfs([os.path.join(tmp, "a.pdf"), os.path.join(tmp, "n.pdf")],
                                                  os.path.join(tmp, "m.pdf")), "ok")[1])

    def xl():
        import openpyxl
        wb = openpyxl.Workbook()
        wb.active["A1"] = 1
        wb.save(os.path.join(tmp, "t.xlsx"))
        return "ok"
    chk("Excel (openpyxl)", xl)
    chk("baza de desene", lambda: len(app.db.search(None, "")))
    chk("manual gasit", lambda: next((p for p in (os.path.join(BASE, MANUAL_NAME),
                                                  os.path.join(BASE, "manual", MANUAL_NAME)) if os.path.isfile(p)),
                                     "NU"))
    app.modified = False
    app.destroy()
    shutil.rmtree(tmp, ignore_errors=True)
    lines.append("TOTAL " + ("OK" if ok else "EROARE"))
    with open(report, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def sync_script():
    """sincronizare.py: langa program (depozitul git) sau cel indicat de Sincronizeaza.bat din copia de lucru
    (~/Desktop/DXF_Manager). None = nu exista (ex. varianta portabila)."""
    p = os.path.join(BASE, "sincronizare.py")
    if os.path.isfile(p):
        return p
    try:
        with open(os.path.join(BASE, "Sincronizeaza.bat"), encoding="utf-8", errors="ignore") as f:
            m = re.search(r'"([^"]*sincronizare\.py)"', f.read())
        if m and os.path.isfile(m.group(1)):
            return m.group(1)
    except OSError:
        pass
    return None


def sync_on_exit():
    """La inchiderea programului: sincronizare automata cu GitHub intr-o fereastra separata (programul se inchide
    imediat; fereastra se inchide singura daca totul e in regula, ramane deschisa la eroare)."""
    if FROZEN or os.environ.get("DXF_NO_SYNC"):
        return None
    script = sync_script()
    if not script:
        return None
    import subprocess
    py = sys.executable
    if os.path.basename(py).lower() == "pythonw.exe":
        py = os.path.join(os.path.dirname(py), "python.exe")
    args = [py, script, "--la-inchidere"]
    try:
        if os.name == "nt":
            subprocess.Popen(args, cwd=os.path.dirname(script), creationflags=subprocess.CREATE_NEW_CONSOLE)
        else:
            subprocess.Popen(args, cwd=os.path.dirname(script), start_new_session=True)
    except OSError as ex:
        logging.warning("sincronizare la inchidere: %s", ex)
        return None
    return args


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--autotest":
        autotest(sys.argv[2])
    else:
        App().mainloop()
