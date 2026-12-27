"""Ce pune utilizatorul pe desenul tehnic, peste ce se face singur: originea, tabelul de gauri si cotele puse de mana. Fara Qt.

`Adaosuri` este o parte din `desen_tehnic._Plansa`. Datele stau in `Document.fise[corp]` (deci in fisierul .m3d):
  "origine"  {vederea: punct}
  "tabel"    {"grup": bool, "loc": [x, y], "f": formatul, "nb": cate coloane de tabel}; "loc" numai daca a fost mutat
  "cote"     [{"v": vederea, "fel", "p": [punct...], asezarea}]
  "texte"    [{"t": textul, "loc": coltul din stanga sus, in mm pe hartie, "h": inaltimea literelor}]
  "scoase"   [cheile cotelor si notelor automate sterse]
Un punct este {"q": [x, y] in vedere, "ref": punctul important al corpului (`Document.punct`), daca este unul}: cu "ref", cota merge
dupa piesa cand se modifica; altfel ramane numai cat timp mai este un punct al piesei acolo. O cota ramasa fara puncte nu se
deseneaza: mai bine lipsa decat gresita.
`self.ob` = ce se poate alege pe foaie: NS(cheie, caps = [(p, q, raza)] capsule pe hartie, in mm)."""
import math
from collections import OrderedDict
from types import SimpleNamespace as NS

import numpy as np
import shapely

from . import sectiuni
from .profile import nr
from .solid import EroareSolid

FELURI = OrderedDict((("oriz", "Orizontala"), ("vert", "Verticala"), ("alin", "Aliniata"), ("unghi", "Unghiulara"),
                      ("diam", "Diametru"), ("raza", "Raza")))
TOL = 2e-3
RAND = 5.0                                       # inaltimea unui rand de tabel, pe hartie
PAS_TEXT = 1.6                                   # distanta dintre randurile unui text, in inaltimi de litera
TITLU = "TABEL GAURI"                            # ca in DXF Manager


# ============================================================ de ce se poate agata o cota
def agatari(d, k, sec, ascunse, rup=()):
    """Punctele, liniile si cercurile desenate in vederea k (sec = sectiunea care se vede in ea) -> NS(P (N x 2), fel, L = [(a, b)], C = [(centru, raza, a0, a1)])."""
    cheie = "agatari", k, sec and sec.cheie, ascunse, tuple(r.cheie for r in rup)
    if cheie in d._gata:
        return d._gata[cheie]
    vaz, asc, _h, _r = sectiuni.compune(d, k, sec, rup)
    pct, L, C, intreg = OrderedDict(), [], [], []
    margini = [r.zona.exterior for r in rup] + ([sec.zona.exterior] if sec and sec.zona is not None else [])

    def rupt(q):
        """Linia se opreste aici numai fiindca este la marginea sectiunii partiale?"""
        return any(m.distance(shapely.Point(*q)) < 1e-6 for m in margini)

    def pune(q, fel):
        pct.setdefault((round(float(q[0]), 3) + 0.0, round(float(q[1]), 3) + 0.0), (np.asarray(q, float), fel))
    els = vaz + (asc if ascunse and not sec else [])
    for e in els:                                # intai capetele si centrele: au intaietate fata de mijlocuri
        if e[0] == "L":
            L.append((e[1], e[2]))
            bune = [not rupt(q) for q in e[1:3]]
            intreg.append(all(bune))
            for q, b in zip(e[1:3], bune):
                if b:
                    pune(q, "capat")
        elif e[0] == "A":
            C.append(e[1:5])
            pune(e[1], "centru")
            if e[4] - e[3] < 360 - 1e-6:
                for a in np.radians(e[3:5]):
                    q = e[1] + e[2] * np.array([math.cos(a), math.sin(a)])
                    if not rupt(q):
                        pune(q, "capat")
        else:
            for q in (e[1][0], e[1][-1]):
                if not rupt(q):
                    pune(q, "capat")
    o = NS(cruci=[], axe=[], filete=[])
    if sec:
        o.axe = sectiuni.axe(d, sec)
    else:
        d._cruci(k, o)
    for P, g in o.axe:
        if g.fel == "rev" or ascunse or sec:
            pune(P[0], "centru")
            pune(P[1], "centru")
    for r in rup:
        for P, g in sectiuni.axe(d, r.sec):
            for q in P:
                if r.zona.distance(shapely.Point(*q)) < 1e-6:
                    pune(q, "centru")
                    o.axe.append((P, g))
    for (a, b), bun in zip(L, intreg):
        if bun:
            pune((a + b) / 2, "mijloc")
    r = NS(P=np.array([p for p, _f in pct.values()]).reshape(-1, 2), fel=[f for _p, f in pct.values()], L=L, C=C, axe=o.axe, intreg=intreg)
    d._gata[cheie] = r
    return r


