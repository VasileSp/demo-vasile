"""Iconitele butoanelor, desenate din cod (se vad curat la orice marime)."""
from functools import lru_cache

from PySide6 import QtCore, QtGui

P = QtCore.QPointF
ALB, ALBASTRU, PORT, VERDE, GRI = "#f4f8fc", "#2c6fb0", "#e8590c", "#2f9e44", "#5b6670"


def _pen(c, w=2.0):
    p = QtGui.QPen(QtGui.QColor(c), w)
    p.setCapStyle(QtCore.Qt.RoundCap)
    p.setJoinStyle(QtCore.Qt.RoundJoin)
    return p


def _sageata(q, a, b, c, w=3.0, cap=5.5):
    q.setPen(_pen(c, w))
    q.drawLine(a, b)
    d = b - a
    L = (d.x() ** 2 + d.y() ** 2) ** 0.5
    u = d / L
    n = P(-u.y(), u.x())
    q.setBrush(QtGui.QColor(c))
    q.setPen(QtCore.Qt.NoPen)
    q.drawPolygon([b + u * cap * 0.7, b - u * cap * 0.7 + n * cap, b - u * cap * 0.7 - n * cap])


def _cub(q, fata=None):
    """Cub izometric; `fata` = fata colorata."""
    t, st, dr = ([P(20, 5), P(34, 12), P(20, 19), P(6, 12)], [P(6, 12), P(20, 19), P(20, 35), P(6, 28)],
                 [P(34, 12), P(20, 19), P(20, 35), P(34, 28)])
    q.setPen(_pen(GRI, 1.6))
    for nume, pg in (("sus", t), ("fata", st), ("dreapta", dr)):
        izo = {"sus": "#8fc1ee", "fata": "#4f8fca", "dreapta": ALBASTRU}[nume]
        q.setBrush(QtGui.QColor(izo if fata == "izo" else ALBASTRU if nume == fata else ALB))
        q.drawPolygon(pg)


def _plan(q, nume):
    """Planurile: un paralelogram asezat ca planul, in vederea izometrica a butoanelor."""
    F = {"XY": [P(20, 12), P(37, 21), P(20, 30), P(3, 21)], "XZ": [P(7, 9), P(33, 22), P(33, 37), P(7, 24)],
         "YZ": [P(33, 9), P(7, 22), P(7, 37), P(33, 24)]}

    def fata(pg, c, plin=True):
        q.setPen(_pen(c, 2.0))
        k = QtGui.QColor(c)
        k.setAlpha(90 if plin else 0)
        q.setBrush(k)
        q.drawPolygon(pg)
    if nume[4:] in F:
        fata(F[nume[4:]], ALBASTRU)
        f = QtGui.QFont("Segoe UI")
        f.setPixelSize(12)
        f.setBold(True)
        q.setFont(f)
        q.setPen(QtGui.QColor("#10304f"))
        c = sum(F[nume[4:]], P(0, 0)) / 4
        q.drawText(QtCore.QRectF(c.x() - 15, c.y() - 9, 30, 18), QtCore.Qt.AlignCenter, nume[4:])
    elif nume == "plan_inclinat":
        fata([p + P(0, 7) for p in F["XY"]], GRI, False)
        fata([P(3, 28), P(20, 37), P(33, 17), P(16, 8)], PORT)
    elif nume == "plan_suprafata":               # cub cu fata de sus colorata
        A, B, C, D, j = P(20, 6), P(36, 14), P(20, 22), P(4, 14), P(0, 15)
        fata([D, C, C + j, D + j], GRI)
        fata([C, B, B + j, C + j], GRI)
        fata([A, B, C, D], PORT)
    elif nume == "vedere_plan":
        fata([P(6, 14), P(34, 14), P(34, 36), P(6, 36)], ALBASTRU)
        _sageata(q, P(20, 3), P(20, 22), PORT)
    else:                                        # plan, plan_paralel
        fata([p + P(0, 7) for p in F["XY"]], GRI, False)
        fata([p + P(0, -7) for p in F["XY"]], PORT)
        if nume == "plan_paralel":
            _sageata(q, P(20, 27), P(20, 16), GRI, 1.8, 3.4)


