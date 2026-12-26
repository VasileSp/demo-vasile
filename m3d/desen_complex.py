"""Butonul Desenare complexa: planul de lucru, cu proiectia corpurilor pe el, se deschide in DXF Manager; ce se
deseneaza acolo vine inapoi in planul de lucru, ca desen bun pentru Extrude sau Gol. Parte din Fereastra."""
import os
import shutil
import subprocess
import sys
import tempfile

from PySide6 import QtCore, QtWidgets

from . import legatura_dxfm, schimb
from .solid import EroareSolid

W = QtWidgets


def cauta(setari):
    """Folderul DXF Manager: cel ales de utilizator, copia lui de lucru de pe Desktop sau cel de langa modelare3d."""
    aici = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for d in (setari.value("dxf_manager", ""), os.path.join(os.path.expanduser("~"), "Desktop", "DXF_Manager"),
              os.path.join(os.path.dirname(aici), "DXF_Manager")):
        if d and os.path.isfile(os.path.join(d, "dxf_manager.py")):
            return d
    return None


class DesenComplex:
    # self: Fereastra (doc, v, setari, plan_lucru, dxfm...)
    PROBA = ()                                   # autotestul: argumente in plus pentru legatura

    def deschide_dxfm(self, oid=None):
        """oid = desenul de modificat; lipsa = desen nou in planul de lucru."""
        if self.dxfm:
            self._indica("DXF Manager este deja deschis cu un desen din aceasta piesa. Salvati acolo si inchideti-l intai.")
            return
        if self.cmd is not None:
            self.opreste()
        d = cauta(self.setari)
        if d is None:
            f, _ = W.QFileDialog.getOpenFileName(self, "Unde este DXF Manager?", "", "DXF Manager (dxf_manager.py)")
            if not f:
                return
            d = os.path.dirname(f)
            self.setari.setValue("dxf_manager", d)
        o = self.doc.op(oid)
        self.plan_activ()
        dirt = tempfile.mkdtemp(prefix="modelare3d_")
        f = os.path.join(dirt, "Desen_pentru_3D.dxf")
        try:
            schimb.scrie(self.doc, f, self.plan_lucru, o)
            p = subprocess.Popen([sys.executable, os.path.abspath(legatura_dxfm.__file__), d, f, *self.PROBA], cwd=d)
        except (OSError, EroareSolid) as e:
            shutil.rmtree(dirt, ignore_errors=True)
            W.QMessageBox.critical(self, "Desenare complexa", f"DXF Manager nu a putut fi pornit:\n{e}")
            return
        self.dxfm = dict(proces=p, fisier=f, dirt=dirt, doc=self.doc, plan=self.plan_lucru, oid=oid, t=self._dxfm_timp(f), n=0)
        self._t_dxfm = QtCore.QTimer(self, interval=400)
        self._t_dxfm.timeout.connect(self._dxfm_vezi)
        self._t_dxfm.start()
        self._stare()
        self._indica("Se deschide DXF Manager. Desenati acolo, apoi Salveaza: desenul apare aici.")

    @staticmethod
    def _dxfm_timp(f):
        try:
            return os.stat(f).st_mtime_ns
        except OSError:
            return None

    def _dxfm_vezi(self):
        """S-a salvat ceva sau s-a inchis DXF Manager?"""
        s = self.dxfm
        gata = s["proces"].poll() is not None
        t = self._dxfm_timp(s["fisier"])
        if t is not None and t != s["t"]:
            if self.cmd is not None:             # se asteapta sa se termine comanda in lucru de aici
                return
            s["t"] = t
            self._dxfm_ia(s)
        if not gata:
            return
        self._t_dxfm.stop()
        self.dxfm = None
        shutil.rmtree(s["dirt"], ignore_errors=True)
        self._stare()
        if s["proces"].returncode and not s["n"]:
            W.QMessageBox.warning(self, "Desenare complexa", "DXF Manager s-a inchis cu o eroare, fara sa trimita desenul.")
        elif not s["n"]:
            self._indica("DXF Manager s-a inchis fara sa trimita un desen.")

    def _dxfm_ia(self, s):
        if s["doc"] is not self.doc:
            self._indica("Desenul din DXF Manager era pentru alta piesa: nu a fost adus.")
            return
        try:
            o = schimb.citeste(self.doc, s["fisier"], s["plan"], s["oid"] if self.doc.op(s["oid"]) else None)
        except (EroareSolid, ValueError, OSError) as e:
            self._indica(f"Desenul din DXF Manager nu a fost adus: {e}")
            return
        s["n"] += 1
        s["oid"] = self.desen_lucru = o["id"]
        self._alege(None)
        self.reface_tot()
        self._pune_ales(o["id"])
        n = len(self.doc.schita(o).profile)
        self._indica(f"{o['nume']} a venit din DXF Manager: {n} {'profil inchis' if n == 1 else 'profile inchise'}, "
                     "bune pentru Extrude sau Gol.")
