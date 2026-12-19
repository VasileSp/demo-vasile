# -*- coding: utf-8 -*-
"""Ruleaza IN FreeCAD (GUI): deschide proiectul stantei si aplica culorile pieselor.

Proiectul e construit de fc_stanta.py pe consola (FreeCAD fara GUI nu are culori de afisare): fiecare piesa are
proprietatile Culoare / Transparenta; aici le aplicam pe vederea 3D, aratam ansamblul si salvam (culorile raman in
fisier). Calea fisierului: variabila de mediu STANTA_FCSTD.
"""
import os

import FreeCAD as App
import FreeCADGui as Gui

path = os.environ.get("STANTA_FCSTD", "")
QUIT = bool(os.environ.get("STANTA_FC_EXIT"))      # rulare din aplicatie: minimizat, se inchide singur
if QUIT:
    try:
        Gui.getMainWindow().showMinimized()
    except Exception:
        pass
if path and os.path.isfile(path):
    doc = App.openDocument(path)
    changed = False
    for o in doc.Objects:
        vo = getattr(o, "ViewObject", None)
        if vo is None:
            continue
        if hasattr(o, "Culoare"):
            try:
                c = tuple(o.Culoare)[:3]
                if tuple(round(x, 3) for x in vo.ShapeColor[:3]) != tuple(round(x, 3) for x in c):
                    vo.ShapeColor = c
                    changed = True
                t = int(getattr(o, "Transparenta", 0))
                if vo.Transparency != t:
                    vo.Transparency = t
                    changed = True
            except Exception:
                pass
        if o.TypeId == "Part::Feature" and not getattr(o, "Visibility", True) and vo.Visibility:
            vo.Visibility = False
            changed = True
    try:
        v = Gui.getDocument(doc.Name).ActiveView
        v.viewIsometric()
        v.fitAll()
    except Exception:
        pass
    if changed:
        try:
            doc.save()
        except Exception:
            pass
if QUIT:
    os._exit(0)
