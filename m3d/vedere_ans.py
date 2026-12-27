"""Vederea ansamblului: aceeasi ca a piesei, dar fiecare piesa are locul ei. Forma unei piese se pregateste o singura data; mutarea
schimba numai matricea actorilor, deci este iute oricate gauri are."""
import numpy as np
import pyvista as pv
import vtk

from . import solid
from .asamblare import mutat
from .vedere import C_CORP, C_CORP_SEL, C_MUCHIE, Vedere

MARGINE = 12                                      # pixeli in jurul piesei in care se mai cauta elementele ei


def _matrice(T):
    m = vtk.vtkMatrix4x4()
    m.DeepCopy(np.asarray(T, float).ravel().tolist())
    return m


def _cautare(m):
    """Triunghiurile puse pe zone: fata de sub cursor se gaseste fara sa fie incercate toate."""
    c = vtk.vtkStaticCellLocator()
    c.SetDataSet(m)
    c.BuildLocator()
    return c


OGLINDA = np.diag([-1.0, 1.0, 1.0, 1.0])


def _intors(m):
    """Suprafata oglindita (X schimbat), pentru piesele in oglinda: matricea actorului ramane o miscare obisnuita. Cu una oglindita,
    lumina ar cadea pe dos, iar cautarea fetei de sub cursor nu ar gasi nimic."""
    t, q = vtk.vtkTransform(), vtk.vtkTransformPolyDataFilter()
    t.SetMatrix(OGLINDA.ravel().tolist())
    q.SetTransform(t)
    q.SetInputData(m)
    q.Update()
    f = vtk.vtkReverseSense()
    f.SetInputData(q.GetOutput())
    f.ReverseCellsOn()
    f.ReverseNormalsOff()
    f.Update()
    return f.GetOutput()


