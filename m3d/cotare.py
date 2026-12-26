"""Tabul Cote din fereastra Desen tehnic: cotele puse cu mouse-ul, originea, tabelul de gauri, stergerea si mutarea lor.
`Vizor` = plansa pe ecran; `Cotare` = parte din `plansa.FereastraDesen`. Calculul este in `adaosuri.py`."""
import copy

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from . import adaosuri

Qt, P, W = QtCore.Qt, QtCore.QPointF, QtWidgets
PORT, ALBASTRU = QtGui.QColor("#e8590c"), QtGui.QColor("#2c6fb0")
CAMPURI = ("origine", "tabel", "cote", "scoase")
NUME = {"capat": "capat", "mijloc": "mijloc", "centru": "centru"}


def distanta(p, a, b):
    d = b - a
    t = min(max(float((p - a) @ d) / max(float(d @ d), 1e-12), 0.0), 1.0)
    return float(np.hypot(*(a + d * t - p)))


class Vizor(W.QWidget):
    """Plansa pe ecran: rotita mareste spre cursor, tragerea muta, dublu-clic arata toata foaia. Peste plansa: cotele puse de
    mana (`strat`) si semnele alegerii (`semne`), care se deseneaza fara sa se refaca plansa. Coordonatele: mm pe hartie, y in sus."""
    misca = QtCore.Signal(object)
    clic = QtCore.Signal(object)
    tras = QtCore.Signal(object)
    lasat = QtCore.Signal(object)

    def __init__(self):
        super().__init__()
        self.foaie, self.z, self.o, self._tras, self._im = None, None, P(0, 0), None, None
        self.strat, self.viu, self.semne, self.eticheta = None, None, [], ""     # viu = cota care se misca acum
        self.unealta, self.apuca = False, None   # apuca(p) -> True daca acolo este ceva de mutat
        self._cursor = P(0, 0)
        self._toata = True
        self.setMinimumSize(420, 320)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setCursor(Qt.OpenHandCursor)

    # ---- marirea si mutarea foii
    def arata(self, foaie):
        alta = self.foaie is None or (foaie.w, foaie.h) != (self.foaie.w, self.foaie.h)
        self.foaie = foaie
        self.potriveste() if alta or self.z is None else self._nou()

    def _nou(self):
        self._im = None
        self.update()

    def potriveste(self):
        if self.foaie:
            m = 14
            self.z = min((self.width() - 2 * m) / self.foaie.w, (self.height() - 2 * m) / self.foaie.h)
            self.o = P((self.width() - self.foaie.w * self.z) / 2, (self.height() - self.foaie.h * self.z) / 2)
            self._toata = True
            self._nou()

    def pe_foaie(self, q):
        return np.array([(q.x() - self.o.x()) / self.z, self.foaie.h - (q.y() - self.o.y()) / self.z])

    def pe_ecran(self, p):
        return P(self.o.x() + float(p[0]) * self.z, self.o.y() + (self.foaie.h - float(p[1])) * self.z)

    def resizeEvent(self, e):
        if self.foaie and (self.z is None or self._toata):
            self.potriveste()
        self._nou()

    def wheelEvent(self, e):
        if not self.foaie:
            return
        z = min(max(self.z * 1.2 ** (e.angleDelta().y() / 120), 0.3), 80.0)
        q = e.position()
        self.o = q - (q - self.o) * (z / self.z)
        self.z, self._toata = z, False
        self._nou()

    # ---- mouse-ul
    def _forma(self):
        self.setCursor(Qt.CrossCursor if self.unealta else Qt.OpenHandCursor)

    def mousePressEvent(self, e):
        if not self.foaie:
            return
        obiect = e.button() == Qt.LeftButton and not self.unealta and self.apuca and self.apuca(self.pe_foaie(e.position()))
        self._tras = [e.position(), P(self.o), False, bool(obiect), e.button()]

    def mouseMoveEvent(self, e):
        self._cursor = e.position()
        if not self.foaie:
            return
        if not self._tras:
            self.misca.emit(self.pe_foaie(e.position()))
            return
        d = e.position() - self._tras[0]
        if not self._tras[2] and abs(d.x()) + abs(d.y()) < 5:
            return                               # mana tremura: este inca un clic
        self._tras[2] = True
        if self._tras[3]:
            self.tras.emit(self.pe_foaie(e.position()))
            return
        self.setCursor(Qt.ClosedHandCursor)
        self.o, self._toata = self._tras[1] + d, False
        self.update()                            # imaginea gata facuta se muta; marginile se refac la eliberare

    def mouseReleaseEvent(self, e):
        t, self._tras = self._tras, None
        self._forma()
        if t is None or not self.foaie:
            return
        if t[2] and t[3]:
            self.lasat.emit(self.pe_foaie(e.position()))
        elif t[2]:
            self._nou()
        elif t[4] == Qt.LeftButton:
            self.clic.emit(self.pe_foaie(e.position()))

    def mouseDoubleClickEvent(self, e):
        if self.unealta:                         # doua clicuri repezi raman doua clicuri
            self.mousePressEvent(e)
        else:
            self.potriveste()

    # ---- desenarea
    def paintEvent(self, e):
        q = QtGui.QPainter(self)
        q.fillRect(self.rect(), QtGui.QColor("#8d99a5"))
        if not self.foaie:
            return
        if self._im is None:
            r = self.devicePixelRatioF()
            im = QtGui.QPixmap(self.size() * r)
            im.setDevicePixelRatio(r)
            im.fill(Qt.transparent)
            p = QtGui.QPainter(im)
            p.setRenderHint(QtGui.QPainter.Antialiasing)
            foaia = QtCore.QRectF(self.o.x(), self.o.y(), self.foaie.w * self.z, self.foaie.h * self.z)
            p.fillRect(foaia, Qt.white)
            self.foaie.deseneaza(p, self.z, self.o.x(), self.o.y())
            p.end()
            self._im = (im, P(self.o))
        q.drawPixmap(self.o - self._im[1], self._im[0])
        q.setRenderHint(QtGui.QPainter.Antialiasing)
        for s in (self.strat, self.viu):
            if s:
                s.deseneaza(q, self.z, self.o.x(), self.o.y())
        for s in self.semne:
            self._semn(q, *s)
        if self.eticheta:
            r = q.fontMetrics().boundingRect(self.eticheta).adjusted(-6, -3, 6, 3)
            r.moveTopLeft((self._cursor + P(16, 14)).toPoint())
            q.setPen(QtGui.QColor("#c9d2db"))
            q.setBrush(QtGui.QColor("#fffbe6"))
            q.drawRoundedRect(r, 3, 3)
            q.setPen(QtGui.QColor("#1f2a35"))
            q.drawText(r, Qt.AlignCenter, self.eticheta)

    def _semn(self, q, fel, *a):
        q.setBrush(Qt.NoBrush)
        if fel in ("capat", "mijloc", "centru"):
            c = self.pe_ecran(a[0])
            q.setPen(QtGui.QPen(PORT, 2))
            if fel == "capat":
                q.drawRect(QtCore.QRectF(c.x() - 5, c.y() - 5, 10, 10))
            elif fel == "mijloc":
                q.drawPolygon([c + P(0, -7), c + P(6.5, 5), c + P(-6.5, 5)])
            else:
                q.drawEllipse(c, 6, 6)
                q.drawLine(c - P(9, 0), c + P(9, 0))
                q.drawLine(c - P(0, 9), c + P(0, 9))
        elif fel == "linie":
            q.setPen(QtGui.QPen(PORT, 3))
            q.drawLine(self.pe_ecran(a[0]), self.pe_ecran(a[1]))
        elif fel == "arc":
            c, r, a0, a1 = a
            q.setPen(QtGui.QPen(PORT, 3))
            u = np.radians(np.linspace(a0, a1, 49))
            q.drawPolyline([self.pe_ecran(c + r * np.array([np.cos(x), np.sin(x)])) for x in u])
        elif fel == "obiect":                    # capsulele obiectului de sub cursor
            c = QtGui.QColor(PORT if a[1] else ALBASTRU)
            c.setAlpha(75)
            cale = QtGui.QPainterPath()
            cale.setFillRule(Qt.WindingFill)
            for p0, p1, r in a[0].caps:
                t = QtGui.QPainterPath(self.pe_ecran(p0))
                t.lineTo(self.pe_ecran(p1) + P(0.01, 0))
                s = QtGui.QPainterPathStroker()
                s.setWidth(max(2 * r * self.z, 5))
                s.setCapStyle(Qt.RoundCap)
                cale.addPath(s.createStroke(t))
            q.setPen(Qt.NoPen)
            q.setBrush(c)
            q.drawPath(cale)
        elif fel == "cutie":
            q.setPen(QtGui.QPen(ALBASTRU, 1.6, Qt.DashLine))
            q.drawRect(QtCore.QRectF(self.pe_ecran(a[0]), self.pe_ecran(a[1])).normalized())


