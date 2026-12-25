# -*- coding: utf-8 -*-
"""Instaleaza workbench-ul FreeCAD "Stante" (Stanta Studio in FreeCAD).

    python instaleaza_workbench.py                (instalare / actualizare)
    python instaleaza_workbench.py --dezinstaleaza

Copiaza freecad_wb/Stante in folderul Mod al utilizatorului FreeCAD (%APPDATA%/FreeCAD/v1-x/Mod sau
%APPDATA%/FreeCAD/Mod) si scrie stante_cfg.json: unde este Stanta Studio si Python-ul care face calculul
(acesta, cu bibliotecile aplicatiei). Dupa instalare: reporniti FreeCAD si alegeti workbench-ul Stante.
"""
import glob
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "freecad_wb", "Stante")


def mod_dirs():
    if os.environ.get("FREECAD_USER_HOME"):                 # profil separat (verificarile invizibile)
        return [os.path.join(os.environ["FREECAD_USER_HOME"], "Mod")]
    base = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "FreeCAD")
    vers = sorted(d for d in glob.glob(os.path.join(base, "v1-*")) if os.path.isdir(d))
    if vers:
        return [os.path.join(v, "Mod") for v in vers]
    return [os.path.join(base, "Mod")]


def check_libs():
    lips = []
    for m in ("numpy", "shapely", "ezdxf", "matplotlib", "pymupdf"):
        try:
            __import__(m)
        except ImportError:
            lips.append(m)
    return lips


def main(argv):
    remove = "--dezinstaleaza" in argv
    for md in mod_dirs():
        dst = os.path.join(md, "Stante")
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        if remove:
            print(f"sters: {dst}")
            continue
        os.makedirs(md, exist_ok=True)
        shutil.copytree(SRC, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "stante_cfg.json"))
        shutil.copy2(os.path.join(HERE, "pasi.py"), dst)              # regulile de mutare, comune cu aplicatia
        py = sys.executable
        if os.path.basename(py).lower() == "pythonw.exe":
            py = os.path.join(os.path.dirname(py), "python.exe")
        with open(os.path.join(dst, "stante_cfg.json"), "w", encoding="utf-8") as fh:
            json.dump({"studio": HERE, "python": py}, fh, indent=1)
        print(f"instalat: {dst}")
        print(f"  Stanta Studio: {HERE}")
        print(f"  Python pentru calcul: {py}")
    if not remove:
        lips = check_libs()
        if lips:
            print("ATENTIE: lipsesc bibliotecile " + ", ".join(lips) + " (pip install -r requirements.txt)")
        print("Reporniti FreeCAD si alegeti workbench-ul 'Stante' (lista de workbench-uri sau View > Workbench).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
