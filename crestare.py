"""Crestare cu DIVIZARE unghiulara (presa de crestat tole): un singur poanson de crestatura, tola (semifabricatul
rotund, cu alezajul / exteriorul deja taiat) se roteste cu 360/Z grade la fiecare cursa.

Folosita la tolele mari (stator / rotor) unde o stanta progresiva completa ar fi prea mare: semifabricatul rotund
se decupeaza separat, apoi crestaturile se fac una cate una pe masa divizoare.
"""
import math

from shapely import affinity
from shapely.geometry import Point
from shapely.ops import unary_union

import stanta_calc as sc


def contours_with_notches(piece):
    """Contururile cu crestaturi ale piesei: [(nume, segs, exterior?, rezultatul split_notches)]."""
    out = []
    for i, h in enumerate(piece["holes"]):
        sp = sc.split_notches(h, False)
        if sp and sp["kind"] == "cerc":
            out.append((f"Alezaj {i + 1} (crestaturi spre exterior)", h, False, sp))
    sp = sc.split_notches(piece["outer"], True)
    if sp and sp["kind"] == "cerc":
        out.append(("Contur exterior (crestaturi spre interior)", piece["outer"], True, sp))
    for k, ip in enumerate(piece.get("inner", [])):
        sp = sc.split_notches(ip["outer"], True)
        if sp and sp["kind"] == "cerc":
            out.append((f"Piesa interioara {k + 1} - exterior (crestaturi deschise)", ip["outer"], True, sp))
    return out


def analiza(piece, s, tau, spm, ke=0.07):
    """Pentru fiecare contur cu crestaturi: Z, unghiul de divizare, forta pe cursa, timpul pe tola.
    spm = curse pe minut ale presei de crestat."""
    res = []
    for name, segs, ext, sp in contours_with_notches(piece):
        N = sp["notches"]
        Z = len(N)
        ring = sp["P"].exterior.buffer(0.01, quad_segs=2)
        Ls = [sc._edge_cut(n.boundary, ring)[0] for n in N]
        L = max(Ls)
        F = L * s * tau
        angs = sorted((math.degrees(math.atan2(n.centroid.y - sp["c"][1], n.centroid.x - sp["c"][0])) % 360) for n in N)
        steps = [(angs[(i + 1) % Z] - angs[i]) % 360 for i in range(Z)]
        uniform = max(steps) - min(steps) < 0.05
        res.append(dict(name=name, Z=Z, ang=360.0 / Z, uniform=uniform, L=L, F=F, Fp=sc.PRESS_K * F * (1 + ke),
                        t=Z / spm * 60.0, spm=spm, c=sp["c"], R=sp["R"], ext=ext, sp=sp, angs=angs))
    return res


def frame_geom(item, k, cut_done):
    """Tola la cursa k: cercul de baza cu primele k crestaturi taiate, rotita astfel incat crestatura k sa fie sub
    poanson (sus, la 90 de grade). -> (tola (shapely), poansonul (shapely), unghi)."""
    sp = item["sp"]
    c = sp["c"]
    Z = item["Z"]
    D = sp["base"]
    n = min(k + (1 if cut_done else 0), Z)
    cut = unary_union(sp["notches"][:n]) if n else None
    if item["ext"]:
        body = D.difference(cut) if cut is not None else D
    else:
        outer = Point(c).buffer(item["R"] * 1.6 if item["R"] < 1e3 else item["R"] + 30, quad_segs=90)
        hole = unary_union([D] + ([cut] if cut is not None else []))
        body = outer.difference(hole)
    idx = min(k, Z - 1)
    a_k = item["angs"][idx] if item["uniform"] else math.degrees(math.atan2(
        sp["notches"][idx].centroid.y - c[1], sp["notches"][idx].centroid.x - c[0]))
    rot = 90.0 - a_k
    body = affinity.rotate(body, rot, origin=c)
    punch = affinity.rotate(sp["notches"][idx], rot, origin=c)
    return affinity.translate(body, -c[0], -c[1]), affinity.translate(punch, -c[0], -c[1]), rot
