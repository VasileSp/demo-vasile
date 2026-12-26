# -*- coding: utf-8 -*-
"""Miscarea stantei in fereastra 3D a FreeCAD si simularea completa: banda care avanseaza, deseurile si piesele tinute in
gura activa si caderea lor. Totul e numai in vedere (noduri Coin): piesele din document raman la locul lor."""
import json
import math

from pivy import coin

import stante_banda as sb
import stante_wb as wb

num = sb.num
FAZE = (0.8, 0.9, 0.12, 1.1)          # avans, coborare, jos, ridicare [s] la viteza 1
G = 1600.0                            # caderea, incetinita ca sa se vada [mm/s2]
COL = {"banda": (0.42, 0.62, 0.86), "piesa": (0.20, 0.68, 0.32), "deseu": (0.95, 0.52, 0.15), "ladita": (0.62, 0.66, 0.70)}


class Motion:
    """Ridica partea de sus (si desprinzatorul / aruncatorul stantei combinate) prin translatii puse in fata nodurilor."""

    def __init__(self, grp):
        self.up, self.ds, self.ej, self.nodes, self.strip = (coin.SoTranslation(), coin.SoTranslation(),
                                                             coin.SoTranslation(), [], [])
        for g in grp.OutListRecursive:
            if g.TypeId != "App::DocumentObjectGroup":
                continue
            sus = any(k in (g.Name, g.Label) for k in wb.UPPER_GROUPS)
            if g.Label.startswith("Banda"):
                self.strip += g.Group
            for o in g.Group:
                t = [self.up] if sus else []
                if o.Label.startswith("DESPRINZATOR"):
                    t = [self.ds]
                elif o.Label.startswith("ARUNCATOR"):
                    t = [self.up, self.ej]
                r = getattr(o.ViewObject, "RootNode", None)
                for q in t if r is not None else ():
                    r.insertChild(q, 0)
                    self.nodes.append((r, q))

    def set(self, lift, ds=0.0, ej=0.0):
        self.up.translation, self.ds.translation, self.ej.translation = (0, 0, lift), (0, 0, ds), (0, 0, ej)

    def show_strip(self, on):
        for o in self.strip:
            try:
                if o.ViewObject.Visibility != on:
                    o.ViewObject.Visibility = on
            except Exception:
                pass                                          # obiect sters intre timp

    def close(self):
        for r, t in self.nodes:
            try:
                r.removeChild(t)
            except Exception:
                pass
        self.nodes = []
        self.show_strip(True)


def solid(m, z0, z1, col):
    """Plasa (varfuri, triunghiuri, contururi) extrudata intre z0 si z1 -> nod Coin cu muchii.
    Varfurile sunt [x, y] sau [x, y, dz]: cu dz varful e ridicat (limbi indoite din banda)."""
    n, v = len(m["v"]), [(*q, 0.0)[:3] for q in m["v"]]
    s = coin.SoSeparator()
    c = coin.SoCoordinate3()
    c.point.setValues(0, 2 * n, [(x, y, z0 + d) for x, y, d in v] + [(x, y, z1 + d) for x, y, d in v])
    s.addChild(c)
    h = coin.SoShapeHints()
    h.vertexOrdering, h.shapeType, h.creaseAngle = coin.SoShapeHints.COUNTERCLOCKWISE, coin.SoShapeHints.UNKNOWN_SHAPE_TYPE, 0.0
    s.addChild(h)
    k = coin.SoMaterial()
    k.diffuseColor = col
    k.ambientColor = tuple(q * 0.4 for q in col)
    s.addChild(k)
    ix, ln = [], []
    for a, b, d in m["t"]:
        w = (v[b][0] - v[a][0]) * (v[d][1] - v[a][1]) - (v[b][1] - v[a][1]) * (v[d][0] - v[a][0])
        if w < 0:
            b, d = d, b
        ix += [a + n, b + n, d + n, -1, a, d, b, -1]
    for r in m["r"]:
        ar = sum(v[r[i - 1]][0] * v[r[i]][1] - v[r[i]][0] * v[r[i - 1]][1] for i in range(len(r)))
        q = r if ar > 0 else r[::-1]                      # exteriorul si golurile: peretele se vede din ambele parti
        for a, b in zip(q, q[1:] + q[:1]):
            ix += [a, b, b + n, a + n, -1]
        for o in (0, n):
            ln += [i + o for i in r + r[:1]] + [-1]
    f = coin.SoIndexedFaceSet()
    f.coordIndex.setValues(0, len(ix), ix)
    s.addChild(f)
    e = coin.SoSeparator()
    e.addChild(sb._color((0.15, 0.17, 0.2)))
    lm = coin.SoLightModel()
    lm.model = coin.SoLightModel.BASE_COLOR
    e.addChild(lm)
    L = coin.SoIndexedLineSet()
    L.coordIndex.setValues(0, len(ln), ln)
    e.addChild(L)
    s.addChild(e)
    return s


