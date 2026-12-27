"""Contururile exacte ale unui text (din fontul Windows), pentru textul gravat sau in relief pe o piesa. Fara Qt.

Un text = `Litere`: lista de bucati, fiecare [conturul, gol, gol...]; un contur = lista de elemente ca ale desenelor (L si S).
Coordonatele: mijlocul textului in origine. Contururile se salveaza in piesa: pe un calculator fara fontul acela textul ramane la fel."""
import copy
import functools
import itertools

import numpy as np
import shapely

from . import profile

# (numele aratat, familia, grosimea)
FONTURI = (("Arial", "Arial", 400), ("Arial ingrosat", "Arial", 700), ("Arial Narrow", "Arial Narrow", 400), ("Verdana", "Verdana", 400),
           ("Calibri", "Calibri", 400), ("Consolas", "Consolas", 400), ("Courier New", "Courier New", 400),
           ("Times New Roman", "Times New Roman", 400), ("ISOCPEUR", "ISOCPEUR", 400))
RAND = 1.6                                       # distanta dintre randuri, in inaltimi de litera


class Litere:
    """Contururile unui text; `nr` = numele lor in cheile rezultatelor tinute minte."""
    _nr = itertools.count(1)

    def __init__(self, bucati, profile_=None):
        self.bucati, self.nr = bucati, next(self._nr)
        if profile_:
            self.profile = profile_

    def __repr__(self):
        return f"Litere({self.nr})"

    @functools.cached_property
    def profile(self):
        return [[profile.Profil(list(range(len(c))), c) for c in b] for b in self.bucati]

    @functools.cached_property
    def arie(self):
        return sum(b[0].arie - sum(g.arie for g in b[1:]) for b in self.profile)

    @functools.cached_property
    def poligon(self):
        return shapely.unary_union([shapely.Polygon(b[0].pts, [g.pts for g in b[1:]]).buffer(0) for b in self.profile])

    @functools.cached_property
    def triunghiuri(self):
        """Interiorul literelor, pentru afisare (N x 3 x 2)."""
        g = shapely.get_parts(shapely.constrained_delaunay_triangles(self.poligon))
        return shapely.get_coordinates(g).reshape(-1, 4, 2)[:, :3]


def _dus(p, x, y):
    """Profilul mutat cu (x, y)."""
    M = np.eye(4)
    M[:2, 3] = x, y
    q = copy.copy(p)
    q.lant, q.pts = [profile.mutat(e, M) for e in p.lant], p.pts + (x, y)
    q.poligon = shapely.Polygon(q.pts)
    q.xmin, q.xmax, q.ymin, q.ymax = p.xmin + x, p.xmax + x, p.ymin + y, p.ymax + y
    return q


@functools.lru_cache(1)
def fonturi():
    """Fonturile din lista care sunt pe acest calculator: [(numele, familia, grosimea)]."""
    from ezdxf.fonts import fonts
    fm = fonts.font_manager
    if not fm.has_font("arial.ttf"):
        fonts.build_system_font_cache()
    are = {(f.family.lower(), f.is_bold) for f in fm._font_cache._cache.values() for f in [f.font_face]} \
        if hasattr(fm, "_font_cache") else None
    return [x for x in FONTURI if are is None or (x[1].lower(), x[2] >= 600) in are] or [FONTURI[0]]


def _elemente(cale):
    """Un contur ezdxf -> elementele lui."""
    from ezdxf.path import Command
    out, a = [], cale.start
    for c in cale.commands():
        b = c.end
        P = [a, c.ctrl, b] if c.type == Command.CURVE3_TO else [a, c.ctrl1, c.ctrl2, b] if c.type == Command.CURVE4_TO else [a, b]
        P = [[round(p.x, 6), round(p.y, 6)] for p in P]
        a = b
        if np.hypot(*np.subtract(P[-1], P[0])) < 1e-4:
            continue
        v, w = np.subtract(P[1], P[0]), np.subtract(P[-1], P[0])
        n = len(P) - 1
        if n == 1 or n == 2 and abs(v[0] * w[1] - v[1] * w[0]) < 1e-5 * (w @ w):
            out.append({"t": "L", "a": P[0], "b": P[-1], "strat": "0"})
        else:
            out.append({"t": "S", "deg": n, "P": P, "W": [], "U": [0.0] * (n + 1) + [1.0] * (n + 1), "strat": "0"})
    if out:                                      # inchis exact
        p, q = profile.capete(out[0])[0], profile.capete(out[-1])[1]
        if np.hypot(*np.subtract(p, q)) > 1e-4:
            out.append({"t": "L", "a": list(q), "b": list(p), "strat": "0"})
        elif out[-1]["t"] == "L":
            out[-1]["b"] = list(p)
        else:
            out[-1]["P"][-1] = list(p)
    return out


@functools.lru_cache(200)
def _glifa(t, familia, grosime, h):
    """O litera -> (bucatile ei, ca profile, cu inceputul in origine; latimea)."""
    from ezdxf.addons import text2path
    from ezdxf.fonts import fonts
    f = fonts.FontFace(family=familia, weight=grosime)
    font = fonts.make_font(fonts.find_font_file_name(f) or "arial.ttf", h)
    if not t.strip():
        return [], font.text_width("n" + t + "n") - font.text_width("nn")
    cai = [_elemente(c) for c in text2path.make_paths_from_str(t, f, size=h)]
    P = [profile.Profil(list(range(len(c))), c) for c in cai if len(c) > 1]
    P.sort(key=lambda p: -p.arie)
    ad = [sum(q.poligon.buffer(0).contains(p.poligon.representative_point()) for q in P[:i]) for i, p in enumerate(P)]
    out = []
    for i, p in enumerate(P):                    # para = plin; golurile lui sunt cele de la adancimea urmatoare, din el
        if ad[i] % 2 == 0:
            out.append([p] + [q for j, q in enumerate(P) if ad[j] == ad[i] + 1 and p.poligon.contains(q.poligon.representative_point())])
    return out, font.text_width("n" + t + "n") - font.text_width("nn")


def scrie(text, font, h):
    """Contururile textului (cu mai multe randuri, centrate). font = numele din FONTURI, h = inaltimea literelor mari."""
    _n, familia, grosime = next((f for f in fonturi() if f[0] == font), fonturi()[0])
    bucati, randuri = [], text.rstrip().split("\n")
    for k, r in enumerate(randuri):
        x, loc = 0.0, []
        for t in r.strip():
            b, w = _glifa(t, familia, grosime, h)
            loc.append((b, x))
            x += w
        y = h * RAND * ((len(randuri) - 1) / 2 - k) - h / 2
        for b, x0 in loc:
            bucati += [[_dus(c, x0 - x / 2, y) for c in z] for z in b]
    return Litere([[c.lant for c in b] for b in bucati], bucati)
