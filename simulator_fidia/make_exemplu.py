"""Programul exemplu al simulatorului Fidia (exemplu.json), facut cu postprocesorul real din dxf_manager.py:
placa 160 x 100 x 20 - contur exterior, pocket cu insula, 4 gauri G83, 2 filete M10 G84.
Rulare: python simulator_fidia/make_exemplu.py"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import dxf_manager as dm  # noqa: E402


def rect(x0, y0, x1, y1):
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [{"k": "L", "s": a, "e": b} for a, b in zip(P, P[1:] + P[:1])]


def ops():
    part = rect(0, 0, 160, 100)
    ext = dm.mill_plan("ext", [(part, "outer")], 16, 0.0)
    pocket = dm.mill_plan("pocket", [(rect(20, 25, 90, 75), "outer"), (dm.circle_segs((55, 50), 9), "island")],
                          10, 0.2, 5)
    for p in (ext, pocket):
        if isinstance(p, str):
            raise ValueError(p)
    return [
        dict(kind="pocket", o=(0, 0), ra=2, zs=25, F=900, FA=250, depth=8, vs=4, plan=pocket, D=10, tool="Carbura",
             z=3, T=3, S=4500, ramp=3, stock_r=0.2),
        dict(cycle="G82", tool="HSS", T=1, D=10, thr="", P=None, zs=25, r=2, depth=2.5, tip=False, H=0, peck=0,
             S=1200, F=100, rigid=False, o=(0, 0),
             pts=[(1, 115, 25), (2, 145, 25), (3, 145, 75), (4, 115, 75), (5, 130, 40), (6, 130, 60)]),
        dict(cycle="G83", tool="HSS", T=2, D=8.5, thr="", P=None, zs=25, r=2, depth=25, tip=True, H=0, peck=6,
             S=950, F=120, rigid=False, o=(0, 0), pts=[(1, 115, 25), (2, 145, 25), (3, 145, 75), (4, 115, 75)]),
        dict(cycle="G84", tool="HSS", T=4, D=10, thr="M10", P=1.5, zs=25, r=4, depth=16, tip=False, H=0, peck=0,
             S=200, F=300, rigid=True, o=(0, 0), pts=[(5, 130, 40), (6, 130, 60)]),
        dict(kind="ext", o=(0, 0), ra=2, zs=25, F=800, FA=200, depth=20, vs=5, plan=ext, D=16, tool="Carbura",
             z=4, T=5, S=3200, ramp=0, stock_r=0.0),
    ]


def main():
    s = dict(name="EXEMPLU", piece="PLACA 160 X 100 X 20 (EXEMPLU SIMULATOR)", z0=0.0, zend=100.0,
             origin="COLT STANGA-JOS")
    data = dm.fidia_sim_data(ops(), s, (0, 0, 160, 100))
    data["stock"]["th"] = 20.0
    with open(os.path.join(HERE, "exemplu.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=True)
    with open(os.path.join(HERE, "exemplu.nc"), "w", encoding="ascii", newline="\r\n") as f:
        f.write("\n".join(data["nc"]) + "\n")
    print(f"exemplu.json: {len(data['nc'])} linii, scule {sorted(data['tools'])}, semifabricat {data['stock']}")


if __name__ == "__main__":
    main()