class Bucata:
    """O piesa / un deseu taiat: t = cat a coborat fata lui de sus sub fata placii active."""

    def __init__(self, op, parent, shape, z):
        self.op, self.t, self.v, self.state = op, None, 0.0, "gura"
        self.x, self.z, self.z0 = 0.0, z, z
        self.tr, self.sep, self.parent = coin.SoTranslation(), coin.SoSeparator(), parent
        self.sep.addChild(self.tr)
        self.sep.addChild(shape)
        parent.addChild(self.sep)

    def place(self):
        self.tr.translation = (self.x, 0, self.z - self.z0)


class Sim:
    """Starea simularii. step(dt) = timpul merge inainte; `cursa`, `r` (inaltimea culisoului), `gura`, `cazute`."""

    def __init__(self, view, motion, path):
        self.d = d = json.load(open(path, encoding="utf-8"))
        self.view, self.motion = view, motion
        self.root = coin.SoSeparator()
        ps = coin.SoPickStyle()
        ps.style = coin.SoPickStyle.UNPICKABLE
        self.root.addChild(ps)
        self.fata, self.s = d["fata"], d["s"]
        self.sus = [o for o in d["ops"] if o["sus"]]                   # stanta combinata: piesa ramane sus
        g = coin.SoSeparator()
        self.trb, self.sw = coin.SoTranslation(), coin.SoSwitch()
        g.addChild(self.trb)
        g.addChild(self.sw)
        for m in d["banda"]:
            self.sw.addChild(solid(m, 0.0, self.s, COL["banda"]))
        self.root.addChild(g)
        self.trc = coin.SoTranslation()
        if d["coada"]:                                                # banda care vine de pe rola
            x0, y0, x1, y1 = d["coada"]
            g = coin.SoSeparator()
            g.addChild(self.trc)
            g.addChild(solid(dict(v=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]], t=[[0, 1, 2], [0, 2, 3]], r=[]),
                             0.0, self.s, COL["banda"]))
            self.root.addChild(g)
        self.podea = -d["Hbi"] - max(110.0, 0.22 * max(d["X"], d["Y"]))
        X, Y = d["X"], d["Y"]
        x1 = X + d["W"] + 60 if self.sus else X
        self.root.addChild(solid(dict(v=[[-X, -Y], [x1, -Y], [x1, Y], [-X, Y]], t=[[0, 1, 2], [0, 2, 3]], r=[[0, 1, 2, 3]]),
                                 self.podea - 3, self.podea, COL["ladita"]))
        self.bucati = coin.SoSeparator()
        self.root.addChild(self.bucati)
        self.forme = {o["id"]: solid(o["m"], 0.0, self.s, COL["piesa" if o["piesa"] else "deseu"]) for o in d["ops"]}
        g = view.getSceneGraph()                                      # inaintea pieselor: altfel placile transparente le acopera
        k = next((i for i in range(g.getNumChildren()) if g.getChild(i).isOfType(coin.SoSeparator.getClassTypeId())),
                 g.getNumChildren())
        g.insertChild(self.root, k)
        motion.show_strip(False)
        self.reset()

    def reset(self):
        self.bucati.removeAllChildren()
        self.cursa, self.tf, self.taiat, self.gata = 1, 0.0, False, False
        self.gura = {o["id"]: [] for o in self.d["ops"]}              # de sus in jos
        self.libere, self.jos = [], {o["id"]: [] for o in self.d["ops"]}
        self.prima = None                                           # cursa la care a cazut prima bucata
        self.step(0.0)

    def close(self):
        try:
            self.view.getSceneGraph().removeChild(self.root)
        except Exception:
            pass
        self.motion.show_strip(True)

    # ---- starea fazei
    def faza(self):
        """-> (faza 0..3, partea parcursa 0..1)."""
        t = self.tf
        for i, q in enumerate(FAZE):
            if t < q or i == 3:
                return i, min(1.0, t / q)
            t -= q

    def step(self, dt):
        """Inainteaza cu dt secunde (in pasi mici, ca nimic sa nu fie sarit)."""
        self.gata = False
        n = max(1, math.ceil(dt / 0.02))
        for _ in range(n):
            self.tf += dt / n
            if self.tf >= sum(FAZE):
                self.tf -= sum(FAZE)
                self.cursa, self.taiat, self.gata = self.cursa + 1, False, True
            self._tick(dt / n)
        self._scene()

    def _tick(self, dt):
        d, s = self.d, self.s
        i, u = self.faza()
        A = d["A"]
        self.r = r = A if i == 0 else A * 0.5 * (1 + math.cos(math.pi * u)) if i == 1 else 0.0 if i == 2 else \
            A * 0.5 * (1 - math.cos(math.pi * u))
        pat = min(s + d["e"], max(0.0, s + d["e"] - r)) if i in (1, 2) else 0.0      # cat a intrat poansonul
        self.pat = pat
        act = [o for o in d["ops"] if o["step"] <= self.cursa]
        if pat > 0 and not self.taiat:
            self.taiat = True
            for o in act:
                self.gura[o["id"]].insert(0, Bucata(o, self.bucati, self.forme[o["id"]], 0.0))
        for o in act:
            q = self.gura[o["id"]]
            if o["sus"]:
                for b in q[:]:                                    # intepenita in matrita de sus, pana o impinge aruncatorul
                    b.z = self.fata + (r if i == 3 else 0.0)
                    if i == 3 and u > 0.8:
                        q.remove(b)
                        b.state, b.v = "zbor", 0.0
                        self.libere.append(b)
                continue
            z = pat - s                                         # fata de sus a deseului nou; cele vechi sunt impinse de el
            for b in q[:]:
                b.t = z if b.t is None else max(b.t, z)
                z = b.t + s
                b.z = self.fata - b.t - s
                if b.t >= d["h"] - 1e-6:                          # a iesit din latimea de taiere: cade
                    q.remove(b)
                    b.state, b.v = "cade", 0.0
                    self.libere.append(b)
                    self.prima = self.prima or self.cursa
        for b in self.libere[:]:
            b.v += G * dt
            z = b.z - b.v * dt
            jos = self.podea + s * len(self.jos[b.op["id"]])
            if b.state == "zbor":                               # impinsa de aer / transportor spre evacuare
                afara = d["X"] + d["W"] / 2 + 25
                if b.x < afara:
                    b.x = min(afara, b.x + (afara + 20) / 0.55 * dt)
                    if z < self.fata + 1 + s:
                        z, b.v = self.fata + 1 + s, 0.0
            if z <= jos:
                z, b.state = jos, "jos"
                self.libere.remove(b)
                self.jos[b.op["id"]].append(b)
            b.z = z

    def _scene(self):
        d, s = self.d, self.s
        i, u = self.faza()
        k = min(self.cursa if self.taiat else self.cursa - 1, len(d["banda"]) - 1)
        dx = dy = 0.0
        if d["blank"]:                                          # presa manuala: rama se scoate, se pune alt semifabricat
            k = 1 if self.taiat else 0
            dx = -(1 - u) * (d["p"] + d["X"]) if i == 0 else 0.0
            dy = -max(0.0, u - 0.8) * 5 * (d["B"] + d["Y"]) if i == 3 else 0.0
        elif not self.taiat:
            f = u if i == 0 else 1.0
            dx = (f - 1) * d["p"] if self.cursa == 1 else f * d["p"]
        self.sw.whichChild = k
        z, ds, ej = self.fata, 0.0, 0.0
        if d["comb"]:
            z = min(self.fata + 1, self.fata - d["e"] + self.r - s)
            ds = z - (self.fata - d["e"] - s)
            ej = -(2 + s) * min(1.0, max(0.0, u - 0.8) * 10) if i == 3 else -(2 + s) * max(0.0, 1 - 4 * u) if i == 0 else 0.0
        self.trb.translation = (dx, dy, z)
        self.trc.translation = (0, 0, z)
        for q in list(self.gura.values()) + [self.libere] + list(self.jos.values()):
            for b in q:
                b.place()
        self.motion.set(self.r, ds, ej)

    # ---- ce se scrie in panou
    def forta(self):
        """Forta din clipa asta [N]: taierea, impingerea prin gura activa si extragerea."""
        d, s, i = self.d, self.s, self.faza()[0]
        act = [o for o in d["ops"] if o["step"] <= self.cursa]
        if i in (1, 2) and self.pat > 0:
            return (sum(o["F"] for o in act) if self.pat < 0.5 * s else 0.0) + self.impingere()
        if i == 3 and self.r < s + d["e"]:
            return d["Fe"] * sum(o["F"] for o in act) / d["F"]
        return 0.0

    def impingere(self):
        return sum(o["F1"] * min(self.d["n"], self.cursa - o["step"] + 1) for o in self.d["ops"] if o["step"] <= self.cursa)

    def text(self):
        d = self.d
        act = [o for o in d["ops"] if o["step"] <= self.cursa]
        F = sum(o["F"] for o in act)
        gura = min(d["n"], max([len(self.gura[o["id"]]) for o in d["ops"] if not o["sus"]] or [0]))
        gata = sum(max(0, self.cursa - o["step"] + (1 if self.taiat else 0)) for o in d["ops"] if o["piesa"])
        jos = sum(len(self.jos[o["id"]]) for o in d["ops"] if o["piesa"])
        t = [f"<b>Cursa {self.cursa}</b>: taie {len(act)} din {len(d['ops'])} operatii, F = {num(F / 1000, 1)} kN"]
        if any(not o["sus"] for o in d["ops"]):
            t.append(f"Impingere prin gura activa: {num(self.impingere() / 1000, 1)} kN")
            t.append(f"In gura activa: {gura} din cel mult {d['n']} bucati pe post, tinute prin frecare" +
                     (f"; prima cade la cursa {min(o['step'] for o in d['ops'] if not o['sus']) + d['n']}"
                      if self.prima is None else ""))
        if self.sus:
            t.append("Piesa ramane in matrita de sus; aruncatorul o scoate sus")
        t.append(f"Piese taiate: {gata}, cazute: {jos}")
        return "<br>".join(t)
