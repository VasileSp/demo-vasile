"""Vederea 3D (VTK in Qt): desenele 2D, corpurile, evidentierea si alegerea cu mouse-ul.

Desenele se vad mereu: liniile normale sunt in stratul de baza, iar o copie mai stearsa, in stratul de deasupra, se
vede prin corpuri. Mouse: clic = alege, stanga tras = roteste, mijloc / dreapta tras = muta, rotita = marire la cursor.
"""
import os

os.environ.setdefault("QT_API", "pyside6")
import numpy as np
import pyvista as pv
import shapely
import vtk
from PySide6 import QtCore
from pyvistaqt import QtInteractor
from vtkmodules.util.numpy_support import vtk_to_numpy

from . import solid

vtk.vtkMapper.SetResolveCoincidentTopologyToPolygonOffset()

FUNDAL, FUNDAL_SUS = "#eef2f6", "#cfdae6"
C_LINIE, C_AUX, C_DESCHIS = "#12406e", "#a06a2c", "#8a939c"
C_CORP, C_CORP_SEL, C_MUCHIE = "#b9c4cf", "#1c7ed6", "#26313c"
C_SUB, C_SEL, C_PREV = "#2f9e44", "#e8590c", "#f7a34b"
C_PUNCT, C_AXE = "#9c36b5", "#c2255c"
C_COTA, C_PLAN = "#0b7285", "#3b8ea5"
PRAG_PX = 7                                       # cat de aproape de o linie trebuie sa fie clicul [pixeli]


def linii(parti):
    """Lista de linii frante (N x 3) -> PolyData."""
    parti = [np.asarray(p, float) for p in parti if len(p) > 1]
    if not parti:
        return None
    cel, k = [], 0
    for p in parti:
        cel.append(np.concatenate([[len(p)], np.arange(k, k + len(p))]))
        k += len(p)
    m = pv.PolyData()
    m.points = np.vstack(parti)
    m.lines = np.concatenate(cel)
    return m


def _semn(fel):
    """Semnul unui punct important, in unitati de marime -1 ... 1: linii frante."""
    if fel == "centru":                           # cerc cu cruce
        u = np.linspace(0, 2 * np.pi, 17)
        return [np.column_stack([np.cos(u), np.sin(u)]), np.array([(-1.6, 0), (1.6, 0)]), np.array([(0, -1.6), (0, 1.6)])]
    if fel == "mijloc":
        return [np.array([(-1, -0.8), (1, -0.8), (0, 1), (-1, -0.8)])]
    return [np.array([(-0.85, -0.85), (0.85, -0.85), (0.85, 0.85), (-0.85, 0.85), (-0.85, -0.85)])]


def linie_punct(a, b, pas):
    """Linia de axa de la a la b: liniute lungi si puncte."""
    L = float(np.linalg.norm(b - a))
    n = max(int(round(L / pas)), 1)
    s = L / n
    u = (b - a) / L
    return [np.array([a + u * (s * (i + f)), a + u * (s * (i + g))]) for i in range(n)
            for f, g in ((0.0, 0.35), (0.46, 0.54), (0.65, 1.0))]


def suprafata(profil, plan):
    """Interiorul profilului (fara goluri), pentru evidentiere."""
    if not profil.valid:
        return None
    tri = shapely.constrained_delaunay_triangles(profil.poligon)
    P = [np.asarray(t.exterior.coords)[:3, :2] for t in getattr(tri, "geoms", [])]
    if not P:
        return None
    n = len(P)
    f = np.column_stack([np.full(n, 3), np.arange(3 * n).reshape(n, 3)]).ravel()
    return pv.PolyData(plan.p3(np.vstack(P)), f)


class _Stil(vtk.vtkInteractorStyleTrackballCamera):
    def __init__(self, vedere):
        super().__init__()
        self.v, self.jos, self.tras, self.prins = vedere, None, False, False
        for ev, f in (("LeftButtonPressEvent", self._st), ("LeftButtonReleaseEvent", self._st_sus),
                      ("RightButtonPressEvent", self._dr), ("RightButtonReleaseEvent", self._dr_sus),
                      ("MouseMoveEvent", self._misca), ("LeaveEvent", self._pleaca),
                      ("MouseWheelForwardEvent", lambda *_: vedere.mareste(1 / 1.2)),
                      ("MouseWheelBackwardEvent", lambda *_: vedere.mareste(1.2)), ("CharEvent", lambda *_: None),
                      ("KeyPressEvent", lambda *_: None)):
            self.AddObserver(ev, f)

    def _poz(self):
        return self.GetInteractor().GetEventPosition()

    def _st(self, *_):
        self.jos, self.tras = self._poz(), False
        if self.v.prinde and self.v.prinde(*self.jos):           # trage o piesa din ansamblu, nu roteste vederea
            self.prins = True
            return
        self.OnLeftButtonDown()

    def _st_sus(self, *_):
        if self.prins:
            self.prins, self.jos = False, None
            self.v.lasat.emit()
            return
        self.OnLeftButtonUp()
        if self.jos and not self.tras:
            self.v.clic.emit(*self._poz())
        self.jos = None

    def _dr(self, *_):
        self.OnMiddleButtonDown()

    def _dr_sus(self, *_):
        self.OnMiddleButtonUp()

    def _misca(self, *_):
        x, y = self._poz()
        if self.prins:
            self.v.tras.emit(x, y)
            return
        if self.jos and not self.tras:
            if max(abs(x - self.jos[0]), abs(y - self.jos[1])) <= 4:
                return                            # tremuratul mainii la clic nu roteste piesa
            self.tras = True
        if self.GetState() == 0:
            self.v.peste.emit(x, y)
        self.OnMouseMove()

    def _pleaca(self, *_):
        self.v.peste.emit(-1, -1)


