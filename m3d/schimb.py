"""Desenul care pleaca in DXF Manager (cu proiectia corpurilor ca reper) si se intoarce de acolo."""
import base64
import math
import zlib

import ezdxf
import numpy as np

from . import dxf, profile, solid
from .legatura_dxfm import STRATURI

PROIECTIE, DESEN = STRATURI


def _pune(msp, e, strat, **at):
    """Un element de desen -> entitate DXF."""
    at = dict(at, layer=strat)
    if e["t"] == "L":
        msp.add_line(e["a"], e["b"], dxfattribs=at)
    elif e["t"] == "C":
        msp.add_circle(e["c"], e["r"], dxfattribs=at)
    elif e["t"] == "A":
        a, b = (e["a"], e["b"]) if e["ccw"] else (e["b"], e["a"])
        u = [math.degrees(math.atan2(q[1] - e["c"][1], q[0] - e["c"][0])) for q in (a, b)]
        msp.add_arc(e["c"], e["r"], *u, dxfattribs=at)
    else:
        s = msp.add_spline(dxfattribs=at)
        s.apply_construction_tool(profile.bspline(e))


def scrie(doc, cale, plan, o=None):
    """Fisierul pentru DXF Manager: desenul o (sau unul gol) si, pe straturi separate, proiectia corpurilor vizibile
    si celelalte desene din acelasi plan. Coordonatele sunt ale desenului."""
    pl = doc.plan(o) if o else doc.plan_ref(plan)
    if o and o.get("dxf"):                       # exact cum a fost lasat in DXF Manager, cu cotele lui
        with open(cale, "wb") as fh:
            fh.write(zlib.decompress(base64.b64decode(o["dxf"])))
        d = ezdxf.readfile(cale)
        for e in [e for e in d.modelspace() if e.dxf.get("layer", "0").upper() in STRATURI]:
            d.modelspace().delete_entity(e)
    else:
        d = ezdxf.new("R2010", setup=True)
        d.units = 4
        if o:
            sc = doc.schita(o)
            for i, e in enumerate(sc.elemente):
                if i not in sc.sterse:
                    s = e.get("strat", "0")
                    if s not in d.layers:
                        d.layers.add(s, linetype="CENTER" if e.get("aux") else "CONTINUOUS")
                    _pune(d.modelspace(), e, s)
    for s, c in ((PROIECTIE, 150), (DESEN, 141)):  # albastru: griul s-ar pierde in grila
        if s not in d.layers:
            d.layers.add(s, color=c)
    msp = d.modelspace()
    els = []
    for _k, f in doc.corpuri(vizibile=True):
        els += solid.proiectie(f, pl)
    vazut = set()
    for e in els:
        k = doc._amprenta(e, np.array)
        if k not in vazut:
            vazut.add(k)
            _pune(msp, e, PROIECTIE)
    for q in doc.desene_in(plan if o is None else o.get("plan", plan)) if o is None or "din" not in o else ():
        if o is not None and q["id"] == o["id"]:
            continue
        sc, p2 = doc.schita(q), doc.plan(q)
        if not pl.coplanar(p2):
            continue
        M = doc._trece(p2, pl)
        for i, e in enumerate(sc.elemente):
            if i not in sc.sterse and not e.get("aux"):
                _pune(msp, profile.mutat(e, M), DESEN)
    d.saveas(cale)


def citeste(doc, cale, plan, oid=None):
    """Desenul salvat in DXF Manager, fara repere -> operatia noua sau cea modificata."""
    els, info = dxf.citeste(cale, STRATURI)
    if not els:
        raise solid.EroareSolid("nu s-a desenat nimic")
    info.pop("cale", None)
    info["unitati"] = "mm (din DXF Manager)"
    with open(cale, "rb") as fh:
        pachet = base64.b64encode(zlib.compress(fh.read(), 9)).decode("ascii")
    return doc.pune_desen(els, info, pachet, plan, oid)