def _puncte_corp(d):
    """Punctele importante ale corpurilor, si cele care nu mai sunt pe ele: (pozitiile N x 3, [(corpul, punctul)])."""
    if "puncte" not in d._gata:
        p = [(c, q) for c in d.corpuri for q in d.doc.puncte_corp(c, d.elemente(c), True)]
        d._gata["puncte"] = np.array([q["p"] for _c, q in p]).reshape(-1, 3), p
    return d._gata["puncte"]


def punct(d, k, q):
    """Punctul q din vederea k, legat de piesa daca este unul din punctele ei importante."""
    from .desen_tehnic import VEDERI
    out = {"q": [round(float(x), 6) for x in q]}
    if k is None:                                # sectiune rotita
        return out
    v, (P, pct) = VEDERI[k], _puncte_corp(d)
    if len(P):
        e = np.hypot(P @ v.x - q[0], P @ v.y - q[1])
        for i in np.argsort(e, kind="stable")[:30]:
            c, x = pct[i]
            if e[i] < TOL and (x["fel"] == "centru" or d.doc._pe_corp(c["forma"], [x["p"][None, :]])[0]):
                out["ref"] = x["ref"]
                break
    return out


def _dupa_ref(d, k, pt):
    """Locul de acum al punctului piesei, in vederea k; None daca nu mai exista."""
    from .desen_tehnic import VEDERI
    c = next((c for c in d.corpuri if pt["ref"]["op"] in c["st"]), None)
    if c is None or k is None:
        return None
    try:
        p = d.doc.punct(pt["ref"], c["st"]).p
    except (EroareSolid, KeyError, IndexError):
        return None
    return np.array([p @ VEDERI[k].x, p @ VEDERI[k].y])


def unde(d, k, pt):
    """Locul unui punct de traseu sau de detaliu: merge dupa piesa, dar ramane si unde a fost pus."""
    q = _dupa_ref(d, k, pt) if pt.get("ref") else None
    return np.array(pt["q"], float) if q is None else q


def rezolva(d, k, pt, ag):
    """Unde este acum punctul, sau None daca nu mai este pe desen."""
    q = _dupa_ref(d, k, pt) if pt.get("ref") else np.array(pt["q"], float)
    return q if q is not None and len(ag.P) and np.hypot(*(ag.P - q).T).min() < TOL else None


