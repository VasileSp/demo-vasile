"""Tabul Cote din fereastra Desen tehnic: cotele puse cu mouse-ul, originea, tabelul de gauri, stergerea si mutarea lor.
`Vizor` = plansa pe ecran; `Cotare` = parte din `plansa.FereastraDesen`. Calculul este in `adaosuri.py`."""
import copy

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from . import adaosuri, sectiuni
from .caseta import Texte, cutie
from .desen_tehnic import VEDERI, latime
from .solid import EroareSolid

Qt, P, W = QtCore.Qt, QtCore.QPointF, QtWidgets
PORT, ALBASTRU = QtGui.QColor("#e8590c"), QtGui.QColor("#2c6fb0")
CAMPURI = ("origine", "tabel", "cote", "scoase", "sectiuni", "detalii", "partiale", "texte")
PE_STRAT = {"cote", "texte"}                     # ce sta pe stratul de deasupra: plansa nu se reface
VEDERI_NOI = ("traseu", "partiala", "detaliu")            # uneltele din tabul Vederi
NUME = {"capat": "capat", "mijloc": "mijloc", "centru": "centru", "pe linie": "pe linie"}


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
    dreapta = QtCore.Signal()

    def __init__(self):
        super().__init__()
        self.foaie, self.z, self.o, self._tras, self._im = None, None, P(0, 0), None, None
        self.strat, self.viu, self.semne, self.eticheta = None, None, [], ""     # viu = cota care se misca acum
        self.unealta, self.apuca = False, None   # apuca(p) -> True daca acolo este ceva de mutat
        self._cursor = P(0, 0)
        self._toata = True
        self.caseta, self.dublu = None, None     # textul care se scrie acum; dublu(p) -> True daca acolo s-a deschis ceva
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
        if self.caseta:
            self.caseta.aseaza()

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
        if self.caseta:
            self.caseta.aseaza()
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
        elif t[4] == Qt.RightButton:
            self.dreapta.emit()

    def mouseDoubleClickEvent(self, e):
        if self.unealta:                         # doua clicuri repezi raman doua clicuri
            self.mousePressEvent(e)
        elif not (self.foaie and self.dublu and self.dublu(self.pe_foaie(e.position()))):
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
        if fel in ("capat", "mijloc", "centru", "pe linie"):
            c = self.pe_ecran(a[0])
            q.setPen(QtGui.QPen(PORT, 2))
            if fel in ("capat", "pe linie"):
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
        elif fel == "frant":
            q.setPen(QtGui.QPen(PORT, 2.4, Qt.DashDotLine))
            q.drawPolyline([self.pe_ecran(p) for p in a[0]])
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