class Vedere(QtInteractor):
    clic = QtCore.Signal(int, int)                # coordonate VTK (pixeli fizici, y in sus)
    peste = QtCore.Signal(int, int)
    tras, lasat = QtCore.Signal(int, int), QtCore.Signal()       # numai dupa ce `prinde` a raspuns True
    prinde = None                                 # functie (x, y) -> clicul prinde o piesa?

    def __init__(self, parinte=None):
        super().__init__(parinte, multi_samples=8, auto_update=False)
        self.setAcceptDrops(False)                # fisierele trase in fereastra le primeste fereastra principala
        self.set_background(FUNDAL, top=FUNDAL_SUS)
        self.enable_parallel_projection()
        self.sus = vtk.vtkRenderer()              # stratul de deasupra: evidentieri + desenele vazute prin corpuri
        self.sus.SetLayer(1)
        self.sus.InteractiveOff()
        self.sus.SetActiveCamera(self.renderer.GetActiveCamera())
        rw = self.render_window
        rw.SetNumberOfLayers(max(2, rw.GetNumberOfLayers()))
        rw.AddRenderer(self.sus)
        self.stil = _Stil(self)
        self.iren.style = self.stil               # prin pyvista: altfel, la dublu-clic, isi pune la loc stilul ei
        self.add_axes(xlabel="X", ylabel="Y", zlabel="Z", line_width=3)
        self.schite, self.corpuri = {}, {}        # id -> dict(...)
        self._ev, self._sub, self._prev, self._org, self._baza, self._el = [], [], [], [], [], []
        self._cheie_sub = None
        self._facute = []                         # ultimele corpuri pregatite: [(forma, plasa si fetele ei)]
        self.axe, self._semne, self._loc_semne, self._cheie_p, self._ales_axa = {}, [], [], None, []
        self._text = self._scrie(C_SUB)           # numele punctului de sub cursor
        self._text.SetVisibility(False)
        self.cote, self._cota_p, self.planuri = {}, [], {}
        self.renderer.AddObserver("StartEvent", lambda *_: (self._aseaza_semne(), self._aseaza_cote()))
        self._picker = vtk.vtkCellPicker()
        self._picker.SetTolerance(0.0005)
        self._picker.PickFromListOn()
        self._origine(50.0)
        self.priveste("sus")

    # -------------------------------------------------- actori
    def _actor(self, m, culoare, ren=None, gros=1.5, opac=1.0, lumina=False):
        mp = vtk.vtkPolyDataMapper()
        mp.SetInputData(m)
        mp.ScalarVisibilityOff()
        a = vtk.vtkActor()
        a.SetMapper(mp)
        p = a.GetProperty()
        p.SetColor(pv.Color(culoare).float_rgb)
        p.SetLineWidth(gros * self.devicePixelRatioF())
        p.SetOpacity(opac)
        if lumina:
            p.SetInterpolationToPhong()
            p.SetAmbient(0.42)
            p.SetDiffuse(0.66)
            p.SetSpecular(0.15)
            p.SetSpecularPower(20)
        else:
            p.LightingOff()
        (ren or self.renderer).AddActor(a)
        return a

    def _scrie(self, culoare, text="", centrat=False):
        """Un text pe ecran, cu chenar; locul lui se pune in pixeli."""
        t = vtk.vtkTextActor()
        t.GetPositionCoordinate().SetCoordinateSystemToDisplay()
        t.SetInput(text)
        p = t.GetTextProperty()
        p.SetFontSize(round(13 * self.devicePixelRatioF()))
        p.SetFontFamilyToArial()
        p.SetColor(pv.Color("#10202f").float_rgb)
        p.SetBackgroundColor(1, 1, 1)
        p.SetBackgroundOpacity(0.9)
        p.SetFrame(True)
        p.SetFrameColor(pv.Color(culoare).float_rgb)
        if centrat:
            p.SetJustificationToCentered()
            p.SetVerticalJustificationToCentered()
        self.sus.AddViewProp(t)
        return t

    def _scoate(self, lista):
        for a in lista:
            self.renderer.RemoveActor(a)
            self.sus.RemoveActor(a)
        lista.clear()

    def _origine(self, L):
        self._scoate(self._org)
        for v, c in (((L, 0, 0), "#d6453d"), ((0, L, 0), "#2f9e44"), ((0, 0, L), "#2b6cd4")):
            a = self._actor(linii([np.array([(0, 0, 0), v])]), c, gros=1.2)
            a.UseBoundsOff()
            self._org.append(a)

    # -------------------------------------------------- continut
    def pune_schita(self, oid, schita, plan):
        self.scoate_schita(oid)
        norm, aux, desch, seg, idx, ax = [], [], [], [], [], []
        for i, (e, P) in enumerate(zip(schita.elemente, schita.puncte)):
            if i in schita.sterse:
                continue
            Q = plan.p3(P)
            (aux if e.get("aux") else norm if i in schita.in_profile else desch).append(Q)
            seg.append(np.hstack([Q[:-1], Q[1:]]))
            idx.append(np.full(len(Q) - 1, schita.copii.get(i, i)))
            ax.append(np.full(len(Q) - 1, bool(e.get("aux"))))
        act = []
        for parti, c, g in ((norm, C_LINIE, 1.8), (desch, C_DESCHIS, 1.8), (aux, C_AUX, 1.0)):
            m = linii(parti)
            if m is not None:
                act.append(self._actor(m, c, gros=g))
                act.append(self._actor(m, c, self.sus, gros=g, opac=0.45 if c != C_AUX else 0.2))
        self.schite[oid] = dict(actori=act, schita=schita, plan=plan, seg=np.vstack(seg) if seg else np.zeros((0, 6)),
                                idx=np.concatenate(idx) if idx else np.zeros(0, int),
                                aux=np.concatenate(ax) if ax else np.zeros(0, bool))
        lim = self.limite()
        if lim is not None:
            self._origine(max(0.12 * float(np.linalg.norm(lim[1] - lim[0])), 5.0))

    def scoate_schita(self, oid):
        s = self.schite.pop(oid, None)
        if s:
            self._scoate(s["actori"])

    @staticmethod
    def _mesh(forma):
        """-> (suprafata cu normale, muchiile, plasa bruta, fata fiecarui triunghi)."""
        V, T, M, F = solid.plasa(forma, solid.diagonala(forma))
        m = pv.PolyData(V, np.column_stack([np.full(len(T), 3), T]).ravel())
        n = vtk.vtkPolyDataNormals()              # punctele nu sunt comune intre fete: muchiile raman vii
        n.SetInputData(m)
        n.SplittingOff()
        n.ConsistencyOff()
        n.Update()
        return n.GetOutput(), linii(M), (V, T), F

    def _pregatit(self, forma):
        """`_mesh` si fetele; un corp numai mutat fata de unul dintre ultimele nu se mai imparte inca o data in triunghiuri."""
        for a, d in self._facute:
            M = solid.fata_de(a, forma)
            if M is not None:
                break
        else:
            d = (*self._mesh(forma), solid.fete(forma))
            self._facute = [(forma, d), *self._facute[:7]]
            return d
        if np.array_equal(M, np.eye(4)):
            return d
        t, R, p = vtk.vtkTransform(), M[:3, :3], M[:3, 3]
        t.SetMatrix(M.ravel().tolist())
        out = []
        for m in d[:2]:
            f = vtk.vtkTransformPolyDataFilter()
            f.SetTransform(t)
            f.SetInputData(m)
            f.Update()
            out.append(f.GetOutput())
        V, T = d[2]
        return (*out, (V @ R.T + p, T), d[3], [f and (R @ f[0] + p, R @ f[1]) for f in d[4]])

    def pune_corp(self, oid, corp, culoare=None):
        """corp = {"id", "forma", "membri"} din Document.evalueaza."""
        self.scoate_corp(oid)
        m, e, vt, F, fete = self._pregatit(corp["forma"])
        a = self._actor(m, culoare or C_CORP, lumina=True)
        self.corpuri[oid] = dict(actori=[a, self._actor(e, C_MUCHIE, gros=1.4)], corp=corp, forma=corp["forma"],
                                 plasa=vt, tri_fata=F, fete=fete)
        self._picker.AddPickList(a)

    def scoate_corp(self, oid):
        c = self.corpuri.pop(oid, None)
        if c:
            self._picker.DeletePickList(c["actori"][0])
            self._scoate(c["actori"])

    def coloreaza(self, oid, culoare=None):
        self.corpuri[oid]["actori"][0].GetProperty().SetColor(pv.Color(culoare or C_CORP).float_rgb)

    def alege_corp(self, oid):
        """Corpul ales are muchiile groase, albastre; culoarea lui ramane cea adevarata."""
        for k, c in self.corpuri.items():
            p = c["actori"][1].GetProperty()
            p.SetColor(pv.Color(C_CORP_SEL if k == oid else C_MUCHIE).float_rgb)
            p.SetLineWidth((3.2 if k == oid else 1.4) * self.devicePixelRatioF())

    def ctrl(self):
        """Tasta Ctrl era apasata la ultimul eveniment de mouse?"""
        return bool(self.iren.interactor.GetControlKey())

    def _evid(self, lista, sid, profil, culoare, gros, opac):
        if profil is None or sid not in self.schite:
            return
        plan = self.schite[sid]["plan"]
        f = suprafata(profil, plan)
        if f is not None:
            lista.append(self._actor(f, culoare, self.sus, opac=opac))
        lista.append(self._actor(linii([plan.p3(profil.pts)]), culoare, self.sus, gros=gros))

    def evidentiaza(self, forme=()):
        """Profilele alese: [(sid, profil)]."""
        self._scoate(self._ev)
        for sid, profil in forme:
            self._evid(self._ev, sid, profil, C_SEL, 3.5, 0.18)

    def sub_cursor(self, sid=None, profil=None):
        k = (sid, profil.cheie) if profil else None
        if k == self._cheie_sub:
            return
        self._cheie_sub = k
        self._scoate(self._sub)
        self._evid(self._sub, sid, profil, C_SUB, 3.0, 0.12)
        self.render()

    def _evid_fata(self, lista, fata, culoare, opac):
        """Evidentiaza o fata: (corpul, indicele fetei) sau None."""
        self._scoate(lista)
        if fata is None or fata[0] not in self.corpuri:
            return
        c = self.corpuri[fata[0]]
        V, T = c["plasa"]
        t = T[c["tri_fata"] == fata[1]]
        m = pv.PolyData(V, np.column_stack([np.full(len(t), 3), t]).ravel())
        lista.append(self._actor(m, culoare, self.sus, opac=opac))

    def sub_fata(self, fata=None):
        """Suprafata de sub cursor, cand se alege baza."""
        k = ("fata", fata) if fata else None
        if k != self._cheie_sub:
            self._cheie_sub = k
            self._evid_fata(self._sub, fata, C_SUB, 0.45)
            self.render()

    def baza(self, fata=None):
        """Suprafata aleasa ca baza."""
        self._evid_fata(self._baza, fata, C_CORP_SEL, 0.35)

    # ---- elementele de montaj (cercuri, muchii, varfuri, axe, suprafete)
    def _evid_el(self, lista, el, culoare):
        ren, px = self.sus, self._pas_pixel()
        if el["tip"] == "fata":
            for k, c in self.corpuri.items():
                for i, f in enumerate(c["fete"]):
                    if f and f[1] @ el["d"] > 1 - 1e-9 and abs((f[0] - el["p"]) @ el["d"]) < 1e-3 and \
                            el["ref"]["op"] in c["corp"]["membri"] and el.get("fata", i) == i:
                        parte = []
                        self._evid_fata(parte, (k, i), culoare, 0.5)
                        lista += parte
            return
        if el["linie"] is not None:
            lista.append(self._actor(linii([el["linie"]]), culoare, ren, gros=5.0))
        if el["tip"] == "cerc":                   # centrul: o cruce, plus axa
            u = np.cross(el["d"], (1, 0, 0) if abs(el["d"][0]) < 0.9 else (0, 1, 0))
            u /= np.linalg.norm(u)
            v, p, L = np.cross(el["d"], u), el["p"], 9 * px
            lista.append(self._actor(linii([[p - u * L, p + u * L], [p - v * L, p + v * L],
                                            [p - el["d"] * 3 * L, p + el["d"] * 3 * L]]), culoare, ren, gros=2.0))
        elif el["tip"] == "punct":
            a = self._actor(pv.PolyData(el["p"][None, :]), culoare, ren)
            a.GetProperty().SetPointSize(13 * self.devicePixelRatioF())
            a.GetProperty().RenderPointsAsSpheresOn()
            lista.append(a)

    def sub_element(self, el=None):
        """Elementul de sub cursor, cand se alege pentru montaj."""
        k = ("el", tuple(el["ref"].values()), el.get("fata")) if el else None
        if k != self._cheie_sub:
            self._scoate(self._sub)
            self._cheie_sub = k
            if el:
                self._evid_el(self._sub, el, C_SUB)
            self.render()

    def arata_elemente(self, perechi=()):
        """Elementele alese: [(element, culoare)]."""
        self._scoate(self._el)
        for el, c in perechi:
            self._evid_el(self._el, el, c)

    # ---- punctele importante si axele
    def arata_puncte(self, puncte=(), ales=None):
        """Semnele punctelor date (centru, mijloc, capat); `ales` = cel de sub cursor, mare si cu numele lui.
        Semnele au aceeasi marime pe ecran la orice marire. -> True daca s-a schimbat ceva."""
        k = (tuple(id(p) for p in puncte), ales and id(ales))
        if k == self._cheie_p:
            return False
        self._cheie_p, self._tine_p = k, (puncte, ales)       # tinute in viata: id-urile raman unice
        self._scoate(self._semne)
        self._loc_semne = []
        for lista, cul, mar, gros in ((puncte, C_PUNCT, 4.5, 1.6), ([ales] if ales else [], C_SUB, 7.0, 3.0)):
            for fel in ("centru", "mijloc", "capat"):
                P = np.array([p["p"] for p in lista if p["fel"] == fel])
                if not len(P):
                    continue
                S = _semn(fel)
                m = linii([np.zeros((len(s), 3)) for _p in P for s in S])
                a = self._actor(m, cul, self.sus, gros=gros)
                a.UseBoundsOff()
                self._semne.append(a)
                S = np.vstack(S)
                self._loc_semne.append((m, np.repeat(P, len(S), axis=0), np.tile(S * mar, (len(P), 1))))
        self._text.SetVisibility(ales is not None)
        if ales:
            self._text.SetInput(f" {ales['text']} ")
        return True

    def _aseaza_semne(self):
        """Inainte de fiecare desenare: semnele stau in planul ecranului, la marimea lor in pixeli."""
        if not self._loc_semne:
            return
        cam, px = self.renderer.GetActiveCamera(), self._pas_pixel()
        n, up = np.array(cam.GetDirectionOfProjection()), np.array(cam.GetViewUp())
        dr = np.cross(n, up)
        dr /= np.linalg.norm(dr)
        up = np.cross(dr, n)
        for m, P, S in self._loc_semne:
            m.points = P + (S[:, :1] * dr + S[:, 1:] * up) * px
        ales = self._cheie_p and self._tine_p[1]
        if ales:
            x, y = self._pixeli(ales["p"][None, :])[0]
            r, L = self.devicePixelRatioF(), self.render_window.GetSize()[0]
            self._text.SetPosition(min(x + 14 * r, L - 8.5 * r * len(ales["text"])), y + 14 * r)

    def punct_la(self, x, y, puncte, prag=10):
        """Punctul important de sub cursor sau None. Dintre cele suprapuse pe ecran, cel mai apropiat de privitor."""
        if not puncte:
            return None
        P = np.array([p["p"] for p in puncte])
        r = self.devicePixelRatioF()
        d = np.hypot(*(self._pixeli(P) - np.array([x, y], float)).T) / r
        ad = P @ np.array(self.renderer.GetActiveCamera().GetDirectionOfProjection())
        bune = np.flatnonzero(d < prag)
        return puncte[min(bune, key=lambda k: (round(d[k] / 3), ad[k]))] if len(bune) else None

    def capete_axe(self, p, plan):
        """Cele doua axe prin p, cat sa treaca de tot ce se vede: [(inceput, sfarsit), ...]."""
        lim = self.limite()
        a, b = lim if lim is not None else (p - 50.0, p + 50.0)
        a, b = np.minimum(a, p), np.maximum(b, p)
        m = max(0.06 * float(np.linalg.norm(b - a)), 5.0)
        out = []
        for u in (plan.x, plan.y):
            out.append((p + u * float((a - p) @ u - m), p + u * float((b - p) @ u + m)))
        return out

    def pune_axe(self, axe):
        """Toate axele vizibile: {id: (punctul, planul)}."""
        for x in self.axe.values():
            self._scoate(x["actori"])
        self.axe = {}
        for k, (p, plan) in axe.items():
            c = self.capete_axe(p, plan)
            pas = max(float(np.linalg.norm(b - a)) for a, b in c) / 18
            m = linii([s for a, b in c for s in linie_punct(a, b, pas)])
            self.axe[k] = dict(actori=[self._actor(m, C_AXE, self.sus, gros=1.5)], capete=c, p=p, plan=plan)
            self.axe[k]["actori"][0].UseBoundsOff()

    def linie_axa(self, x, y):
        """Axa de sub cursor -> (id, 0 = paralela cu prima axa a planului | 1) sau None."""
        best, q = (PRAG_PX * self.devicePixelRatioF(), None), np.array([x, y], float)
        for k, ax in self.axe.items():
            for i, c in enumerate(ax["capete"]):
                a, b = self._pixeli(np.array(c))
                d = b - a
                t = min(max(float((q - a) @ d) / max(float(d @ d), 1e-12), 0.0), 1.0)
                e = float(np.hypot(*(a + d * t - q)))
                if e < best[0]:
                    best = (e, (k, i))
        return best[1]

    def alege_axe(self, capete=()):
        """Axele de simetrie alese pentru copiere, ingrosate."""
        self._scoate(self._ales_axa)
        if len(capete):
            self._ales_axa.append(self._actor(linii([np.array(c) for c in capete]), C_SEL, self.sus, gros=2.6))
            self._ales_axa[0].UseBoundsOff()

    # ---- cotele si planurile
    def _cota(self, g, culoare):
        """Actorii unei cote; sagetile si textul au marime fixa pe ecran (`_aseaza_cote`)."""
        m = linii([np.array(x) for x in g["ajut"]] + [g["linie"]])
        s = pv.PolyData(np.zeros((6, 3)), np.array([3, 0, 1, 2, 3, 3, 4, 5]))
        act = [self._actor(m, culoare, gros=1.6), self._actor(m, culoare, self.sus, gros=1.6), self._actor(s, culoare, self.sus),
               self._scrie(culoare, f" {g['text']} ", True)]
        act[2].UseBoundsOff()
        return dict(actori=act, g=g, sageti=s)

    def pune_cote(self, cote):
        """Toate cotele vizibile: {id: geometria din cote.py}."""
        for c in self.cote.values():
            self._scoate(c["actori"])
        self.cote = {k: self._cota(g, C_COTA) for k, g in cote.items()}

    def cota_proba(self, g=None):
        """Cota in lucru."""
        for c in self._cota_p:
            self._scoate(c["actori"])
        self._cota_p = [self._cota(g, C_SEL)] if g else []

    def alege_cota(self, oid=None):
        for k, c in self.cote.items():
            for a in c["actori"][:3]:
                a.GetProperty().SetColor(pv.Color(C_SEL if k == oid else C_COTA).float_rgb)
            c["actori"][3].GetTextProperty().SetFrameColor(pv.Color(C_SEL if k == oid else C_COTA).float_rgb)

    def _aseaza_cote(self):
        """Inainte de fiecare desenare: sagetile si textele cotelor, numele planurilor."""
        for p in self.planuri.values():
            x, y = self._pixeli(p["colt"][None, :])[0]
            p["actori"][-1].SetPosition(x, y)
        toate = [*self.cote.values(), *self._cota_p]
        if not toate:
            return
        px, r = self._pas_pixel(), self.devicePixelRatioF()
        n = np.array(self.renderer.GetActiveCamera().GetDirectionOfProjection())
        for c in toate:
            g = c["g"]
            L = self._pixeli(g["linie"]) / r
            lung = float(np.hypot(*np.diff(L, axis=0).T).sum())
            lat = 8 * len(g["text"]) + 14        # latimea textului, aproximativ [pixeli]
            afara = lung < lat + 26              # nu incap intre sageti: sagetile vin din afara
            P = np.zeros((6, 3))
            for k, (v, d) in enumerate(g["sageti"]):
                s = np.cross(n, d)
                if np.linalg.norm(s) < 1e-6:
                    P[3 * k:3 * k + 3] = v
                    continue
                s = s / np.linalg.norm(s) * 3.6 * px
                b = v + d * (11 * px if afara else -11 * px)
                P[3 * k:3 * k + 3] = v, b + s, b - s
            c["sageti"].points = P
            q = self._pixeli(g["mij"][None, :])[0]
            if afara:                            # textul, langa a doua sageata
                q = self._pixeli((g["sageti"][1][0] + g["sageti"][1][1] * px)[None, :])[0]
                d = q - self._pixeli(g["sageti"][1][0][None, :])[0]
                d = d / (np.hypot(*d) or 1.0)
                q = q + d * r * (16 + (lat / 2 if abs(d[0]) > 0.4 else 10))
            c["actori"][3].SetPosition(*q)

    def cota_la(self, x, y):
        """Cota de sub cursor (linia sau textul ei) -> id sau None."""
        q, r = np.array([x, y], float), self.devicePixelRatioF()
        for k, c in self.cote.items():
            t = np.array(c["actori"][3].GetPosition())
            if abs(q[0] - t[0]) < (4 * len(c["g"]["text"]) + 6) * r and abs(q[1] - t[1]) < 9 * r:
                return k
            P = self._pixeli(c["g"]["linie"])
            a, d = P[:-1], np.diff(P, axis=0)
            f = np.clip(((q - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
            if np.hypot(*(a + d * f[:, None] - q).T).min() < 5 * r:
                return k
        return None

    def pune_planuri(self, planuri):
        """{id: (Plan, este cel de lucru?)}: dreptunghiuri vazute prin corpuri, cat sa treaca de piesa."""
        for p in self.planuri.values():
            self._scoate(p["actori"])
        self.planuri = {}
        if not planuri:
            return
        lim = self.limite()
        a, b = lim if lim is not None else (np.array([-50.0, -50, 0]), np.array([50.0, 50, 0]))
        C = np.array([[x, y, z] for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])])
        m = max(0.08 * float(np.linalg.norm(b - a)), 5.0)
        for k, (pl, lucru) in planuri.items():
            Q = np.array([pl.p2(q) for q in C])
            (x0, y0), (x1, y1) = Q.min(axis=0) - m, Q.max(axis=0) + m
            P = pl.p3([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
            cul = C_SEL if lucru else C_PLAN
            act = [self._actor(pv.PolyData(P, np.array([4, 0, 1, 2, 3])), cul, self.sus, opac=0.09 if lucru else 0.05),
                   self._actor(linii([np.vstack([P, P[:1]])]), cul, self.sus, gros=1.8 if lucru else 1.0),
                   self._scrie(cul, f" {pl.nume} ")]
            for x in act[:2]:
                x.UseBoundsOff()
            self.planuri[k] = dict(actori=act, colt=P[0], plan=pl)

    def _pas_pixel(self):
        """Marimea unui pixel, in mm."""
        return 2 * self.renderer.GetActiveCamera().GetParallelScale() / max(self.render_window.GetSize()[1], 1) \
            * self.devicePixelRatioF()

    def contur(self, P, culoare):
        """O singura linie franta, evidentiata (muchia din care porneste un gol)."""
        self.contururi([P], culoare)

    def contururi(self, parti=(), culoare=C_PREV):
        """Linii evidentiate: copiile unei forme, formele de sters."""
        self._scoate(self._el)
        m = linii(parti)
        if m is not None:
            self._el.append(self._actor(m, culoare, self.sus, gros=3.2))

    def sub_linii(self, parti=(), culoare=C_SUB):
        """Liniile de sub cursor."""
        k = ("linii", len(parti), tuple(parti[0][0]), tuple(parti[-1][-1])) if len(parti) else None
        if k != self._cheie_sub:
            self._cheie_sub = k
            self._scoate(self._sub)
            m = linii(parti)
            if m is not None:
                self._sub.append(self._actor(m, culoare, self.sus, gros=4.0))
            self.render()

    def unealta(self, forme=()):
        """Golul: volumul scos, vazut prin corp."""
        self._scoate(self._prev)
        for f in forme:
            m, e, _vt, _f = self._mesh(f)
            self._prev += [self._actor(m, C_SEL, self.sus, opac=0.16), self._actor(e, C_SEL, self.sus, gros=1.8)]

    def scris(self, litere, T):
        """Literele unui text inca neterminat, in locul T al planului XY."""
        self._scoate(self._prev)
        if litere is None:
            return
        P = litere.triunghiuri.reshape(-1, 2)
        pe = lambda Q: np.column_stack([Q, np.zeros(len(Q))]) @ T[:3, :3].T + T[:3, 3]
        n = len(P) // 3
        m = pv.PolyData(pe(P), np.column_stack([np.full(n, 3), np.arange(3 * n).reshape(-1, 3)]).ravel())
        self._prev += [self._actor(m, C_SEL, self.sus, opac=0.75),
                       self._actor(linii([pe(np.vstack([c.pts, c.pts[:1]])) for b in litere.profile for c in b]), C_SEL, self.sus, gros=1.2)]

    def previzualizeaza(self, *forme):
        self._scoate(self._prev)
        for forma in forme:
            if forma is None:
                continue
            m, e, _vt, _f = self._mesh(forma)
            self._prev += [self._actor(m, C_PREV, lumina=True, opac=0.55), self._actor(e, "#b3541e", gros=1.6)]

    # -------------------------------------------------- camera
    def limite(self):
        """Colturile a tot ce se vede (desene, corpuri, previzualizare)."""
        act = [a for g in (*self.schite.values(), *self.corpuri.values()) for a in g["actori"]] + self._prev
        B = np.array([a.GetBounds() for a in act if a.GetBounds()])
        if not len(B):
            return None
        return B[:, [0, 2, 4]].min(axis=0), B[:, [1, 3, 5]].max(axis=0)

    def priveste(self, cum, incadreaza=True):
        """cum = numele vederii sau un Plan (privit drept)."""
        d, u = (cum.n, cum.y) if isinstance(cum, solid.Plan) else {"sus": ((0, 0, 1), (0, 1, 0)), "jos": ((0, 0, -1), (0, -1, 0)), "fata": ((0, -1, 0), (0, 0, 1)),
                "dreapta": ((1, 0, 0), (0, 0, 1)), "izo": ((1, -1, 1), (0, 0, 1))}[cum]
        cam = self.renderer.GetActiveCamera()
        f = np.array(cam.GetFocalPoint())
        cam.SetPosition(*(f + np.array(d, float) * max(cam.GetDistance(), 1.0)))
        cam.SetViewUp(*u)
        if incadreaza:
            self.incadreaza()
        else:
            self.randeaza()

    def incadreaza(self, *si):
        """Tot ce se vede, plus punctele `si`."""
        lim = self.limite()
        a, b = lim if lim is not None else (np.array([-50.0, -50, 0]), np.array([150.0, 100, 0]))
        si = [*si, *(q for c in self.cote.values() for q in (*c["g"]["linie"],))]
        a, b = np.min([a, *si], axis=0), np.max([b, *si], axis=0)
        cam = self.renderer.GetActiveCamera()
        c = (a + b) / 2
        raza = max(float(np.linalg.norm(b - a)) / 2, 1.0)
        n, up = np.array(cam.GetDirectionOfProjection()), np.array(cam.GetViewUp())
        dr = np.cross(n, up)
        dr /= np.linalg.norm(dr)
        up = np.cross(dr, n)
        col = np.array([[x, y, z] for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])]) - c
        w, h = np.abs(col @ dr).max(), np.abs(col @ up).max()
        cam.SetFocalPoint(*c)
        cam.SetPosition(*(c - n * raza * 4))
        L, H = self.render_window.GetSize()
        cam.SetParallelScale(max(h, w * H / max(L, 1), 0.5) * 1.12)
        self.randeaza()

    def mareste(self, k):
        """Rotita: punctul de sub cursor ramane pe loc."""
        cam = self.renderer.GetActiveCamera()
        s = cam.GetParallelScale()
        if not 1e-3 < s * k < 1e6:
            return
        x, y = self.iren.interactor.GetEventPosition()
        L, H = self.render_window.GetSize()
        n, up = np.array(cam.GetDirectionOfProjection()), np.array(cam.GetViewUp())
        dr = np.cross(n, up)
        dr /= np.linalg.norm(dr)
        up = np.cross(dr, n)
        d = (dr * (x - L / 2) + up * (y - H / 2)) * (2 * s / max(H, 1)) * (1 - k)
        cam.SetFocalPoint(*(np.array(cam.GetFocalPoint()) + d))
        cam.SetPosition(*(np.array(cam.GetPosition()) + d))
        cam.SetParallelScale(s * k)
        self.randeaza()

    def cuprinde(self, P):
        """Daca mijlocul punctelor P nu se vede, micsoreaza cat sa incapa si ele."""
        if not len(P):
            return
        a, b = np.min(P, axis=0), np.max(P, axis=0)
        x, y = self._pixeli(((a + b) / 2)[None, :])[0]
        L, H = self.render_window.GetSize()
        if not (0 <= x <= L and 0 <= y <= H):
            self.incadreaza(a, b)

    def drept_pe(self, plan):
        """Privirea este perpendiculara pe plan (inaltimea nu s-ar vedea)?"""
        return abs(float(np.dot(self.renderer.GetActiveCamera().GetDirectionOfProjection(), plan.n))) > 0.98

    def randeaza(self):
        self.renderer.ResetCameraClippingRange()
        self.render()

    # -------------------------------------------------- alegere
    def raza(self, x, y):
        """Raza de privire prin pixel -> (punct, directie)."""
        r, q = self.renderer, []
        for z in (0.0, 1.0):
            r.SetDisplayPoint(x, y, z)
            r.DisplayToWorld()
            w = r.GetWorldPoint()
            q.append(np.array(w[:3]) / w[3])
        d = q[1] - q[0]
        return q[0], d / np.linalg.norm(d)

    def pe_plan(self, x, y, plan):
        """Punctul de pe plan de sub cursor, in coordonatele desenului, sau None."""
        p, d = self.raza(x, y)
        k = float(d @ plan.n)
        if abs(k) < 1e-3:
            return None
        return plan.p2(p + d * float((plan.o - p) @ plan.n) / k)

    def _pixeli(self, P):
        r = self.renderer
        L, H = self.render_window.GetSize()
        m = r.GetActiveCamera().GetCompositeProjectionTransformMatrix(r.GetTiledAspectRatio(), -1, 1)
        M = np.array([[m.GetElement(i, j) for j in range(4)] for i in range(4)])
        Q = np.column_stack([P, np.ones(len(P))]) @ M.T
        return np.column_stack([(Q[:, 0] / Q[:, 3] + 1) * L / 2, (Q[:, 1] / Q[:, 3] + 1) * H / 2])

    def linie_la(self, x, y, aux=False):
        """Cea mai apropiata linie de desen -> (sid, indicele elementului) sau None; aux = si axele."""
        best = (PRAG_PX * self.devicePixelRatioF(), None)
        q = np.array([x, y], float)
        for sid, s in self.schite.items():
            if not len(s["seg"]):
                continue
            A, B = self._pixeli(s["seg"][:, :3]), self._pixeli(s["seg"][:, 3:])
            D = B - A
            t = np.clip(((q - A) * D).sum(1) / np.maximum((D * D).sum(1), 1e-12), 0, 1)
            d = np.hypot(*(A + D * t[:, None] - q).T)
            if not aux:
                d[s["aux"]] = np.inf
            k = int(d.argmin())
            if d[k] < best[0]:
                best = (float(d[k]), (sid, int(s["idx"][k])))
        return best[1]

    def profil_la(self, x, y):
        """Profilul de sub cursor: intai dupa linie, apoi cel mai mic care contine punctul.
        -> (sid, profil sau None, "linie" | "interior" | "deschis") sau None."""
        ln = self.linie_la(x, y)
        if ln:
            sid, i = ln
            s = self.schite[sid]
            cand = [p for p in s["schita"].profile if i in p.cheie]
            if not cand:
                return sid, None, "deschis"
            q = self.pe_plan(x, y, s["plan"])
            inn = [p for p in cand if q and p.contine(*q)]
            return sid, (min(inn, key=lambda p: p.arie) if inn else max(cand, key=lambda p: p.arie)), "linie"
        best = None
        for sid, s in self.schite.items():
            q = self.pe_plan(x, y, s["plan"])
            if not q:
                continue
            p = next((p for p in s["schita"].profile if p.contine(*q)), None)      # sunt in ordinea ariei
            if p and (best is None or p.arie < best[1].arie):
                best = (sid, p, "interior")
        return best

    def fata_la(self, x, y):
        """Suprafata de corp de sub cursor -> (corpul, indicele fetei, punctul 3D) sau None."""
        if self.corpuri and self._picker.Pick(x, y, 0, self.renderer) and self._picker.GetCellId() >= 0:
            a = self._picker.GetActor()
            for k, c in self.corpuri.items():
                if c["actori"][0] is a:
                    return k, int(c["tri_fata"][self._picker.GetCellId()]), np.array(self._picker.GetPickPosition())
        return None

    def _se_vede(self, P):
        """Punctul 3D de pe o muchie nu este acoperit de un corp?"""
        x, y = self._pixeli(P[None, :])[0]
        f = self.fata_la(int(round(x)), int(round(y)))
        n = np.array(self.renderer.GetActiveCamera().GetDirectionOfProjection())
        return f is None or float((P - f[2]) @ n) < 4 * self._pas_pixel()

    def element_la(self, x, y, tipuri, corpuri, prin=False):
        """Elementul de montaj de sub cursor, dintre cele de felurile date: intai varfurile, apoi cercurile si
        muchiile (numai cele care se vad; `prin` = si cele acoperite). `corpuri` = {id: elementele corpului}."""
        q, prag = np.array([x, y], float), PRAG_PX * self.devicePixelRatioF()
        els = [e for ls in corpuri.values() for e in ls if e["tip"] in tipuri]
        pct = [e for e in els if e["tip"] == "punct"]
        if pct:
            d = np.hypot(*(self._pixeli(np.array([e["p"] for e in pct])) - q).T)
            for k in np.argsort(d)[:4]:
                if d[k] < prag and (prin or self._se_vede(pct[k]["p"])):
                    return pct[k]
        lin = [e for e in els if e["linie"] is not None]
        if not lin:
            return None
        A = np.vstack([e["linie"][:-1] for e in lin])
        B = np.vstack([e["linie"][1:] for e in lin])
        idx = np.concatenate([np.full(len(e["linie"]) - 1, i) for i, e in enumerate(lin)])
        a, b = self._pixeli(A), self._pixeli(B)
        D = b - a
        t = np.clip(((q - a) * D).sum(1) / np.maximum((D * D).sum(1), 1e-12), 0, 1)
        d = np.hypot(*(a + D * t[:, None] - q).T)
        incercate = set()
        for k in np.argsort(d):
            if d[k] >= prag or len(incercate) >= 6:
                break
            if idx[k] not in incercate:
                incercate.add(idx[k])
                if prin or self._se_vede(A[k] + (B[k] - A[k]) * t[k]):
                    return lin[idx[k]]
        return None

    # -------------------------------------------------- imagine
    def imagine(self):
        """Ce se vede acum -> matrice (H x L x 3)."""
        self.render_window.Render()
        f = vtk.vtkWindowToImageFilter()
        f.SetInput(self.render_window)
        f.ReadFrontBufferOff()
        f.Update()
        im = f.GetOutput()
        L, H, _ = im.GetDimensions()
        return vtk_to_numpy(im.GetPointData().GetScalars()).reshape(H, L, -1)[::-1, :, :3].copy()