class VedereAns(Vedere):
    """corpuri: {(instanta, nr. corpului): dict(actori, forma, plasa, fete... in coordonatele piesei, T)}"""

    def __init__(self, parinte=None):
        super().__init__(parinte)
        self.piese, self._mutate = {}, {}         # instanta -> Piesa; instanta -> (T, elementele la locul lor)
        self._ogl = {}                            # instanta -> este in oglinda

    def pune_piesa(self, i, piesa, T):
        ogl = float(np.linalg.det(np.asarray(T)[:3, :3])) < 0
        if self.piese.get(i) is not piesa or self._ogl[i] != ogl:
            self.scoate_piesa(i)
            self.piese[i], self._ogl[i] = piesa, ogl
            if not hasattr(piesa, "plase"):       # formele pregatite, comune tuturor pieselor de acelasi fel
                piesa.plase = [(*self._mesh(c["forma"]), solid.fete(c["forma"])) for c in piesa.corpuri]
                piesa.cautare = [_cautare(q[0]) for q in piesa.plase]
                piesa.intoarse = None
            if ogl and piesa.intoarse is None:
                piesa.intoarse = [_intors(q[0]) for q in piesa.plase]
                piesa.cautare += [_cautare(m) for m in piesa.intoarse]
            cautare = piesa.cautare[len(piesa.corpuri):] if ogl else piesa.cautare
            for n, (c, (m, e, vt, F, fete), loc) in enumerate(zip(piesa.corpuri, piesa.plase, cautare)):
                m = piesa.intoarse[n] if ogl else m
                a = self._actor(m, piesa.culoare(c) or C_CORP, lumina=True)
                self.corpuri[i, n] = dict(actori=[a, self._actor(e, C_MUCHIE, gros=1.4)], corp=c, forma=c["forma"],
                                          plasa=vt, tri_fata=F, fete=fete, T=None)
                self._picker.AddPickList(a)
                self._picker.AddLocator(loc)
        self.aseaza({i: T})

    def scoate_piesa(self, i):
        p = self.piese.pop(i, None)
        self._mutate.pop(i, None)
        if p and p not in self.piese.values():
            for c in p.cautare:
                self._picker.RemoveLocator(c)
        for k in [k for k in self.corpuri if k[0] == i]:
            self.scoate_corp(k)

    def aseaza(self, T):
        """Muta piesele: {instanta: matricea}."""
        for (i, _n), c in self.corpuri.items():
            if i in T and c["T"] is not T[i]:
                c["T"] = T[i]
                f, *muchii = c["actori"]
                f.SetUserMatrix(_matrice(T[i] @ OGLINDA if self._ogl[i] else T[i]))
                for a in muchii:
                    a.SetUserMatrix(_matrice(T[i]))

    def alege_piesa(self, i=None):
        for k, c in self.corpuri.items():
            p = c["actori"][1].GetProperty()
            p.SetColor(pv.Color(C_CORP_SEL if k[0] == i else C_MUCHIE).float_rgb)
            p.SetLineWidth((3.2 if k[0] == i else 1.4) * self.devicePixelRatioF())

    def _evid_fata(self, lista, fata, culoare, opac):
        super()._evid_fata(lista, fata, culoare, opac)
        if fata and fata[0] in self.corpuri:
            for a in lista:
                a.SetUserMatrix(_matrice(self.corpuri[fata[0]]["T"]))

    def _evid_el(self, lista, el, culoare):
        if el["tip"] != "fata":
            super()._evid_el(lista, el, culoare)
            return
        i = el["fata"][0]                         # toate fetele de pe suprafata aceea a piesei
        for k, c in self.corpuri.items():
            R, t = c["T"][:3, :3], c["T"][:3, 3]
            for n, f in enumerate(c["fete"]):
                if k[0] == i and f and R @ f[1] @ el["d"] > 1 - 1e-9 and abs((R @ f[0] + t - el["p"]) @ el["d"]) < 1e-3:
                    parte = []
                    self._evid_fata(parte, (k, n), culoare, 0.5)
                    lista += parte

    # ---- alegerea
    def _in_cadru(self, x, y, i):
        """Cursorul este in dreptunghiul de pe ecran al piesei?"""
        P = np.array([a.GetBounds() for (k, _n), c in self.corpuri.items() if k == i for a in c["actori"][:1]])
        a, b = P[:, [0, 2, 4]].min(axis=0), P[:, [1, 3, 5]].max(axis=0)
        Q = self._pixeli(np.array([[u, v, w] for u in (a[0], b[0]) for v in (a[1], b[1]) for w in (a[2], b[2])]))
        m = MARGINE * self.devicePixelRatioF()
        return bool((Q.min(axis=0) - m <= (x, y)).all() and (Q.max(axis=0) + m >= (x, y)).all())

    def element_piesa(self, x, y, tipuri, fara=()):
        """Elementul de sub cursor -> (instanta, elementul la locul lui, cu "fata" = cheia pentru evidentiere) sau None.
        fara = piesele de pe care nu se alege acum."""
        el = {}
        if tipuri - {"fata", "axa"}:
            for i, p in self.piese.items():
                if i in fara or not self._in_cadru(x, y, i):
                    continue
                T = next(c["T"] for k, c in self.corpuri.items() if k[0] == i)
                if self._mutate.get(i, (None,))[0] is not T:
                    self._mutate[i] = T, [dict(mutat(e, T), fata=(i, None)) for e in p.elemente]
                el[i] = self._mutate[i][1]
        e = self.element_la(x, y, tipuri, el) if el else None
        if e:
            return e["fata"][0], e
        f = self.fata_la(x, y) if tipuri & {"fata", "axa"} else None
        if not f or f[0][0] in fara:
            return None
        i, c, doc = f[0][0], self.corpuri[f[0]], self.piese[f[0][0]].doc
        T, fp = c["T"], c["fete"][f[1]]
        q = T[:3, :3].T @ (f[2] - T[:3, 3])
        if fp is None:
            e = doc.axa_la(c["corp"], q) if "axa" in tipuri else None
        else:
            ref = doc.refera(c["corp"], q - fp[1] * float((q - fp[0]) @ fp[1]), fp[1]) if "fata" in tipuri else None
            e = doc.element(ref, c["corp"]["st"]) if ref else None
        return (i, dict(mutat(e, T), fata=(i, f[1] if fp else None), clic=f[2])) if e else None