class Cotare(Texte):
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
        v.dreapta.connect(self.gata)
        v.apuca, v.dublu, self.h_text = self._apuca, self._dublu_clic, 5.0
        self.scara_det = None
        self.adanc_clic = False                  # planul sectiunilor partiale: ales cu un clic pe alta vedere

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
        self._dupa(not set(k) <= PE_STRAT)

    def _istoric(self, din, spre):
        s = din.get(self._cheie())
        if not s:
            return
        vechi, nou = copy.deepcopy(self._adaos()), s.pop()
        spre.setdefault(self._cheie(), []).append(vechi)
        self._inlocuieste(nou)
        self._dupa(any(vechi.get(c) != nou.get(c) for c in CAMPURI if c not in PE_STRAT))

    def anuleaza(self):
        if self.un and (self.un["p"] or self.un["m"] or self.un.get("cer")):       # intai cota inceputa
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
        if self.un and fel != "sterge":
            self.taburi.setCurrentIndex(2 if fel in VEDERI_NOI else 1)
        elif self.un and not self.taburi.currentIndex():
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
        self.a_undo.setEnabled(bool(self._facut.get(self._cheie())) or bool(self.un and (self.un["p"] or self.un.get("cer"))))
        self.a_redo.setEnabled(bool(self._refacut.get(self._cheie())))
        i = self._detaliul_ales()
        s = self.scara_det if i is None else next((m.get("s") for m in self.fisa().get("detalii") or [] if m["id"] == i), None)
        self.a_scari.get(s, self.a_scari[None]).setChecked(True)
        m = self._partiala_aleasa()
        self.a_adanc[bool(m["pt"]) if m else self.adanc_clic].setChecked(True)
        t = self.fisa().get("texte") or []
        h = t[self.ales[1]]["h"] if self.ales and self.ales[0] == "w" and self.ales[1] < len(t) else self.h_text
        for x, a in self.a_marimi.items():
            a.setChecked(x == h)
        self.a_mana.setEnabled(bool(self.fisa().get("cote")))
        self.a_inapoi.setEnabled(bool(self.fisa().get("scoase")))
        self.ajutor.setText(self._text_ajutor())

    def _text_ajutor(self):
        if not self.un:
            return "Rotita mareste, tras muta foaia, dublu-clic arata toata foaia. " + (
                ("", "Cotele puse de mana, textele si tabelul se muta prin tragere; clic, apoi Del, le sterge; dublu-clic pe un text il modifica.",
                 "Detaliile si sectiunile pe vedere noua se muta tragand de titlu; clic pe titlu (sau pe linia de "
                 "ruptura), apoi Del, le sterge.")[self.taburi.currentIndex()])
        f, n = self.un["fel"], len(self.un["p"])
        if self.un.get("cer"):
            return ("In contur sunt gauri la adancimi diferite: c" if self.un["cer"]["multe"] else "C") + (
                "lic pe alta vedere, pe unde sa treaca planul de sectiune (centrul unei gauri sau orice loc). Enter = alege programul.")
        if self.un["m"]:
            return "Clic unde sa stea cota. Esc = renunta la ea."
        return {"unghi": "Clic pe prima linie dreapta." if not n else "Clic pe a doua linie dreapta.",
                "diam": "Clic pe un cerc sau pe un arc.", "raza": "Clic pe un cerc sau pe un arc.",
                "text": "Clic unde sa inceapa textul (sau pe un text deja pus, ca sa il modificati).",
                "origine": "Clic pe punctul de la care se masoara (colt, centru, mijloc): cotele automate si tabelul se refac de acolo.",
                "sterge": "Clic pe cota, nota, tabelul, originea, traseul de sectiune sau detaliul de sters. Esc = gata.",
                "traseu": "Clic pe primul punct al traseului (centrul unei gauri sau oriunde pe vedere)." if not n else
                          "Clic pe urmatorul punct; clic dreapta sau Enter = gata.",
                "partiala": "Clic pe rand in jurul zonei de taiat (conturul poate iesi din piesa)." if n < 3 else
                            "Clic pe urmatorul punct al conturului; clic dreapta, Enter sau clic pe primul punct = gata.",
                "detaliu": "Clic in centrul zonei de marit." if not n else "Clic la marginea cercului."}.get(
                    f, "Clic pe al doilea punct." if n else "Clic pe primul punct sau pe o linie intreaga.")

    def _straturi(self, fara=None):
        """Reface cotele si textele puse de mana; fara = textul care se scrie acum."""
        if not self.info:
            return
        self.vizor.viu = None
        self.vizor.strat, r = self._strat(self.fisa().get("cote") or [], [None if i == fara else m for i, m in enumerate(self.fisa().get("texte") or [])])
        self.ob_mana, self.pierdute = r.ob, r.pierdute
        self._semne()

    def _strat(self, cote, texte=()):
        from .plansa import Foaie
        dwg, r = self.info.plansa.strat(cote, texte)
        return Foaie(dwg, self.info) if cote or texte else None, r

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

    def _ag(self, p, numai=None):
        """(vederea, punctul in vedere, de ce se poate agata) sau None."""
        pl = self.info.plansa
        v = self.un["v"] or pl.vederea(p, numai)
        return (v, pl.in_vedere(v, p), pl._agatari(v)) if v else None

    def _sub(self, p):
        """Ce s-ar alege cu un clic in p: ("pct", vederea, punctul, felul), ("linie", vederea, a, b), ("arc", vederea, cercul) sau None."""
        f, pl = self.un["fel"], self.info.plansa
        x = self._ag(p, (lambda n: ":" not in n) if f == "origine" else None)
        if x is None:
            return None
        v, q, ag = x
        tol = 9 / self.vizor.z * pl.k / pl.v[v].f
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
            e = min(((distanta(q, a, b), i) for i, (a, b) in enumerate(ag.L) if f == "unghi" or ag.intreg[i]), default=None)
            if e and e[0] < tol:
                return "linie", v, *ag.L[e[1]]
        return None

    def _peste(self, p):
        if not self.info:
            return
        vz, pl = self.vizor, self.info.plansa
        vz.eticheta = ""
        if not self.un:
            o = self._obiect(p) if self.taburi.currentIndex() else None
            vz.setCursor(Qt.SizeAllCursor if o and o.cheie[0] in "mtew" else Qt.PointingHandCursor if o else Qt.OpenHandCursor)
            self._semne(*([("obiect", o, False)] if o and o.cheie != self.ales else []))
            return
        if self.un["fel"] == "sterge":
            o = self._obiect(p)
            self._semne(*([("obiect", o, True)] if o else []))
            return
        if self.un["fel"] == "text":
            o = self._obiect(p)
            self._semne(*([("obiect", o, False)] if o and o.cheie[0] == "w" else []))
            return
        if self.un["fel"] == "partiala":
            self._peste_partiala(p)
            return
        if self.un["fel"] in ("traseu", "detaliu"):
            self._peste_vedere(p)
            return
        if self.un["m"]:
            self._viu(pl.aseaza_cota(self.un["m"], pl.in_vedere(self.un["v"], p)))
            return
        s = self._sub(p)
        if s is None:
            self._semne()
        elif s[0] == "pct":
            vz.eticheta = self._loc_text(s[1], s[2], s[3])
            q = s[2]
            self._semne((s[3], pl.pe_hartie(s[1], q)))
        elif s[0] == "linie":
            self._semne(("linie", pl.pe_hartie(s[1], s[2]), pl.pe_hartie(s[1], s[3])))
        else:
            c = s[2]
            self._semne(("arc", pl.pe_hartie(s[1], c[0]), c[1] * pl.s * pl.v[s[1]].f, c[2], c[3]))

    def _loc_text(self, v, q, fel):
        """Felul punctului si coordonatele lui, de la originea vederii."""
        pl = self.info.plansa
        z = pl.ad.zero.get(pl.baza(v))
        t = "" if z is None else f"   X {q[0] - z.p[0]:.3f}   Y {q[1] - z.p[1]:.3f}".replace(".", ",").replace("-0,000", "0,000")
        return (NUME.get(fel, "") + t).strip()

    # ---- traseul de sectiune si detaliul
    def _punct_liber(self, p):
        """(vederea, punctul, felul lui): un punct al vederii sau, daca nu este niciunul aproape, chiar locul mouse-ului."""
        u, pl = self.un, self.info.plansa
        x = self._ag(p, (lambda n: ":" not in n) if u["fel"] == "traseu" else (lambda n: not n.startswith("d:")))
        if x is None:
            return None
        v, q, ag = x
        tol = 9 / self.vizor.z * pl.k
        if u["fel"] == "detaliu" and u["p"]:
            return v, q, ""
        if len(ag.P):
            e = np.hypot(*(ag.P - q).T)
            i = int(e.argmin())
            if e[i] < tol:
                return v, ag.P[i], ag.fel[i]
        q = np.round(q, 3)
        if u["p"]:                               # aproape drept fata de punctul dinainte: chiar drept
            for i in (0, 1):
                if abs(q[i] - u["p"][-1][i]) < tol:
                    q[i] = u["p"][-1][i]
        return v, q, ""

    def _traseul(self, v, pct):
        """Traseul asa cum se va desena, pe hartie."""
        pl = self.info.plansa
        s = sectiuni.traseu(self.desen, v, pct, self.a_oblic.isChecked(), self.a_capete.isChecked())
        return [pl.pe_hartie(v, q) for q in pl.urma(s).Q]

    def _peste_vedere(self, p):
        u, vz, pl, x = self.un, self.vizor, self.info.plansa, self._punct_liber(p)
        if x is None:
            self._semne()
            return
        v, q, fel = x
        s = [(fel, pl.pe_hartie(v, q))] if fel else []
        if u["fel"] == "detaliu" and u["p"]:
            r = float(np.hypot(*(q - u["p"][0])))
            vz.eticheta = f"R {r:.1f}".replace(".", ",")
            s.append(("arc", pl.pe_hartie(v, u["p"][0]), r * pl.s * pl.v[v].f, 0, 360))
        else:
            vz.eticheta = self._loc_text(v, q, fel)
            if u["p"]:
                try:
                    s.append(("frant", self._traseul(v, [*u["p"], q])))
                except EroareSolid as e:
                    vz.eticheta = str(e)
                    s.append(("frant", [pl.pe_hartie(v, x) for x in (*u["p"], q)]))
        self._semne(*s)

    def _clic_vedere(self, p):
        u, x = self.un, self._punct_liber(p)
        if x is None:
            return
        v, q, fel = x
        if u["fel"] == "detaliu" and u["p"]:
            self._gata_detaliul(v, u["p"][0], float(np.hypot(*(q - u["p"][0]))))
            return
        if u["p"]:
            if np.hypot(*(q - u["p"][-1])) * self.info.plansa.s < 0.5:       # inca o data pe acelasi punct: gata
                self.gata_traseul()
                return
            try:
                self._traseul(v, [*u["p"], q])
            except EroareSolid as e:
                self.ajutor.setText(str(e))
                return
        u.update(v=v, p=[*u["p"], q], semn=[*u.get("semn", []), (q, fel or "capat")])
        self._peste_vedere(p)
        self._stari()

    def gata_traseul(self):
        u = self.un
        if not u or u["fel"] != "traseu" or len(u["p"]) < 2:
            return
        lista = self.fisa().get("sectiuni") or []
        m = {"id": max([x["id"] for x in lista], default=0) + 1, "v": u["v"], "p": [adaosuri.punct(self.desen, u["v"], q) for q in u["p"]],
             "obl": self.a_oblic.isChecked(), "sep": self.a_separat.isChecked(), "cap": self.a_capete.isChecked()}
        self.unealta(None)
        self._pune(sectiuni=[*lista, m])

    def gata(self):
        """Clic dreapta sau Enter: unealta termina cu ce s-a pus pana acum."""
        if self.un and self.un["fel"] == "partiala":
            self._gata_conturul()
        else:
            self.gata_traseul()

    # ---- sectiunea partiala: conturul, apoi (daca trebuie) adancimea, pe alta vedere
    def _loc_partiala(self, p):
        """Vederea si punctul de sub cursor: ale conturului sau, dupa ce este gata, ale adancimii (se agata de punctele vederii)."""
        u, pl = self.un, self.info.plansa
        cer = u.get("cer")
        v = u["v"] or pl.vederea(p, lambda n: ":" not in n and (not cer or n != cer["m"]["v"]))
        if v is None:
            return None
        q = pl.in_vedere(v, p)
        if cer:
            ag = pl._agatari(v)
            e = np.hypot(*(ag.P - q).T) if len(ag.P) else np.array([np.inf])
            if e.min() < 9 / self.vizor.z * pl.k:
                return v, ag.P[int(e.argmin())], ag.fel[int(e.argmin())]
        return v, np.round(q, 3), ""

    def _peste_partiala(self, p):
        u, vz, pl, x = self.un, self.vizor, self.info.plansa, self._loc_partiala(p)
        if u.get("cer"):
            s = [("frant", u["cer"]["zona"])]
            if x:
                v, q, fel = x
                r, i = pl.v[v], int(abs(self._spre(u["cer"]["m"]["v"], v)[1]) > 0.5)
                a, b = q.copy(), q.copy()
                a[1 - i], b[1 - i] = r.a[1 - i] - 5 * pl.k, r.b[1 - i] + 5 * pl.k
                vz.eticheta = self._loc_text(v, q, fel)
                s += [("linie", pl.pe_hartie(v, a), pl.pe_hartie(v, b))] + ([(fel, pl.pe_hartie(v, q))] if fel else [])
            self._semne(*s)
            return
        if x is None:
            self._semne()
            return
        v, q, _fel = x
        P = [*u["p"], q]
        if self._inchide(q):
            P.pop()
            vz.eticheta = "gata"
        try:
            P = [*sectiuni.contur(P).exterior.coords]
        except EroareSolid as e:
            if len(P) > 2:
                vz.eticheta = str(e)
        self._semne(*([("frant", [pl.pe_hartie(v, x) for x in P])] if len(P) > 1 else []))

    @staticmethod
    def _spre(v, k):
        """Directia privirii vederii v, in vederea k."""
        n = VEDERI[v].n
        return np.array([n @ VEDERI[k].x, n @ VEDERI[k].y])

    def _inchide(self, q):
        """Punctul q este iar pe primul punct al conturului?"""
        p = self.un["p"]
        return len(p) > 2 and np.hypot(*(q - p[0])) * self.info.plansa.s * self.vizor.z < 9

    def _clic_partiala(self, p):
        u, pl, x = self.un, self.info.plansa, self._loc_partiala(p)
        if x is None:
            return
        v, q, _fel = x
        if u.get("cer"):
            self._pune_partiala({**u["cer"]["m"], "pt": {"v": v, **adaosuri.punct(self.desen, v, q)}})
            return
        if self._inchide(q):
            self._gata_conturul()
            return
        if u["p"] and np.hypot(*(q - u["p"][-1])) * pl.s < 0.5:              # inca o data in acelasi loc
            return
        u.update(v=v, p=[*u["p"], q], semn=[*u.get("semn", []), (q, "capat")])
        self._peste_partiala(p)
        self._stari()

    def _gata_conturul(self):
        u, pl = self.un, self.info.plansa
        if u.get("cer"):
            self._pune_partiala({**u["cer"]["m"], "pt": None})
            return
        if len(u["p"]) < 3:
            self.ajutor.setText("Conturul are nevoie de cel putin trei puncte.")
            return
        lista = self.fisa().get("partiale") or []
        m = {"id": max([x["id"] for x in lista], default=0) + 1, "v": u["v"], "p": [[float(x) for x in q] for q in u["p"]], "pt": None}
        try:
            z = sectiuni.partiala(self.desen, m).zona
        except EroareSolid as e:
            self.ajutor.setText(str(e))
            return
        multe = len(sectiuni.adancimi(self.desen, m["v"], z)) > 1
        if (multe or self.adanc_clic) and any(":" not in n and n != m["v"] for n in pl.v):
            self._cere_adancimea(m, z, multe)
        else:
            self._pune_partiala(m)

    def _cere_adancimea(self, m, z, multe=False):
        u, pl = self.un, self.info.plansa
        u.update(v=None, p=[], semn=[], cer=dict(m=m, multe=multe, zona=[pl.pe_hartie(m["v"], q) for q in z.exterior.coords]))
        self._semne(("frant", u["cer"]["zona"]))
        self._stari()

    def _pune_partiala(self, m):
        try:
            self.desen.linii(m["v"], sectiuni.partiala(self.desen, m).sec)
        except EroareSolid as e:
            self.ajutor.setText(str(e))
            return
        lista = self.fisa().get("partiale") or []
        self.unealta(None)
        self._pune(partiale=[m if x["id"] == m["id"] else x for x in lista] + ([] if any(x["id"] == m["id"] for x in lista) else [m]))

    def _partiala_aleasa(self):
        a = self.ales
        return next((m for m in self.fisa().get("partiale") or [] if m["id"] == a[1]), None) if a and a[0] == "r" else None

    def adancimea(self, clic):
        """Din meniu: planul sectiunii partiale alese (sau al celor care urmeaza), ales de program sau cu un clic pe alta vedere."""
        m = self._partiala_aleasa()
        if m is None:
            self.adanc_clic = clic
        elif not clic:
            self._pune_partiala({**m, "pt": None})
        elif not any(":" not in n and n != m["v"] for n in self.info.plansa.v):
            self.ajutor.setText("Adancimea se alege pe alta vedere: bifati inca o vedere.")
        else:
            self.unealta("partiala", True)
            self._cere_adancimea(m, sectiuni.contur(m["p"]))

    def _gata_detaliul(self, v, c, r):
        pl = self.info.plansa
        els, has = pl._continut(v, pl.k)
        if r * pl.s < 1 or not any(sectiuni.decupeaza([e], c, r) for e, strat, _a in els if strat != "AXE"):
            self.ajutor.setText("In cerc nu este nimic de aratat: trageti un cerc mai mare.")
            return
        lista = self.fisa().get("detalii") or []
        m = {"id": max([x["id"] for x in lista], default=0) + 1, "v": v, "c": adaosuri.punct(self.desen, pl.baza(v), c), "r": round(r, 4),
             "s": self.scara_det}
        self.unealta(None)
        self._pune(detalii=[*lista, m])

    def _detaliul_ales(self):
        """id-ul detaliului ales pe plansa, sau None."""
        a = self.ales
        return a[1] if a and a[0] == "c" else int(a[1][2:]) if a and a[0] == "e" and a[1].startswith("d:") else None

    def scara_detaliului(self, x):
        i = self._detaliul_ales()
        if i is None:
            self.scara_det = x
        else:
            ales = self.ales
            # la alta marime, locul il alege din nou programul
            self._pune(detalii=[{**{k: q for k, q in m.items() if k not in ("loc", "f")}, "s": x} if m["id"] == i else m for m in self.fisa()["detalii"]])
            self.ales = ales
            self._semne()
            self._stari()

    # ---- clicurile
    def _clic(self, p):
        if not self.info:
            return
        u, pl = self.un, self.info.plansa
        if not u:
            o = self._obiect(p) if self.taburi.currentIndex() else None
            self.ales = o.cheie if o else None
            self._semne()
            self._stari()
            return
        if u["fel"] == "sterge":
            o = self._obiect(p)
            if o:
                self.sterge(o.cheie)
            return
        if u["fel"] == "text":
            o = self._obiect(p)
            self._scrie_text((p[0], p[1] + self.h_text / 2), o.cheie[1] if o and o.cheie[0] == "w" else None)
            return
        if u["fel"] == "partiala":
            self._clic_partiala(p)
            return
        if u["fel"] in ("traseu", "detaliu"):
            self._clic_vedere(p)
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
        baza = pl.baza(v)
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
            m = {"v": v, "fel": u["fel"], "p": [adaosuri.punct(d, baza, q) for q in u["p"]]}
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
        elif cheie[0] == "w":
            self._pune(texte=[m for i, m in enumerate(f["texte"]) if i != cheie[1]])
        elif cheie[0] == "t":
            self._pune(tabel=None)
        elif cheie[0] == "o":
            self._pune(origine={k: x for k, x in f["origine"].items() if k != cheie[1]})
        elif cheie[0] == "s" and cheie[1] is None:           # sectiunea programului
            self.sect.setChecked(False)
        elif cheie[0] == "r":
            self._pune(partiale=[m for m in f["partiale"] if m["id"] != cheie[1]])
        elif cheie[0] in "sce":                  # un traseu cu sectiunea lui sau un detaliu, cu tot ce este pus pe ele
            fel, i = ("s", cheie[1]) if cheie[0] == "s" else ("d", cheie[1]) if cheie[0] == "c" else (cheie[1][0], int(cheie[1][2:]))
            pleaca = {f"{fel}:{i}"}
            pleaca |= {f"d:{m['id']}" for m in f.get("detalii") or [] if m["v"] in pleaca}
            self._pune(sectiuni=[m for m in f.get("sectiuni") or [] if f"s:{m['id']}" not in pleaca],
                       detalii=[m for m in f.get("detalii") or [] if f"d:{m['id']}" not in pleaca],
                       cote=[m for m in f.get("cote") or [] if m["v"] not in pleaca])
        else:                                    # o cota sau o nota pusa de program
            self._pune(scoase=[*(f.get("scoase") or []), list(cheie)])
        self._stari()

    def sterge_ales(self):
        if self.ales and not self.un:
            self.sterge(self.ales)

    # ---- mutarea
    def _apuca(self, p):
        o = self._obiect(p) if self.taburi.currentIndex() else None
        self._trag = (o.cheie, p) if o and o.cheie[0] in "mtew" else None
        return self._trag is not None

    def _mutata(self, p):
        (cheie, p0), pl = self._trag, self.info.plansa
        if cheie[0] == "t":
            return pl.tab.x + p[0] - p0[0], pl.tab.y + p[1] - p0[1]
        if cheie[0] == "w":
            loc = self.fisa()["texte"][cheie[1]]["loc"]
            return [round(float(loc[0] + p[0] - p0[0]), 2), round(float(loc[1] + p[1] - p0[1]), 2)]
        if cheie[0] == "e":
            return pl.loc[cheie[1]][0] + p[0] - p0[0], pl.loc[cheie[1]][1] + p[1] - p0[1]
        m = copy.deepcopy(self.fisa()["cote"][cheie[1]])
        return pl.aseaza_cota(m, pl.in_vedere(m["v"], p))

    def _trage(self, p):
        x, t = self._mutata(p), self.info.plansa.tab
        self.ales = None
        if self._trag[0][0] == "t":
            self._semne(("cutie", x, (x[0] + t.w, x[1] - t.h)))
            return
        if self._trag[0][0] == "w":
            m = self.fisa()["texte"][self._trag[0][1]]
            a, w, h = cutie(m["t"], x, m["h"], latime)
            self._semne(("cutie", a + (-1, 1), a + (w + 1, -h - 1)))
            return
        if self._trag[0][0] == "e":
            r = self.info.plansa.v[self._trag[0][1]]
            self._semne(("cutie", (x[0], x[1] + r.h + 8), (x[0] + r.w, x[1])))
            return
        if self.vizor.viu is None:               # la inceputul mutarii: celelalte cote, fara ea
            self.vizor.strat = self._strat([m for i, m in enumerate(self.fisa()["cote"]) if i != self._trag[0][1]], self.fisa().get("texte") or [])[0]
        self._viu(x)

    def _lasa(self, p):
        x, i = self._mutata(p), self._trag[0]
        self._trag = None
        if i[0] == "t":
            self._pune(tabel={**self.fisa()["tabel"], "loc": [round(float(q), 2) for q in x], "f": self.info.format, "nb": self.info.plansa.tab.nb})
        elif i[0] == "w":
            self._pune(texte=[{**m, "loc": x} if j == i[1] else m for j, m in enumerate(self.fisa()["texte"])])
        elif i[0] == "e":
            c, n = "sectiuni" if i[1][0] == "s" else "detalii", int(i[1][2:])
            self._pune(**{c: [{**m, "loc": [round(float(q), 2) for q in x], "f": self.info.format} if m["id"] == n else m for m in self.fisa()[c]]})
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