class Cotare:
    # self: FereastraDesen (doc, desen, info, vizor, taburi, ajutor, a_unelte...)
    def _cotare(self):
        """Starea de la inceput si legaturile cu plansa."""
        self.un, self.ob_mana, self.ales, self._trag = None, [], None, None
        self._facut, self._refacut = {}, {}
        v = self.vizor
        v.misca.connect(self._peste)
        v.clic.connect(self._clic)
        v.tras.connect(self._trage)
        v.lasat.connect(self._lasa)
        v.apuca = self._apuca

    # ---- datele: fisa corpului ales, cu anulare
    def _cheie(self):
        return str(self.corp.currentData() or 0)

    def fisa(self):
        return self.doc.fise.get(self._cheie(), {})

    def _adaos(self):
        return {c: self.fisa()[c] for c in CAMPURI if c in self.fisa()}

    def _inlocuieste(self, nou):
        f = {k: x for k, x in self.fisa().items() if k not in CAMPURI}
        f.update({k: x for k, x in nou.items() if x is not None and x != [] and (x != {} or k == "tabel")})
        self.doc.fise[self._cheie()] = f
        self.doc.modificat = True

    def _pune(self, **k):
        """Schimba originea, tabelul, cotele sau ce s-a scos; se poate anula."""
        self._facut.setdefault(self._cheie(), []).append(copy.deepcopy(self._adaos()))
        self._refacut[self._cheie()] = []
        self._inlocuieste({**self._adaos(), **k})
        self._dupa(set(k) != {"cote"})

    def _istoric(self, din, spre):
        s = din.get(self._cheie())
        if not s:
            return
        vechi, nou = copy.deepcopy(self._adaos()), s.pop()
        spre.setdefault(self._cheie(), []).append(vechi)
        self._inlocuieste(nou)
        self._dupa(any(vechi.get(c) != nou.get(c) for c in CAMPURI if c != "cote"))

    def anuleaza(self):
        if self.un and (self.un["p"] or self.un["m"]):       # intai cota inceputa
            self.unealta(self.un["fel"], True)
        else:
            self._istoric(self._facut, self._refacut)

    def refa(self):
        self._istoric(self._refacut, self._facut)

    def _dupa(self, tot):
        """Dupa o schimbare: cotele puse de mana sunt un strat aparte, plansa se reface numai pentru celelalte."""
        self.ales = None
        if tot:
            self.reface()
        else:
            self._straturi()
            self._scrie_mesaj()

    # ---- unelte
    def unealta(self, fel, pastreaza=False):
        """Porneste (sau, inca o data pe acelasi buton, opreste) o unealta."""
        if self.un and self.un["fel"] == fel and not pastreaza:
            fel = None
        self.un = {"fel": fel, "v": None, "p": [], "m": None, "ln": []} if fel and self.info else None
        self.ales = None
        self.vizor.unealta = self.un is not None
        self.vizor._forma()
        if self.un:
            self.taburi.setCurrentIndex(1)
        self.vizor.semne, self.vizor.eticheta = [], ""
        self._straturi()
        self._stari()

    def _stari(self):
        for k, a in self.a_unelte.items():
            a.setChecked(self.un is not None and self.un["fel"] == k)
        are = self.desen is not None and any(f.fel == "gol" and f.cerc for f in self.desen.f)
        self.a_tabel.setEnabled(are)
        self.a_tabel.setChecked(are and "tabel" in self.fisa())
        self.a_grup.setChecked(bool((self.fisa().get("tabel") or {}).get("grup")))
        self.a_tloc.setEnabled(bool((self.fisa().get("tabel") or {}).get("loc")))
        self.a_undo.setEnabled(bool(self._facut.get(self._cheie())) or bool(self.un and self.un["p"]))
        self.a_redo.setEnabled(bool(self._refacut.get(self._cheie())))
        self.a_mana.setEnabled(bool(self.fisa().get("cote")))
        self.a_inapoi.setEnabled(bool(self.fisa().get("scoase")))
        self.ajutor.setText(self._text_ajutor())

    def _text_ajutor(self):
        if not self.un:
            return "Rotita mareste, tras muta foaia, dublu-clic arata toata foaia. " + (
                "Cotele puse de mana si tabelul se muta prin tragere; clic pe o cota, apoi Del, o sterge."
                if self.taburi.currentIndex() == 1 else "")
        f, n = self.un["fel"], len(self.un["p"])
        if self.un["m"]:
            return "Clic unde sa stea cota. Esc = renunta la ea."
        return {"unghi": "Clic pe prima linie dreapta." if not n else "Clic pe a doua linie dreapta.",
                "diam": "Clic pe un cerc sau pe un arc.", "raza": "Clic pe un cerc sau pe un arc.",
                "origine": "Clic pe punctul de la care se masoara (colt, centru, mijloc): cotele automate si tabelul se refac de acolo.",
                "sterge": "Clic pe cota, nota, tabelul sau semnul de origine de sters. Esc = gata."}.get(
                    f, "Clic pe al doilea punct." if n else "Clic pe primul punct sau pe o linie intreaga.")

    def _straturi(self):
        """Reface cotele puse de mana."""
        if not self.info:
            return
        self.vizor.viu = None
        self.vizor.strat, r = self._strat(self.fisa().get("cote") or [])
        self.ob_mana, self.pierdute = r.ob, r.pierdute
        self._semne()

    def _strat(self, cote):
        from .plansa import Foaie
        dwg, r = self.info.plansa.strat(cote)
        return Foaie(dwg, self.info) if cote else None, r

    def _viu(self, m):
        """Cota m, in lucru, peste celelalte: la miscarea mouse-ului se deseneaza numai ea."""
        self.vizor.viu = self._strat([m])[0]
        self._semne()

    def _semne(self, *alte):
        """Semnele de pe plansa: ce s-a ales pana acum si ce este sub cursor."""
        s, pl = [], self.info.plansa
        if self.un:
            v = self.un["v"]
            s += [(f, pl.pe_hartie(v, q)) for q, f in self.un["semn"]] if self.un.get("semn") else []
            s += [("linie", pl.pe_hartie(v, a), pl.pe_hartie(v, b)) for a, b in self.un["ln"]]
        elif self.ales:
            s += [("obiect", o, True) for o in self._obiecte() if o.cheie == self.ales]
        self.vizor.semne = s + list(alte)
        self.vizor.update()

    def vizor_dwg(self):
        """Documentul cu cotele puse de mana, asa cum sunt acum pe ecran."""
        return self.info.plansa.dwg2

    # ---- ce este sub cursor
    def _obiecte(self):
        return self.ob_mana + self.info.plansa.ob

    def _obiect(self, p):
        best = min(((min(distanta(p, a, b) - r for a, b, r in o.caps), i) for i, o in enumerate(self._obiecte())), default=None)
        return self._obiecte()[best[1]] if best and best[0] < 3 / self.vizor.z else None

    def _ag(self, p):
        """(vederea, punctul in vedere, de ce se poate agata) sau None."""
        pl = self.info.plansa
        v = self.un["v"] or pl.vederea(p)
        return (v, pl.in_vedere(v, p), pl._agatari(v)) if v else None

    def _sub(self, p):
        """Ce s-ar alege cu un clic in p: ("pct", vederea, punctul, felul), ("linie", vederea, a, b), ("arc", vederea, cercul) sau None."""
        x = self._ag(p)
        if x is None:
            return None
        v, q, ag = x
        f, tol = self.un["fel"], 9 / self.vizor.z * self.info.plansa.k
        if f in ("diam", "raza"):
            c = min(((abs(np.hypot(*(q - c[0])) - c[1]), i) for i, c in enumerate(ag.C)
                     if c[3] - c[2] > 359.9 or (np.degrees(np.arctan2(*(q - c[0])[::-1])) - c[2]) % 360 <= c[3] - c[2] + 3), default=None)
            return ("arc", v, ag.C[c[1]]) if c and c[0] < tol else None
        if f != "unghi" and len(ag.P):
            e = np.hypot(*(ag.P - q).T)
            i = int(e.argmin())
            if e[i] < tol:
                return "pct", v, ag.P[i], ag.fel[i]
        if f != "origine" and not self.un["p"] or f == "unghi":
            e = min(((distanta(q, a, b), i) for i, (a, b) in enumerate(ag.L)), default=None)
            if e and e[0] < tol:
                return "linie", v, *ag.L[e[1]]
        return None

    def _peste(self, p):
        if not self.info:
            return
        vz, pl = self.vizor, self.info.plansa
        vz.eticheta = ""
        if not self.un:
            o = self._obiect(p) if self.taburi.currentIndex() == 1 else None
            vz.setCursor(Qt.SizeAllCursor if o and o.cheie[0] in "mt" else Qt.PointingHandCursor if o else Qt.OpenHandCursor)
            self._semne(*([("obiect", o, False)] if o and o.cheie != self.ales else []))
            return
        if self.un["fel"] == "sterge":
            o = self._obiect(p)
            self._semne(*([("obiect", o, True)] if o else []))
            return
        if self.un["m"]:
            self._viu(pl.aseaza_cota(self.un["m"], pl.in_vedere(self.un["v"], p)))
            return
        s = self._sub(p)
        if s is None:
            self._semne()
        elif s[0] == "pct":
            z, q = pl.ad.zero[s[1]].p, s[2]
            vz.eticheta = f"{NUME[s[3]]}   X {q[0] - z[0]:.3f}   Y {q[1] - z[1]:.3f}".replace(".", ",").replace("-0,000", "0,000")
            self._semne((s[3], pl.pe_hartie(s[1], q)))
        elif s[0] == "linie":
            self._semne(("linie", pl.pe_hartie(s[1], s[2]), pl.pe_hartie(s[1], s[3])))
        else:
            c = s[2]
            self._semne(("arc", pl.pe_hartie(s[1], c[0]), c[1] * pl.s, c[2], c[3]))

    # ---- clicurile
    def _clic(self, p):
        if not self.info:
            return
        u, pl = self.un, self.info.plansa
        if not u:
            o = self._obiect(p) if self.taburi.currentIndex() == 1 else None
            self.ales = o.cheie if o else None
            self._semne()
            return
        if u["fel"] == "sterge":
            o = self._obiect(p)
            if o:
                self.sterge(o.cheie)
            return
        if u["m"]:
            m = pl.aseaza_cota(u["m"], pl.in_vedere(u["v"], p))
            u.update(v=None, p=[], m=None, ln=[], semn=[])
            self._pune(cote=[*(self.fisa().get("cote") or []), m])
            self._stari()
            return
        s = self._sub(p)
        if s is None:
            return
        d, v = self.desen, s[1]
        if u["fel"] == "origine":
            self.unealta(None)
            self._pune(origine={**(self.fisa().get("origine") or {}), v: adaosuri.punct(d, v, s[2])})
            return
        u["v"] = v
        if s[0] == "arc":
            u["p"] = [s[2][0]]
        elif s[0] == "linie":
            u["p"] = [*u["p"], s[2], s[3]]
            u["ln"] = [*u["ln"], (s[2], s[3])]
        else:
            u["p"] = [*u["p"], s[2]]
            u["semn"] = [*u.get("semn", []), (s[2], s[3])]
        if len(u["p"]) == {"unghi": 4, "diam": 1, "raza": 1}.get(u["fel"], 2):
            rau = self._nu_merge(u["fel"], u["p"])
            if rau:
                self.unealta(u["fel"], True)
                self.ajutor.setText(rau)
                return
            m = {"v": v, "fel": u["fel"], "p": [adaosuri.punct(d, v, q) for q in u["p"]]}
            if s[0] == "arc":
                m["r"] = round(float(s[2][1]), 6)
            u["m"] = m
            self._viu(pl.aseaza_cota(m, pl.in_vedere(v, p)))
        self._semne()
        self._stari()

    @staticmethod
    def _nu_merge(fel, p):
        d = p[1] - p[0] if len(p) > 1 else None
        if fel in ("oriz", "vert") and abs(d[0 if fel == "oriz" else 1]) < 1e-4:
            return f"Distanta {'orizontala' if fel == 'oriz' else 'verticala'} este 0: alegeti alte puncte."
        if fel == "alin" and np.hypot(*d) < 1e-4:
            return "Punctele sunt in acelasi loc: alegeti alte puncte."
        if fel == "unghi" and adaosuri._varf(*p)[0] is None:
            return "Liniile sunt paralele: intre ele nu este unghi. Alegeti alte linii."
        return ""

    # ---- stergerea
    def sterge(self, cheie):
        f = self.fisa()
        if cheie[0] == "m":
            self._pune(cote=[m for i, m in enumerate(f["cote"]) if i != cheie[1]])
        elif cheie[0] == "t":
            self._pune(tabel=None)
        elif cheie[0] == "o":
            self._pune(origine={k: x for k, x in f["origine"].items() if k != cheie[1]})
        else:                                    # o cota sau o nota pusa de program
            self._pune(scoase=[*(f.get("scoase") or []), list(cheie)])
        self._stari()

    def sterge_ales(self):
        if self.ales and not self.un:
            self.sterge(self.ales)

    # ---- mutarea
    def _apuca(self, p):
        o = self._obiect(p) if self.taburi.currentIndex() == 1 else None
        self._trag = (o.cheie, p) if o and o.cheie[0] in "mt" else None
        return self._trag is not None

    def _mutata(self, p):
        (cheie, p0), pl = self._trag, self.info.plansa
        if cheie[0] == "t":
            return pl.tab.x + p[0] - p0[0], pl.tab.y + p[1] - p0[1]
        m = copy.deepcopy(self.fisa()["cote"][cheie[1]])
        return pl.aseaza_cota(m, pl.in_vedere(m["v"], p))

    def _trage(self, p):
        x, t = self._mutata(p), self.info.plansa.tab
        self.ales = None
        if self._trag[0][0] == "t":
            self._semne(("cutie", x, (x[0] + t.w, x[1] - t.h)))
            return
        if self.vizor.viu is None:               # la inceputul mutarii: celelalte cote, fara ea
            self.vizor.strat = self._strat([m for i, m in enumerate(self.fisa()["cote"]) if i != self._trag[0][1]])[0]
        self._viu(x)

    def _lasa(self, p):
        x, i = self._mutata(p), self._trag[0]
        self._trag = None
        if i[0] == "t":
            self._pune(tabel={**self.fisa()["tabel"], "loc": [round(float(q), 2) for q in x], "f": self.info.format, "nb": self.info.plansa.tab.nb})
        else:
            self._pune(cote=[x if j == i[1] else m for j, m in enumerate(self.fisa()["cote"])])

    # ---- tabelul de gauri
    def tabel_gauri(self):
        self.unealta(None)
        self._pune(tabel=None if "tabel" in self.fisa() else {"grup": self.a_grup.isChecked()})

    def grupeaza(self):
        self._pune(tabel={**(self.fisa().get("tabel") or {}), "grup": self.a_grup.isChecked()})

    def loc_automat(self):
        self._pune(tabel={"grup": bool(self.fisa()["tabel"].get("grup"))})