# ============================================================ originea si gaurile
def zerouri(d, vederi, cote, origine, sec):
    """De unde se masoara in fiecare vedere: {k: NS(p, pus = aleasa aici, ales = [pe x, pe y] aleasa undeva)}.
    Originea aleasa intr-o vedere este valabila si in celelalte, pe axa comuna."""
    from .desen_tehnic import VEDERI
    lume, out, rau = {}, {}, []
    for k in (d.T, d.V, *VEDERI):                # la contraziceri conteaza vederea principala
        if k in origine and k in cote and k not in out:
            s = sec.get(k) or (sectiuni.automata(d) if k == d.V else None)
            q = next((x for x in (rezolva(d, k, origine[k], agatari(d, k, t, not t)) for t in ((None, s) if s else (None,))) if x is not None), None)
            if q is None:
                rau.append(k)
                continue
            out[k] = NS(p=q, pus=True, ales=[True, True])
            for i, u in enumerate((VEDERI[k].x, VEDERI[k].y)):
                j = int(np.argmax(np.abs(u)))
                lume.setdefault(j, float(q[i]) * float(u[j]))
    for k in cote:
        if k in out:
            continue
        v, p, ales = VEDERI[k], [], []
        for i, u in enumerate((v.x, v.y)):
            j = int(np.argmax(np.abs(u)))
            ales.append(j in lume)
            p.append(lume[j] * float(u[j]) if j in lume else cote[k].zero[i] if cote[k].zero[i] is not None else
                     float(min(d.lim[0] @ u, d.lim[1] @ u)))
        out[k] = NS(p=np.array(p), pus=False, ales=ales)
    are = set()                                  # centrul piesei rotunde se coteaza de la originea aleasa o singura data
    for k in sorted(cote, key=lambda k: (k != d.T, k != d.V)):
        j = [int(np.argmax(np.abs(u))) for u in (VEDERI[k].x, VEDERI[k].y)]
        out[k].centru = [cote[k].zero[i] is not None and out[k].ales[i] and j[i] not in are for i in (0, 1)]
        are |= {j[i] for i in (0, 1) if out[k].centru[i]}
    return out, rau


def _observatii(f):
    """Ce scrie in tabel in dreptul gaurii, pe langa diametru."""
    o, s = f.s["op"], f.s
    ad = "" if s["strapuns"] else f"{nr(abs(s['h']['sfarsit'] - s['h']['start']))} adanc"
    if o["fel"] == "surub":
        v = o.get("surub") or "tarod"
        t = f"M{o['filet']}" + (f" x {ad}" if ad else "") if v == "tarod" else \
            f"trecere M{o['filet']}" if v == "trecere" else f"lamaj Ø{nr(o['lamaj'])} x {nr(o['lamaj_h'])} (M{o['filet']})"
        return t + (f", {ad}" if ad and v != "tarod" else "")
    if o["fel"] == "stift":
        return "stift"
    if o["fel"] == "stanta":
        return f"stanta: {nr(o['drept'])} drept, apoi {nr(o['unghi'])}°"
    return ", ".join(x for x in (ad, f"perete {nr(o['unghi'])}°" if o.get("unghi") else "") if x)


def raza_mare(f):
    """Raza celui mai mare cerc desenat al gaurii (lamaj, filet)."""
    o = f.s["op"]
    return max(f.r, (o.get("lamaj") or 0) / 2 if o.get("surub") == "lamaj" else
               float(o["filet"]) / 2 if o["fel"] == "surub" and (o.get("surub") or "tarod") == "tarod" else 0)


def raza_mica(f):
    """Raza burghiului: la gaura cu lamaj, gaura de dupa lamaj."""
    o = f.s["op"]
    return o["gaura"] / 2 if o.get("surub") == "lamaj" and o["fel"] == "surub" else f.r


def randuri(d, vederi, zero, grup):
    """Gaurile rotunde: [NS(nr, k, p, r, text = (nr, x, y, diametrul, observatii))], numerotate de sus in jos, de la stanga la dreapta;
    grup = intai dupa diametru. Gaurile cu acelasi centru au un singur rand."""
    from .desen_tehnic import VEDERI
    out = []
    for k in dict.fromkeys([k for k in (d.T, *vederi) if k in vederi and k != "izo"]):
        v, g = VEDERI[k], OrderedDict()
        for f in d.f:
            if f.fel == "gol" and f.cerc and abs(f.d @ v.n) > 1 - 1e-7:
                p = (float(f.a @ v.x), float(f.a @ v.y))
                g.setdefault((round(p[0], 3), round(p[1], 3)), []).append((f, p))
        val = []
        for x in g.values():
            x.sort(key=lambda q: q[0].r)
            p = x[0][1]
            ob = []
            for i, (f, _p) in enumerate(x):
                t = _observatii(f) + (" (din spate)" if f.d @ v.n > 0 and not f.s["strapuns"] else "")
                ob.append((f"Ø{nr(2 * raza_mica(f))} " if i else "") + t)
            val.append((p, max(raza_mare(f) for f, _p in x), nr(2 * raza_mica(x[0][0])), "; ".join(t.strip() for t in ob if t.strip()), raza_mica(x[0][0]), len(x)))
        val.sort(key=lambda q: ((-round(q[4], 3), q[3]) if grup else ()) + (-round(q[0][1], 2), q[0][0]))
        for p, r, dia, ob, _r, n in val:
            out.append(NS(nr=len(out) + 1, k=k, cate=n, p=p, r=r, text=(str(len(out) + 1), nr(p[0] - zero[k].p[0]), nr(p[1] - zero[k].p[1]), dia, ob)))
    return out