def _deseneaza(q, nume):
    if nume == "import":
        q.setPen(_pen(GRI, 1.8))
        q.setBrush(QtGui.QColor(ALB))
        q.drawPolygon([P(7, 3), P(24, 3), P(32, 11), P(32, 37), P(7, 37)])
        q.drawPolyline([P(24, 3), P(24, 11), P(32, 11)])
        f = QtGui.QFont("Segoe UI")
        f.setPixelSize(10)
        f.setBold(True)
        q.setFont(f)
        q.setPen(QtGui.QColor(ALBASTRU))
        q.drawText(QtCore.QRectF(7, 9, 25, 12), QtCore.Qt.AlignCenter, "DXF")
        _sageata(q, P(19.5, 22), P(19.5, 31), VERDE)
    elif nume == "extrude":
        q.setPen(_pen(GRI, 1.6))
        for pg, c in (([P(5, 20), P(17, 26), P(17, 37), P(5, 31)], "#9fc3e6"),
                      ([P(29, 20), P(17, 26), P(17, 37), P(29, 31)], "#7aa9d6"),
                      ([P(17, 14), P(29, 20), P(17, 26), P(5, 20)], ALBASTRU)):
            q.setBrush(QtGui.QColor(c))
            q.drawPolygon(pg)
        _sageata(q, P(34, 30), P(34, 9), PORT)
    elif nume == "plansa":                       # foaia cu trei vederi si indicatorul
        q.setPen(_pen(GRI, 1.6))
        q.setBrush(QtGui.QColor(ALB))
        q.drawRect(2, 5, 36, 30)
        q.setPen(QtGui.QPen(QtGui.QColor(ALBASTRU), 1.8))
        q.setBrush(QtGui.QColor("#cfe2f5"))
        q.drawRect(7, 10, 13, 6)
        q.drawRect(7, 20, 13, 10)
        q.drawEllipse(P(13.5, 25), 2.4, 2.4)
        q.setPen(QtGui.QPen(QtGui.QColor("#d6453d"), 1.2))
        q.drawLine(P(24, 10), P(24, 16))
        q.drawLine(P(22.5, 10), P(25.5, 10))
        q.drawLine(P(22.5, 16), P(25.5, 16))
        q.setPen(_pen(GRI, 1.4))
        q.drawRect(25, 27, 13, 8)
        q.drawLine(P(25, 31), P(38, 31))
    elif nume == "revolve":                      # inel in jurul unei axe
        q.setPen(QtGui.QPen(QtGui.QColor("#d6453d"), 1.8, QtCore.Qt.DashDotLine))
        q.drawLine(P(20, 1), P(20, 39))
        q.setPen(_pen(GRI, 1.6))
        q.setBrush(QtGui.QColor("#9fc3e6"))
        c = QtGui.QPainterPath(P(5, 19))
        c.lineTo(P(5, 28))
        c.cubicTo(P(5, 37), P(35, 37), P(35, 28))
        c.lineTo(P(35, 19))
        q.drawPath(c)
        q.setBrush(QtGui.QColor(ALBASTRU))
        q.drawEllipse(P(20, 19), 15, 6.5)
        q.setBrush(QtGui.QColor(ALB))
        q.drawEllipse(P(20, 19), 6, 2.6)
        q.setPen(QtGui.QPen(QtGui.QColor("#d6453d"), 1.8))
        q.drawLine(P(20, 1), P(20, 19))
        q.setPen(_pen(PORT, 2.6))
        q.setBrush(QtCore.Qt.NoBrush)
        q.drawArc(QtCore.QRectF(8, 4, 24, 9), 200 * 16, 220 * 16)
        q.drawLine(P(29.5, 5.5), P(33, 5))
        q.drawLine(P(29.5, 5.5), P(30, 9.5))
    elif nume in ("ansamblu", "montaj"):         # un bolt care coboara intr-o gaura
        q.setPen(_pen(GRI, 1.6))
        for pg, c in (([P(4, 27), P(20, 34), P(20, 39), P(4, 32)], "#9fc3e6"),
                      ([P(36, 27), P(20, 34), P(20, 39), P(36, 32)], "#7aa9d6"),
                      ([P(20, 20), P(36, 27), P(20, 34), P(4, 27)], ALBASTRU)):
            q.setBrush(QtGui.QColor(c))
            q.drawPolygon(pg)
        q.setBrush(QtGui.QColor(ALB))
        q.drawEllipse(P(20, 27), 6, 2.8)
        q.setBrush(QtGui.QColor("#f7a34b"))
        q.drawRect(QtCore.QRectF(15, 4, 10, 11))
        q.drawEllipse(P(20, 4), 5, 2)
        _sageata(q, P(20, 15), P(20, 23), PORT, 2.4, 4)
    elif nume == "culoare":
        q.setPen(_pen(GRI, 1.8))
        q.setBrush(QtGui.QColor(ALB))
        c = QtGui.QPainterPath(P(20, 5))
        c.cubicTo(P(38, 5), P(40, 24), P(29, 24))
        c.cubicTo(P(21, 24), P(30, 35), P(20, 35))
        c.cubicTo(P(-1, 35), P(-1, 5), P(20, 5))
        q.drawPath(c)
        q.setPen(QtCore.Qt.NoPen)
        for x, y, cul in ((11, 16, "#d6453d"), (18, 11, "#f2b705"), (27, 14, VERDE), (10, 25, ALBASTRU)):
            q.setBrush(QtGui.QColor(cul))
            q.drawEllipse(P(x, y), 3, 3)
    elif nume == "gauri":                        # placa cu gauri si un burghiu
        q.setPen(_pen(GRI, 1.6))
        for pg, c in (([P(3, 24), P(20, 33), P(20, 39), P(3, 30)], "#9fc3e6"),
                      ([P(37, 24), P(20, 33), P(20, 39), P(37, 30)], "#7aa9d6"),
                      ([P(20, 15), P(37, 24), P(20, 33), P(3, 24)], ALBASTRU)):
            q.setBrush(QtGui.QColor(c))
            q.drawPolygon(pg)
        q.setPen(QtCore.Qt.NoPen)
        q.setBrush(QtGui.QColor("#22303d"))
        for x, y in ((11, 24), (20, 28.5), (29, 24)):
            q.drawEllipse(P(x, y), 3.6, 1.9)
        q.setPen(_pen(GRI, 1.4))
        q.setBrush(QtGui.QColor("#f7a34b"))
        q.drawPolygon([P(16.5, 2), P(23.5, 2), P(23.5, 15), P(20, 20), P(16.5, 15)])
        for y in (5, 9.5):
            q.drawLine(P(16.5, y + 4), P(23.5, y))
    elif nume == "gol":                          # placa cu o gaura
        q.setPen(_pen(GRI, 1.6))
        for pg, c in (([P(3, 18), P(20, 27), P(20, 36), P(3, 27)], "#9fc3e6"),
                      ([P(37, 18), P(20, 27), P(20, 36), P(37, 27)], "#7aa9d6"),
                      ([P(20, 9), P(37, 18), P(20, 27), P(3, 18)], ALBASTRU)):
            q.setBrush(QtGui.QColor(c))
            q.drawPolygon(pg)
        q.setPen(_pen(PORT, 2.4))
        q.setBrush(QtGui.QColor("#22303d"))
        q.drawEllipse(P(20, 18), 8, 4)
    elif nume == "sterge2d":
        q.setPen(_pen(ALBASTRU, 2.2))
        q.setBrush(QtCore.Qt.NoBrush)
        q.drawRect(QtCore.QRectF(4, 6, 24, 18))
        q.drawEllipse(P(16, 15), 5, 5)
        q.setPen(_pen("#d6453d", 4))
        q.drawLine(P(22, 22), P(35, 35))
        q.drawLine(P(35, 22), P(22, 35))
    elif nume in ("copiere", "copie2d"):
        q.setBrush(QtGui.QColor(ALB))
        q.setPen(_pen(GRI, 2))
        q.drawRect(QtCore.QRectF(5, 5, 20, 20))
        q.setPen(_pen(ALBASTRU, 2.4))
        q.drawRect(QtCore.QRectF(14, 14, 20, 20))
        q.drawEllipse(P(24, 24), 4.5, 4.5)
    elif nume == "axe":                          # doua axe linie-punct prin centrul unui cerc
        q.setBrush(QtCore.Qt.NoBrush)
        q.setPen(_pen(ALBASTRU, 2.4))
        q.drawEllipse(P(20, 20), 10, 10)
        q.setPen(_pen("#c2255c", 2.2))
        for a, b in ((2, 13), (18.5, 21.5), (27, 38)):
            q.drawLine(P(a, 20), P(b, 20))
            q.drawLine(P(20, a), P(20, b))
    elif nume == "copie3d":
        q.save()
        q.scale(0.68, 0.68)
        _cub(q)
        q.translate(19, 17)
        _cub(q, "izo")
        q.restore()
    elif nume in ("undo", "redo"):
        if nume == "redo":
            q.translate(40, 0)
            q.scale(-1, 1)
        q.setPen(_pen(ALBASTRU, 3.4))
        q.setBrush(QtCore.Qt.NoBrush)
        c = QtGui.QPainterPath(P(11, 15))
        c.cubicTo(P(24, 8), P(36, 16), P(32, 32))
        q.drawPath(c)
        q.setPen(QtCore.Qt.NoPen)
        q.setBrush(QtGui.QColor(ALBASTRU))
        q.drawPolygon([P(3, 18), P(14, 6), P(17, 21)])
    elif nume.startswith("plan") or nume == "vedere_plan":
        _plan(q, nume)
    elif nume in ("linie", "dreptunghi", "cerc", "desen"):
        q.setBrush(QtCore.Qt.NoBrush)
        q.setPen(_pen(ALBASTRU, 2.6))
        pct = {"linie": [P(6, 32), P(34, 8)], "dreptunghi": [P(5, 31), P(35, 9)], "cerc": [P(20, 20)],
               "desen": []}[nume]
        if nume == "linie":
            q.drawLine(*pct)
        elif nume == "dreptunghi":
            q.drawRect(QtCore.QRectF(5, 9, 30, 22))
        elif nume == "cerc":
            q.drawEllipse(P(20, 20), 15, 15)
        else:
            q.drawRect(QtCore.QRectF(4, 14, 20, 20))
            q.drawEllipse(P(26, 14), 10, 10)
        q.setPen(QtCore.Qt.NoPen)
        q.setBrush(QtGui.QColor(PORT))
        for x in pct:
            q.drawEllipse(x, 3.4, 3.4)
    elif nume == "complex":                      # o foaie cu desen si un creion
        q.setPen(_pen(GRI, 1.8))
        q.setBrush(QtGui.QColor(ALB))
        q.drawRect(QtCore.QRectF(4, 5, 28, 30))
        q.setBrush(QtCore.Qt.NoBrush)
        q.setPen(_pen(ALBASTRU, 2.2))
        q.drawEllipse(P(15, 16), 6, 6)
        q.drawPolyline([P(9, 30), P(9, 25), P(21, 25), P(21, 30), P(9, 30)])
        q.setPen(_pen("#8a4b12", 1.2))
        q.setBrush(QtGui.QColor("#f7a34b"))
        q.drawPolygon([P(35, 8), P(39, 12), P(25, 27), P(20, 28), P(21, 23)])
    elif nume == "trim":
        q.setPen(_pen(ALBASTRU, 2.6))
        q.drawLine(P(12, 3), P(12, 37))
        q.drawLine(P(28, 3), P(28, 37))
        q.drawLine(P(2, 20), P(12, 20))
        q.drawLine(P(28, 20), P(38, 20))
        q.setPen(QtGui.QPen(QtGui.QColor("#d6453d"), 2.4, QtCore.Qt.DotLine))
        q.drawLine(P(14, 20), P(26, 20))
        q.setPen(_pen("#d6453d", 2.6))
        q.drawLine(P(16.5, 16.5), P(23.5, 23.5))
        q.drawLine(P(23.5, 16.5), P(16.5, 23.5))
    elif nume.startswith("cota"):
        fel = nume[5:]
        q.setBrush(QtCore.Qt.NoBrush)
        if fel in ("diam", "raza"):
            q.setPen(_pen(ALBASTRU, 2.6))
            q.drawEllipse(P(20, 20), 14.5, 14.5)
            if fel == "diam":
                _sageata(q, P(20, 20), P(11, 29), PORT, 2, 4)
            _sageata(q, P(20, 20), P(29, 11), PORT, 2, 4)
            if fel == "raza":
                q.setBrush(QtGui.QColor(PORT))
                q.drawEllipse(P(20, 20), 2, 2)
        elif fel == "unghi":
            q.setPen(_pen(ALBASTRU, 2.6))
            q.drawLine(P(5, 34), P(36, 34))
            q.drawLine(P(5, 34), P(28, 6))
            q.setPen(_pen(PORT, 2.2))
            q.drawArc(QtCore.QRectF(-17, 12, 44, 44), 0, 50 * 16)
        else:
            q.save()
            q.translate(20, 20)
            q.rotate({"oriz": 0, "vert": -90, "alin": -35}[fel])
            q.setPen(_pen(ALBASTRU, 2.6))
            q.drawLine(P(-15, 11), P(15, 11))
            q.setPen(_pen(GRI, 1.4))
            for x in (-15, 15):
                q.drawLine(P(x, 8), P(x, -11))
            _sageata(q, P(0, -6), P(-13, -6), PORT, 2, 4)
            _sageata(q, P(0, -6), P(13, -6), PORT, 2, 4)
            q.restore()
    elif nume == "origine":                      # cercul cu doua sferturi pline
        q.setPen(_pen(GRI, 1.8))
        q.drawLine(P(3, 20), P(37, 20))
        q.drawLine(P(20, 3), P(20, 37))
        q.setBrush(QtGui.QColor(ALB))
        q.setPen(_pen("#1f2a35", 2))
        q.drawEllipse(P(20, 20), 10, 10)
        q.setBrush(QtGui.QColor("#1f2a35"))
        for a in (0, 180):
            q.drawPie(QtCore.QRectF(10, 10, 20, 20), a * 16, 90 * 16)
    elif nume == "traseu":                       # planul de sectiune in trepte, cu sageti
        q.setPen(_pen(ALBASTRU, 2.4))
        q.drawPolyline([P(4, 25), P(19, 25), P(19, 14), P(36, 14)])
        _sageata(q, P(6, 25), P(6, 12), PORT, 2, 4)
        _sageata(q, P(34, 14), P(34, 1), PORT, 2, 4)
        f = QtGui.QFont("Segoe UI")
        f.setPixelSize(12)
        f.setBold(True)
        q.setFont(f)
        q.setPen(QtGui.QColor("#1f2a35"))
        q.drawText(QtCore.QRectF(0, 25, 14, 14), QtCore.Qt.AlignCenter, "A")
        q.drawText(QtCore.QRectF(26, 17, 14, 14), QtCore.Qt.AlignCenter, "A")
    elif nume in ("text", "text3d"):             # litera A, pe foaie sau pe o piesa
        if nume == "text3d":
            q.setPen(_pen(GRI, 1.6))
            q.setBrush(QtGui.QColor(ALB))
            q.drawPolygon([P(2, 14), P(11, 6), P(38, 6), P(29, 14)])
            q.drawPolygon([P(29, 14), P(38, 6), P(38, 28), P(29, 36)])
            q.setBrush(QtGui.QColor("#cfe2f5"))
            q.drawRect(2, 14, 27, 22)
        f = QtGui.QFont("Arial")
        f.setPixelSize(32 if nume == "text" else 21)
        f.setBold(True)
        q.setFont(f)
        q.setPen(QtGui.QColor(ALBASTRU))
        q.drawText(QtCore.QRectF(0, 0, 32, 38) if nume == "text" else QtCore.QRectF(2, 14, 27, 22), QtCore.Qt.AlignCenter, "A")
        if nume == "text":
            q.setPen(_pen(PORT, 2.2))
            q.drawLine(P(34, 6), P(34, 34))
            q.drawLine(P(31, 6), P(37, 6))
            q.drawLine(P(31, 34), P(37, 34))
    elif nume == "partiala":                     # piesa cu o bucata taiata, hasurata, pana la linia de ruptura
        q.setBrush(QtGui.QColor(ALB))
        q.setPen(_pen(GRI, 2.2))
        q.drawRect(3, 9, 34, 22)
        c = QtGui.QPainterPath(P(9, 9))
        c.cubicTo(P(14, 16), P(7, 23), P(12, 31))
        c.lineTo(P(28, 31))
        c.cubicTo(P(33, 23), P(25, 16), P(30, 9))
        c.closeSubpath()
        q.setClipPath(c)
        q.fillPath(c, QtGui.QColor("#cfe2f5"))
        q.setPen(_pen(ALBASTRU, 1.4))
        for x in range(-14, 40, 6):
            q.drawLine(P(x, 34), P(x + 28, 6))
        q.fillRect(QtCore.QRectF(16, 9, 8, 13), QtGui.QColor(ALB))
        q.setClipping(False)
        q.setPen(_pen(GRI, 2))
        q.drawPolyline([P(16, 9), P(16, 22), P(24, 22), P(24, 9)])
        q.setBrush(QtCore.Qt.NoBrush)
        q.setPen(_pen(PORT, 2))
        q.drawPath(c)
    elif nume == "detaliu":                      # cercul mic, marit alaturi
        q.setPen(_pen(GRI, 1.8))
        q.drawPolyline([P(3, 37), P(3, 25), P(16, 25)])
        q.setBrush(QtCore.Qt.NoBrush)
        q.setPen(_pen(PORT, 2))
        q.drawEllipse(P(5, 27), 4.5, 4.5)
        q.drawLine(P(9, 24), P(14, 20))
        q.setPen(_pen(ALBASTRU, 2.2))
        q.setBrush(QtGui.QColor(ALB))
        q.drawEllipse(P(25, 15), 12.5, 12.5)
        q.setPen(_pen(GRI, 2.6))
        q.drawPolyline([P(20, 26), P(20, 13), P(37, 13)])
    elif nume == "tabel":
        q.setPen(_pen(GRI, 1.6))
        q.setBrush(QtGui.QColor(ALB))
        q.drawRect(4, 6, 32, 28)
        q.setBrush(QtGui.QColor("#cfe2f5"))
        q.drawRect(4, 6, 32, 7)
        for y in (20, 27):
            q.drawLine(P(4, y), P(36, y))
        for x in (13, 24):
            q.drawLine(P(x, 6), P(x, 34))
        q.setPen(QtGui.QPen(QtGui.QColor(PORT), 1.8))
        q.setBrush(QtCore.Qt.NoBrush)
        for y in (16.5, 23.5, 30.5):
            q.drawEllipse(P(8.5, y), 1.8, 1.8)
    elif nume.startswith("fisier"):              # foaia cu numele formatului si sageata
        q.setPen(_pen(GRI, 1.8))
        q.setBrush(QtGui.QColor(ALB))
        q.drawPolygon([P(7, 3), P(24, 3), P(32, 11), P(32, 37), P(7, 37)])
        q.drawPolyline([P(24, 3), P(24, 11), P(32, 11)])
        f = QtGui.QFont("Segoe UI")
        f.setPixelSize(11)
        f.setBold(True)
        q.setFont(f)
        q.setPen(QtGui.QColor(ALBASTRU if nume.endswith("DXF") else "#b3261e"))
        q.drawText(QtCore.QRectF(7, 12, 25, 12), QtCore.Qt.AlignCenter, nume[7:])
        _sageata(q, P(14, 30), P(26, 30), VERDE)
    elif nume in ("adauga_piesa", "piesa"):      # un cub, cu plus
        _cub(q, "izo")
        if nume == "adauga_piesa":
            q.setPen(_pen(ALB, 7))
            for a, b in ((P(31, 25), P(31, 37)), (P(25, 31), P(37, 31))):
                q.drawLine(a, b)
            q.setPen(_pen(VERDE, 3.6))
            for a, b in ((P(31, 25), P(31, 37)), (P(25, 31), P(37, 31))):
                q.drawLine(a, b)
    elif nume in ("potrivire", "p_insertie"):    # boltul care intra in gaura / cele doua jumatati care se cauta
        if nume == "potrivire":
            for x, c in ((3, "#8fc1ee"), (23, "#f7c9a3")):
                q.setPen(_pen(GRI, 1.6))
                q.setBrush(QtGui.QColor(c))
                q.drawRect(QtCore.QRectF(x, 12, 14, 18))
            _sageata(q, P(8, 6), P(18, 6), PORT, 2.4, 4)
            _sageata(q, P(32, 35), P(22, 35), PORT, 2.4, 4)
        else:
            q.setPen(_pen(GRI, 1.6))
            q.setBrush(QtGui.QColor("#8fc1ee"))
            q.drawRect(QtCore.QRectF(4, 22, 11, 13))
            q.drawRect(QtCore.QRectF(25, 22, 11, 13))
            q.setBrush(QtGui.QColor("#f7c9a3"))
            q.drawRect(QtCore.QRectF(10, 4, 20, 7))
            q.drawRect(QtCore.QRectF(15.5, 11, 9, 13))
    elif nume == "p_coincident":                 # doua piese lipite
        q.setPen(_pen(GRI, 1.6))
        q.setBrush(QtGui.QColor("#8fc1ee"))
        q.drawRect(QtCore.QRectF(5, 21, 30, 12))
        q.setBrush(QtGui.QColor("#f7c9a3"))
        q.drawRect(QtCore.QRectF(11, 8, 18, 12))
        q.setPen(_pen(PORT, 3))
        q.drawLine(P(5, 20.5), P(35, 20.5))
    elif nume == "p_concentric":
        q.setPen(_pen(ALBASTRU, 2.6))
        q.drawEllipse(P(20, 20), 14, 14)
        q.setPen(_pen(PORT, 2.6))
        q.drawEllipse(P(20, 20), 7, 7)
        q.setPen(_pen(GRI, 1.4))
        q.drawLine(P(20, 16), P(20, 24))
        q.drawLine(P(16, 20), P(24, 20))
    elif nume == "p_paralel":
        for x, c in ((8, ALBASTRU), (20, PORT)):
            q.setPen(_pen(c, 3.2))
            q.drawLine(P(x, 33), P(x + 12, 7))
    elif nume == "p_perpendicular":
        q.setPen(_pen(ALBASTRU, 3.2))
        q.drawLine(P(5, 32), P(35, 32))
        q.setPen(_pen(PORT, 3.2))
        q.drawLine(P(20, 32), P(20, 6))
        q.setPen(_pen(GRI, 1.6))
        q.drawPolyline([P(20, 25), P(27, 25), P(27, 32)])
    elif nume == "p_tangent":
        q.setPen(_pen(PORT, 2.8))
        q.drawEllipse(P(20, 19), 11, 11)
        q.setPen(_pen(ALBASTRU, 3.2))
        q.drawLine(P(4, 31.5), P(36, 31.5))
    elif nume == "p_distanta":
        for x, c in ((7, ALBASTRU), (33, PORT)):
            q.setPen(_pen(c, 3.2))
            q.drawLine(P(x, 7), P(x, 33))
        _sageata(q, P(20, 20), P(12, 20), GRI, 2, 4)
        _sageata(q, P(20, 20), P(28, 20), GRI, 2, 4)
    elif nume == "p_unghi":
        q.setPen(_pen(ALBASTRU, 3.2))
        q.drawLine(P(6, 32), P(36, 32))
        q.setPen(_pen(PORT, 3.2))
        q.drawLine(P(6, 32), P(29, 8))
        q.setPen(_pen(GRI, 2))
        q.drawArc(QtCore.QRectF(-12, 14, 36, 36), 0, 46 * 16)
    elif nume in ("p_blocat", "fixeaza"):        # lacat / ac de prins
        if nume == "p_blocat":
            q.setPen(_pen(GRI, 3))
            q.drawArc(QtCore.QRectF(12.5, 5, 15, 20), 0, 180 * 16)
            q.drawLine(P(12.5, 15), P(12.5, 19))
            q.drawLine(P(27.5, 15), P(27.5, 19))
            q.setPen(_pen(GRI, 1.4))
            q.setBrush(QtGui.QColor("#f2c230"))
            q.drawRoundedRect(QtCore.QRectF(8, 18, 24, 17), 3, 3)
        else:
            q.setPen(_pen(GRI, 2.4))
            q.drawLine(P(20, 22), P(20, 36))
            q.setPen(_pen(GRI, 1.4))
            q.setBrush(QtGui.QColor(PORT))
            q.drawPolygon([P(14, 6), P(26, 6), P(24, 15), P(29, 22), P(11, 22), P(16, 15)])
    elif nume == "mut_translatie":               # corpul, de unde era unde ajunge
        q.setPen(QtGui.QPen(QtGui.QColor(GRI), 1.6, QtCore.Qt.DashLine))
        q.drawRect(QtCore.QRectF(4, 20, 14, 14))
        q.setPen(_pen(GRI, 1.6))
        q.setBrush(QtGui.QColor(ALBASTRU))
        q.drawRect(QtCore.QRectF(22, 5, 14, 14))
        _sageata(q, P(11, 27), P(24, 15), PORT, 2.8, 5)
    elif nume == "mut_punct":
        q.setPen(_pen(GRI, 1.6))
        q.setBrush(QtGui.QColor(ALBASTRU))
        q.drawRect(QtCore.QRectF(4, 18, 17, 17))
        _sageata(q, P(21, 18), P(30, 9), PORT, 2.8, 5)
        for c, x, y in ((PORT, 21, 18), (VERDE, 33, 6)):
            q.setPen(_pen(ALB, 1.4))
            q.setBrush(QtGui.QColor(c))
            q.drawEllipse(P(x, y), 4, 4)
    elif nume in ("mut_rx", "mut_ry", "mut_rz", "mut_rm"):      # sageata in jurul unei axe cu litera ei
        q.setPen(_pen("#b9c4cf" if nume != "mut_rm" else GRI, 2.4))
        q.drawLine(P(20, 3), P(20, 37))
        q.setPen(_pen(ALBASTRU, 3))
        q.drawArc(QtCore.QRectF(5, 13, 30, 14), 115 * 16, 310 * 16)
        _sageata(q, P(24, 13.6), P(20.5, 13), ALBASTRU, 1, 5.5)
        if nume != "mut_rm":
            f = QtGui.QFont("Arial")
            f.setPixelSize(17)
            f.setBold(True)
            q.setFont(f)
            pt = QtGui.QPainterPath()
            pt.addText(P(23, 38), f, nume[-1].upper())
            q.strokePath(pt, _pen(ALB, 4))
            q.fillPath(pt, QtGui.QColor({"x": "#d6453d", "y": VERDE, "z": "#2456c4"}[nume[-1]]))
        else:
            q.setPen(_pen(PORT, 3.4))
            q.drawLine(P(20, 3), P(20, 37))
    elif nume == "mut_asaza":
        q.setPen(_pen(GRI, 1.6))
        q.setBrush(QtGui.QColor("#cfe2f5"))
        q.drawPolygon([P(3, 31), P(27, 31), P(37, 22), P(13, 22)])
        q.save()
        q.translate(20, 13)
        q.rotate(-22)
        q.setBrush(QtGui.QColor(ALBASTRU))
        q.drawRect(QtCore.QRectF(-9, -8, 18, 12))
        q.setPen(_pen(PORT, 3))
        q.drawLine(P(-9, 4), P(9, 4))
        q.restore()
        _sageata(q, P(21, 19), P(21, 28), PORT, 2.4, 4)
    elif nume == "muta":
        for d in (P(0, -14), P(0, 14), P(-14, 0), P(14, 0)):
            _sageata(q, P(20, 20), P(20, 20) + d, ALBASTRU, 2.6, 4.5)
    elif nume in ("roteste", "actualizeaza"):
        c = ALBASTRU if nume == "roteste" else VERDE
        q.setPen(_pen(c, 3.2))
        q.drawArc(QtCore.QRectF(8, 8, 24, 24), 40 * 16, 250 * 16 if nume == "roteste" else 120 * 16)
        if nume == "actualizeaza":
            q.drawArc(QtCore.QRectF(8, 8, 24, 24), 220 * 16, 120 * 16)
            _sageata(q, P(30.5, 24.5), P(31.8, 21), c, 1, 5.5)
            _sageata(q, P(9.5, 15.5), P(8.2, 19), c, 1, 5.5)
        else:
            _sageata(q, P(23, 31.6), P(26, 30.5), c, 1, 5.5)
    elif nume == "incadreaza":
        q.setPen(_pen(GRI, 2.6))
        for x, y, sx, sy in ((5, 5, 1, 1), (35, 5, -1, 1), (5, 35, 1, -1), (35, 35, -1, -1)):
            q.drawPolyline([P(x + 9 * sx, y), P(x, y), P(x, y + 9 * sy)])
        q.setBrush(QtGui.QColor(ALBASTRU))
        q.setPen(QtCore.Qt.NoPen)
        q.drawRect(QtCore.QRectF(13, 14, 14, 12))
    else:
        _cub(q, nume)


def mostra(culoare):
    """Patratel colorat pentru meniul de culori."""
    pm = QtGui.QPixmap(32, 32)
    pm.fill(QtCore.Qt.transparent)
    q = QtGui.QPainter(pm)
    q.setRenderHint(QtGui.QPainter.Antialiasing)
    q.setPen(_pen(GRI, 1.5))
    q.setBrush(QtGui.QColor(culoare))
    q.drawRoundedRect(QtCore.QRectF(2, 2, 28, 28), 5, 5)
    q.end()
    return QtGui.QIcon(pm)


@lru_cache(maxsize=None)
def iconita(nume):
    ic = QtGui.QIcon()
    for m in (32, 48, 64, 96):
        pm = QtGui.QPixmap(m, m)
        pm.fill(QtCore.Qt.transparent)
        q = QtGui.QPainter(pm)
        q.setRenderHint(QtGui.QPainter.Antialiasing)
        q.scale(m / 40, m / 40)
        _deseneaza(q, nume)
        q.end()
        ic.addPixmap(pm)
    return ic
