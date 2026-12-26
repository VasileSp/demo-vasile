"""Desenele de exemplu (generice), refacute cu:  python -m m3d.exemple"""
import os

import ezdxf

DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exemple")


def placa(cale):
    """Placa 120 x 80 cu colturi R10, buzunar 50 x 30, 4 gauri Ø9, un cerc Ø20 si o piesa separata, plus axe."""
    d = ezdxf.new("R2010", setup=True)
    d.units = 4
    d.layers.add("AXE", color=1, linetype="CENTER")
    m = d.modelspace()
    b = 0.41421356237309503                     # colt rotunjit de 90 de grade
    m.add_lwpolyline([(10, 0, 0), (110, 0, b), (120, 10, 0), (120, 70, b), (110, 80, 0), (10, 80, b), (0, 70, 0),
                      (0, 10, b)], format="xyb", close=True)
    for x in (12, 108):
        for y in (12, 68):
            m.add_circle((x, y), 4.5)
    m.add_lwpolyline([(22, 25), (72, 25), (72, 55), (22, 55)], close=True)
    m.add_circle((92, 40), 10)
    m.add_line((-6, 40), (126, 40), dxfattribs={"layer": "AXE"})
    m.add_line((60, -6), (60, 86), dxfattribs={"layer": "AXE"})
    m.add_line((140, 20), (170, 20))            # piesa separata din linii si arc
    m.add_line((170, 20), (170, 50))
    m.add_arc((155, 50), 15, 0, 180)
    m.add_line((140, 50), (140, 20))
    d.saveas(cale)


def capac(cale):
    """Al doilea desen: disc Ø60 cu alezaj, langa placa."""
    d = ezdxf.new("R2010", setup=True)
    d.units = 4
    m = d.modelspace()
    m.add_circle((60, 130), 30)
    m.add_circle((60, 130), 12)
    d.saveas(cale)


if __name__ == "__main__":
    os.makedirs(DIR, exist_ok=True)
    placa(os.path.join(DIR, "placa.dxf"))
    capac(os.path.join(DIR, "capac.dxf"))