def tabel(rand):
    """Tabelul gata de asezat: NS(linii = [texte sau titlul vederii], lat = latimile coloanelor)."""
    from .desen_tehnic import VEDERI, latime
    if not rand:
        return None
    cap = ("Nr.", "X", "Y", "Ø", "Observatii")
    lat = [max(latime(t) for t in (cap[j], *(r.text[j] for r in rand))) + 4 for j in range(5)]
    if not any(r.text[4] for r in rand):
        cap, lat = cap[:4], lat[:4]
    linii, k = [], None
    mai = len({r.k for r in rand}) > 1
    for r in rand:
        if mai and r.k != k:
            linii.append(VEDERI[r.k].text)
        k = r.k
        linii.append(r.text[:len(cap)])
    return NS(cap=cap, lat=lat, linii=linii)


# ============================================================ pe plansa
def spatii(cadru, ocup):
    """Dreptunghiurile libere (cat mai mari) dintre cele ocupate."""
    x0, y0, x1, y1 = cadru
    X = sorted({x0, x1, *(q for o in ocup for q in (o[0], o[2]) if x0 < q < x1)})
    out = []
    for i, a in enumerate(X):
        for b in X[i + 1:]:
            y = y0
            for o in sorted((o for o in ocup if a < o[2] - 0.01 and o[0] < b - 0.01), key=lambda o: o[1]):
                if o[1] > y + 0.01:
                    out.append((a, y, b, min(o[1], y1)))
                y = max(y, o[3])
            if y < y1 - 0.01:
                out.append((a, y, b, y1))
    return out


class Adaosuri:
    # self: _Plansa (d, v, k, s, ad, ob...)
    def _aseaza_tabel(self, ocup):
        """Locul tabelului: unde l-a dus utilizatorul sau sus in dreapta, in cat mai putine coloane. -> a incaput?"""
        t, a = self.ad.tabel, self.ad.date.get("tabel") or {}
        n = len(t.linii)

        def marime(nb):
            return nb * sum(t.lat) + (nb - 1) * 2, (math.ceil(n / nb) + 2) * RAND
        x0, y0, x1, y1 = self.cadru
        if a.get("loc") and a.get("f") == self.f:
            nb = min(max(int(a.get("nb") or 1), 1), n)
            w, h = marime(nb)
            x = min(max(a["loc"][0], x0), max(x1 - w, x0))
            self.tab = NS(nb=nb, x=x, y=max(min(a["loc"][1], y1), y0 + h), w=w, h=h)
            return True
        lib = spatii(self.cadru, ocup)
        for nb in range(1, min(n, 8) + 1):
            w, h = marime(nb)
            bun = [q for q in lib if q[2] - q[0] >= w + 6 and q[3] - q[1] >= h + 6]
            if bun:
                q = max(bun, key=lambda q: (q[3], q[2]))
                self.tab = NS(nb=nb, x=q[2] - 3 - w, y=q[3] - 3, w=w, h=h)
                return True
        w, h = marime(1)
        self.tab = NS(nb=1, x=x1 - w, y=y1, w=w, h=h)
        return False

    def _ob(self, cheie, *caps):
        self.ob.append(NS(cheie=cheie, caps=[(np.asarray(p, float), np.asarray(q, float), r) for p, q, r in caps]))

    def _scos(self, *cheie):
        return cheie in self.ad.scoase

    def _tabelul(self):
        """Tabelul, numerele de langa gauri."""
        from .desen_tehnic import H
        t, b, k = self.ad.tabel, self.tab, self.k
        L = lambda x0, y0, x1, y1: self.m.add_line((x0 * k, y0 * k), (x1 * k, y1 * k), dxfattribs={"layer": "TABEL_GAURI"})
        pe = math.ceil(len(t.linii) / b.nb)
        w1 = sum(t.lat)
        for i in range(b.nb):
            x, lin = b.x + i * (w1 + 2), t.linii[i * pe:(i + 1) * pe]
            jos = b.y - (len(lin) + 2) * RAND
            for j in range(len(lin) + 3):
                L(x, b.y - j * RAND, x + w1, b.y - j * RAND)
            L(x, b.y, x, jos)
            L(x + w1, b.y, x + w1, jos)
            self._text(TITLU, (x + w1 / 2, b.y - RAND / 2), H, "TABEL_GAURI", la="MIDDLE_CENTER")
            xc = np.cumsum([0, *t.lat]) + x
            for j, r in enumerate([t.cap, *lin]):
                y = b.y - (j + 1) * RAND
                if isinstance(r, str):
                    self._text(r, (x + w1 / 2, y - RAND / 2), H, "TABEL_GAURI", la="MIDDLE_CENTER")
                    continue
                for c, s in enumerate(r):
                    if c:
                        L(xc[c], y, xc[c], y - RAND)
                    if s:
                        self._text(s, ((xc[c] + xc[c + 1]) / 2, y - RAND / 2), H, "TABEL_GAURI", la="MIDDLE_CENTER")
        self._ob(("t",), *(((b.x, y), (b.x + b.w, y), RAND / 2) for y in np.arange(b.y - RAND / 2, b.y - b.h, -RAND)))
        for r in self.ad.rand:
            o = (np.array(r.p) - self.v[r.k].a) * self.s + self.loc[r.k] + r.r * self.s * 0.7071 + 0.4
            self._text(str(r.nr), o, H, "TABEL_GAURI", la="BOTTOM_LEFT")

    def _semnul(self, n):
        """Semnul de origine: cerc cu doua sferturi pline, cruce si X0,Y0."""
        k, z = self.k, self.ad.zero[n]
        c = np.asarray(z.p) - self.v[n].a + np.array(self.loc[n]) * k
        at, r = {"layer": "TABEL_GAURI"}, 1.9 * k
        for u in ((1, 0), (0, 1)):
            self.m.add_line(c - np.array(u) * 4.5 * k, c + np.array(u) * 4.5 * k, dxfattribs=at)
        self.m.add_circle(c, r, dxfattribs=at)
        for a in (0, 180):
            h = self.m.add_hatch(dxfattribs=at)
            h.set_solid_fill(color=7)
            u = np.radians(np.linspace(a, a + 90, 13))
            h.paths.add_polyline_path([c, *(c + r * np.array([math.cos(x), math.sin(x)]) for x in u)], is_closed=True)
        o = np.array([1.2, -1.6])                # textul trece dincolo de cercurile care l-ar taia (originea in centrul unei gauri)
        for R in sorted(x[1] * self.s for x in self._agatari(n).C if np.hypot(*(x[0] - z.p)) < TOL):
            if np.hypot(*o) < R < np.hypot(*o) + 9:
                o = np.array([0.7071, -0.7071]) * R + (0.4, -0.4)
        self._text("X0,Y0", c * self.s + o, 2.0, "TABEL_GAURI", la="TOP_LEFT")
        if z.pus:
            self._ob(("o", n), (c * self.s, c * self.s, 2.5))

    # ---- cotele puse de mana
    def marit(self):
        return {"dimlfac": 1 / self.fac} if self.fac != 1 else {}

    def pe_hartie(self, n, q):
        return (np.asarray(q, float) - self.v[n].a) * self.s * self.v[n].f + self.loc[n]

    def in_vedere(self, n, p):
        return (np.asarray(p, float) - self.loc[n]) * self.k / self.v[n].f + self.v[n].a

    def vederea(self, p, numai=None):
        """Vederea in dreptul careia este punctul de pe hartie; numai(n) = care se iau in seama."""
        def dist(n):
            a, b = np.array(self.loc[n]), np.array(self.loc[n]) + (self.v[n].w, self.v[n].h)
            return float(np.hypot(*np.maximum(np.maximum(a - p, p - b), 0)))
        n = min((n for n in reversed(self.v) if numai is None or numai(n)), key=dist, default=None)
        return n if n and dist(n) < 25 else None

    def aseaza_cota(self, m, q):
        """Pune linia de cota la punctul q (in vederea ei): tine minte locul pe hartie, sa ramana bun la alta scara."""
        r, fel, p = self.v[m["v"]], m["fel"], [np.array(x["q"], float) for x in m["p"]]
        ag, s, baza = self._agatari(m["v"]), self.s * r.f, self.baza(m["v"])
        p = [x if (y := rezolva(self.d, baza, pt, ag)) is None else y for x, pt in zip(p, m["p"])]
        q = np.asarray(q, float)
        if fel in ("oriz", "vert"):
            i = 1 if fel == "oriz" else 0
            x = float(q[i])
            m["loc"] = ["a", (r.a[i] - x) * s] if x < r.a[i] else ["b", (x - r.b[i]) * s] if x > r.b[i] else ["i", x]
            m["loc"][1] = round(float(m["loc"][1]), 4)
        elif fel == "alin":
            u = (p[1] - p[0]) / max(np.hypot(*(p[1] - p[0])), 1e-9)
            m["loc"] = round(float((q - p[0]) @ (-u[1], u[0])) * s, 4)
        elif fel == "unghi":
            V, d1, d2 = _varf(*p)
            w = np.linalg.solve(np.column_stack([d1, d2]), q - V)
            m["s"], m["r"] = [1 if x >= 0 else -1 for x in w], round(float(max(np.hypot(*(q - V)), 3 / s)), 4)
        else:
            w = q - p[0]
            m["loc"] = [round(math.degrees(math.atan2(w[1], w[0])), 3), round(float(np.hypot(*w) - m["r"]) * s, 4)]
        return m

    def cota_mana(self, m, cheie=None):
        """Deseneaza cota in self.m. -> True; None daca vederea ei nu este pe plansa; False daca nu mai are de ce sa se lege."""
        n, fel, k = m["v"], m["fel"], self.k
        if n not in self.v:
            return None
        self.fac = self.v[n].f
        try:
            return self._cota_mana(m, n, fel, k, cheie)
        finally:
            self.fac = 1.0

    def _cota_mana(self, m, n, fel, k, cheie):
        ag, r = self._agatari(n), self.v[n]
        p = [rezolva(self.d, self.baza(n), x, ag) for x in m["p"]]
        if any(x is None for x in p):
            return False
        f = self._pe_foaie(n)
        at = dict(dimstyle="COTE", override=self.marit(), dxfattribs={"layer": "COTE"})
        if fel in ("oriz", "vert", "alin"):
            a, b = p
            if fel == "alin" and np.hypot(*(b - a)) > 1e-6 or fel != "alin" and abs((b - a)[0 if fel == "oriz" else 1]) > 1e-6:
                text = ("Ø" if self._este_diametru(n, a, b, fel, ag) else "") + "<>"
            else:
                return False
            if fel == "alin":
                self._cota_alin(f(a), f(b), m["loc"] * k, text, cheie)
                return True
            i = 1 if fel == "oriz" else 0
            t, x = m["loc"]
            x = r.a[i] - x * k / r.f if t == "a" else r.b[i] + x * k / r.f if t == "b" else x
            loc = np.array(p[0])
            loc[i] = x
            self._cota(f(a), f(b), f(loc), fel == "oriz", text, cheie)
        elif fel == "unghi":
            return self._cota_unghi(p, m, f, at, cheie)
        else:
            c = [x for x in ag.C if np.hypot(*(x[0] - p[0])) < TOL]
            raze = sorted({round(x[1], 4) for x in c}, key=lambda x: abs(x - m["r"]))
            if not raze or abs(raze[0] - m["r"]) > 1e-3 and len(raze) > 1:
                return False                     # cercul masurat nu mai exista
            self._cota_raza(f(p[0]), raze[0] * r.f, m, at, cheie)
        return True

    def _este_diametru(self, n, a, b, fel, ag):
        """Cota de la un perete la celalalt al unei gauri sau al unui arbore vazut din lateral se scrie cu Ø."""
        for P, g in ag.axe:
            u = P[1] - P[0]
            u = u / max(np.hypot(*u), 1e-9)
            w = np.array([-u[1], u[0]])
            d = (b - a) if fel == "alin" else np.array([b[0] - a[0], 0.0]) if fel == "oriz" else np.array([0.0, b[1] - a[1]])
            if abs(d @ u) > 1e-3 or abs((a - P[0]) @ w + (b - P[0]) @ w) > 2e-3:
                continue
            R, s = abs(d @ w) / 2, sorted(float((q - P[0]) @ u) for q in P)
            if not all(s[0] - 1e-3 <= (q - P[0]) @ u <= s[1] + 1e-3 for q in (a, b)):
                continue
            if g.fel == "rev":
                raze = set(np.round(g.g.sr(np.array([q for e in g.g.p.lant for q in (e.get("a"), e.get("b")) if q is not None]))[1], 3))
            else:
                raze = {round(g.r, 3), round(raza_mare(g), 3)} | {
                    round(x.lant[0]["r"], 3) for x in g.s["p"].values() if x.lant[0]["t"] == "C"}
            if any(abs(R - x) < 2e-3 for x in raze):
                return True
        return False

    def _cota_alin(self, a, b, h, text, cheie):
        from .desen_tehnic import H, latime
        d = self.m.add_aligned_dim(p1=tuple(a), p2=tuple(b), distance=h, text=text, dimstyle="COTE", override=self.marit(), dxfattribs={"layer": "COTE"})
        L, k = np.hypot(*(b - a)), self.k
        u = (b - a) / L
        v = np.array([-u[1], u[0]]) * h
        w = latime(text.replace("<>", nr(L / self.fac))) * k
        m = (a + b) / 2 + v
        if L < w + 1.5 * k:
            s = np.array([-u[1], u[0]]) * (1 if u[0] > 1e-9 or abs(u[0]) <= 1e-9 and u[1] < 0 else -1)
            m = a + v - u * (6 * k + w / 2) + s * (H / 2 + 0.7) * k
            d.set_location(tuple(m))
        d.render()
        self._ob(cheie, (a * self.s + v * self.s, b * self.s + v * self.s, 1.2), ((m - u * w / 2) * self.s, (m + u * w / 2) * self.s, H))

    def _cota_raza(self, c, R, m, at, cheie):
        from .desen_tehnic import H, latime
        diam, k = m["fel"] == "diam", self.k
        text = ("Ø" + nr(2 * R / self.fac)) if diam else "R" + nr(R / self.fac)
        w = latime(text) * k
        a, e = math.radians(m["loc"][0]), R + m["loc"][1] * k
        if e + w / 2 > R - 3.5 * k:              # nu incape in cerc, intre centru si sageata
            e = max(e, R + w / 2 + 2 * k)
        u = np.array([math.cos(a), math.sin(a)])
        n = np.array([-u[1], u[0]]) * (1 if u[0] > 1e-9 or abs(u[0]) <= 1e-9 and u[1] < 0 else -1)
        t = c + u * e + n * (H / 2 + 0.7) * k
        d = (self.m.add_diameter_dim if diam else self.m.add_radius_dim)(center=tuple(c), radius=R, location=tuple(t), **at)
        d.render()
        if e > R:                                # linia de sub text, legata de cerc
            self.m.doc.blocks.get(d.dimension.dxf.geometry).add_line(tuple(c + u * R), tuple(c + u * (e + w / 2)), dxfattribs={"layer": "COTE"})
        s = self.s
        self._ob(cheie, ((c - u * R * diam) * s, (c + u * max(R, e + w / 2)) * s, 1.2), ((t - u * w / 2) * s, (t + u * w / 2) * s, H * 0.8))

    def _cota_unghi(self, p, m, f, at, cheie):
        from .desen_tehnic import H
        V, d1, d2 = _varf(*p)
        if V is None:
            return False
        e, ln = [d1 * m["s"][0], d2 * m["s"][1]], [p[:2], p[2:]]
        if e[0][0] * e[1][1] - e[0][1] * e[1][0] < 0:
            e, ln = e[::-1], ln[::-1]
        r, q = m["r"], []
        for u, x in zip(e, ln):                  # de unde porneste linia ajutatoare: capatul liniei dinspre arc
            s = sorted(float((y - V) @ u) for y in x)
            q.append(V + u * max(min(max(r, s[0]), s[1]), 1e-3))
        t = math.acos(min(max(float(e[0] @ e[1]), -1), 1))
        a = math.atan2(e[0][1], e[0][0]) + np.linspace(0, t, 13)
        A = f(V) + r * self.fac * np.column_stack([np.cos(a), np.sin(a)])
        at["override"] = {}                      # unghiul nu se schimba la marire
        self.m.add_angular_dim_3p(base=tuple(A[6]), center=tuple(f(V)), p1=tuple(f(q[0])), p2=tuple(f(q[1])), **at).render()
        A = A * self.s
        self._ob(cheie, *((x, y, 1.2) for x, y in zip(A, A[1:])), (A[6], A[6], H * 1.5))
        return True

    def cote_mana(self, cote):
        """Deseneaza cotele puse de mana. -> cate nu mai au de ce sa se lege."""
        return sum(self.cota_mana(m, ("m", i)) is False for i, m in enumerate(cote))

    def texte(self, lista):
        """Textele puse de utilizator."""
        from .desen_tehnic import latime
        for i, m in enumerate(lista):
            if m is None:
                continue
            h, caps = m["h"], []
            for j, t in enumerate(m["t"].split("\n")):
                x, y = m["loc"][0], m["loc"][1] - h * (1 + PAS_TEXT * j)
                if t.strip():
                    self._text(t, (x, y), h, "TEXT")
                    caps.append(((x + h / 2, y + h / 2), (max(x + latime(t, h) - h / 2, x + h / 2), y + h / 2), h * 0.8))
            self._ob(("w", i), *caps)

    def strat(self, cote, texte=()):
        """Cotele si textele puse de mana, singure, intr-un desen alaturat: pe ecran se refac numai ele. -> (documentul, NS(ob, pierdute))."""
        if self.dwg2 is None:
            self.dwg2 = self._document()
        m = self.dwg2.modelspace()
        for e in list(m):
            g = e.dxf.get("geometry") if e.dxftype() == "DIMENSION" else None
            m.delete_entity(e)
            if g and g in self.dwg2.blocks:
                self.dwg2.blocks.delete_block(g, safe=False)
        tine, self.m, self.ob = (self.m, self.ob), m, []
        try:
            n = self.cote_mana(cote)
            self.texte(texte)
            return self.dwg2, NS(ob=self.ob, pierdute=n)
        finally:
            self.m, self.ob = tine


def _varf(a, b, c, d):
    """Varful unghiului dintre dreptele ab si cd si directiile lor, sau (None, ...) daca sunt paralele."""
    u, v = (b - a) / np.hypot(*(b - a)), (d - c) / np.hypot(*(d - c))
    x = u[0] * v[1] - u[1] * v[0]
    if abs(x) < 1e-6:
        return None, u, v
    w = c - a
    return a + u * float(w[0] * v[1] - w[1] * v[0]) / x, u, v
