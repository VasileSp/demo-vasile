"""Butonul Desen tehnic: fereastra in care se vede plansa facuta din piesa 3D si se salveaza DXF sau PDF.
Se incarca numai la prima apasare (`Fereastra.desen_tehnic`), sa nu intarzie pornirea programului."""
import os
from datetime import date

from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.backend import Backend
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration, LineweightPolicy
from ezdxf.addons.drawing.pyqt import to_qpainter_path
from PySide6 import QtCore, QtGui, QtWidgets

from . import desen_tehnic as dt
from .panouri import Numar
from .profile import nr
from .solid import EroareSolid

Qt, P, W = QtCore.Qt, QtCore.QPointF, QtWidgets


class _Culege(Backend):
    """Ce deseneaza ezdxf din DXF, adunat pe grosimi de linie: {(grosimea in mm, culoarea): QPainterPath} si umpluturile."""

    def __init__(self):
        super().__init__()
        self.linii, self.pline = {}, {}

    def _in(self, pr):
        return self.linii.setdefault((round(pr.lineweight, 3), pr.color), QtGui.QPainterPath())

    def set_background(self, color):
        pass

    def draw_point(self, pos, pr):
        self._in(pr).addEllipse(P(pos.x, pos.y), 1e-3, 1e-3)

    def draw_line(self, a, b, pr):
        q = self._in(pr)
        q.moveTo(a.x, a.y)
        q.lineTo(b.x, b.y)

    def draw_solid_lines(self, linii, pr):
        for a, b in linii:
            self.draw_line(a, b, pr)

    def draw_path(self, path, pr):
        self._in(pr).addPath(to_qpainter_path([path]))

    def draw_filled_paths(self, paths, pr):
        paths = list(paths)
        if paths:
            self.pline.setdefault(pr.color, []).append(to_qpainter_path(paths))

    def draw_filled_polygon(self, points, pr):
        self.pline.setdefault(pr.color, []).append(QtGui.QPainterPath())
        self.pline[pr.color][-1].addPolygon(QtGui.QPolygonF([P(v.x, v.y) for v in points.vertices()]))

    def draw_image(self, image_data, pr):
        pass

    def clear(self):
        self.linii.clear()
        self.pline.clear()


class Foaie:
    """Plansa gata de desenat cu QPainter, pe ecran sau in PDF: acelasi DXF care se salveaza."""

    def __init__(self, dwg, info, culori=False):
        self.w, self.h, self.k = info.w, info.h, 1 / info.scara
        self.b = _Culege()
        cfg = Configuration(background_policy=BackgroundPolicy.WHITE, lineweight_policy=LineweightPolicy.ABSOLUTE,
                            color_policy=ColorPolicy.COLOR if culori else ColorPolicy.BLACK,
                            max_flattening_distance=0.01 * self.k)
        Frontend(RenderContext(dwg), self.b, config=cfg).draw_layout(dwg.modelspace())

    def deseneaza(self, q, scara, x=0.0, y=0.0):
        """scara = pixeli pe mm de hartie; x, y = coltul din stanga sus al foii, in pixeli."""
        q.save()
        q.translate(x, y + self.h * scara)
        z = scara / self.k
        q.scale(z, -z)
        q.setBrush(Qt.NoBrush)
        for (g, c), cale in self.b.linii.items():
            pen = QtGui.QPen(QtGui.QColor(c[:7]), max(g, 0.13) * self.k)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            if g * scara < 0.9:                  # pe ecran, liniile subtiri raman de un pixel
                pen.setWidthF(0.9 / z)
            q.setPen(pen)
            q.drawPath(cale)
        q.setPen(Qt.NoPen)
        for c, cai in self.b.pline.items():
            q.setBrush(QtGui.QColor(c[:7]))
            for cale in cai:
                q.drawPath(cale)
        q.restore()

    def imagine(self, scara=4.0):
        im = QtGui.QImage(round(self.w * scara), round(self.h * scara), QtGui.QImage.Format_RGB32)
        im.fill(Qt.white)
        q = QtGui.QPainter(im)
        q.setRenderHint(QtGui.QPainter.Antialiasing)
        self.deseneaza(q, scara)
        q.end()
        return im

    def pdf(self, cale):
        w = QtGui.QPdfWriter(cale)
        w.setPageSize(QtGui.QPageSize(QtCore.QSizeF(self.w, self.h), QtGui.QPageSize.Millimeter))
        w.setPageMargins(QtCore.QMarginsF(0, 0, 0, 0))
        w.setResolution(1200)
        q = QtGui.QPainter()
        if not q.begin(w):
            raise OSError("fisierul nu poate fi scris (este deschis in alt program?)")
        self.deseneaza(q, 1200 / 25.4)
        q.end()


class Vizor(W.QWidget):
    """Plansa pe ecran: rotita mareste spre cursor, tragerea muta, dublu-clic arata toata foaia."""

    def __init__(self):
        super().__init__()
        self.foaie, self.z, self.o, self._tras, self._im = None, None, P(0, 0), None, None
        self.setMinimumSize(420, 320)
        self.setCursor(Qt.OpenHandCursor)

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

    def resizeEvent(self, e):
        if self.foaie and (self.z is None or self._toata):
            self.potriveste()
        self._nou()

    def wheelEvent(self, e):
        if not self.foaie:
            return
        f = 1.2 ** (e.angleDelta().y() / 120)
        z = min(max(self.z * f, 0.3), 80.0)
        q = e.position()
        self.o = q - (q - self.o) * (z / self.z)
        self.z, self._toata = z, False
        self._nou()

    def mousePressEvent(self, e):
        self._tras = (e.position(), P(self.o))
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._tras:
            self.o = self._tras[1] + e.position() - self._tras[0]
            self._toata = False
            self.update()                        # imaginea gata facuta se muta; marginile se refac la eliberare

    def mouseReleaseEvent(self, e):
        self._tras = None
        self.setCursor(Qt.OpenHandCursor)
        self._nou()

    def mouseDoubleClickEvent(self, e):
        self.potriveste()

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


class FereastraDesen(W.QDialog):
    """Optiunile in stanga, plansa in dreapta; orice schimbare se vede imediat."""

    def __init__(self, parinte, doc, setari, corp=None, nume="Piesa"):
        super().__init__(parinte, Qt.Window)
        self.doc, self.setari, self.nume_piesa = doc, setari, nume
        self.desen, self.foaie, self.dwg, self.info = None, None, None, None
        self._gata, self._umplu = {}, False
        self.setWindowTitle("Desen tehnic")
        self.setModal(True)
        corpuri = [doc.op(c["id"]) for c in doc.evalueaza()[0] if doc.op(c["id"])["vizibil"]]
        self.corp = W.QComboBox()
        if len(corpuri) != 1:
            self.corp.addItem("Toate corpurile vizibile", None)
        for o in corpuri:
            self.corp.addItem(o["nume"], o["id"])
        self.corp.setCurrentIndex(max(self.corp.findData(corp), 0))
        self.format, self.scara = W.QComboBox(), W.QComboBox()
        self.format.addItem("Automat", None)
        for f, (w, h) in dt.FORMATE.items():
            self.format.addItem(f"{f}  ({w} x {h})", f)
        self.scara.addItem("Automat", None)
        for x in dt.SCARI:
            self.scara.addItem(dt.text_scara(x), x)
        self.ved = {k: W.QCheckBox(v.text) for k, v in dt.VEDERI.items()}
        self.sect = W.QCheckBox("Sectiune A - A")
        self.asc = W.QCheckBox("Linii ascunse")
        self.cote = W.QCheckBox("Cote si note")
        self.cote.setChecked(True)
        self.denumire, self.numar, self.desenat, self.data = (W.QLineEdit() for _ in range(4))
        self.data.setText(date.today().strftime("%d.%m.%Y"))
        self.desenat.setText(setari.value("desenat", "") or "")
        self.material = W.QComboBox()
        self.material.setEditable(True)
        self.material.addItems(["", *dt.MATERIALE])
        self.dens = Numar(7.85, True)
        self.dens.setToolTip("Densitatea, in kg/dm3: din ea se socoteste masa")
        self.masa = W.QLabel()
        self.mesaj = W.QLabel()
        self.mesaj.setWordWrap(True)
        self.mesaj.setMinimumHeight(48)
        self.mesaj.setAlignment(Qt.AlignTop)

        st = W.QWidget()
        st.setFixedWidth(290)
        l = W.QVBoxLayout(st)
        l.setContentsMargins(10, 10, 10, 10)

        def grup(titlu, *randuri):
            t = W.QLabel(titlu)
            t.setObjectName("titlu")
            l.addWidget(t)
            f = W.QFormLayout()
            f.setVerticalSpacing(5)
            for r in randuri:
                f.addRow(*r)
            l.addLayout(f)
            l.addSpacing(6)
        g = W.QGridLayout()
        for i, b in enumerate((*self.ved.values(), self.sect, self.asc, self.cote)):
            g.addWidget(b, i // 2, i % 2)
        grup("Plansa", ("Piesa", self.corp), ("Formatul", self.format), ("Scara", self.scara))
        grup("Ce se vede", (g,))
        grup("Indicatorul", ("Denumirea", self.denumire), ("Desen nr.", self.numar), ("Material", self.material),
             ("Densitatea", self.dens), ("Masa", self.masa), ("Desenat", self.desenat), ("Data", self.data))
        l.addWidget(self.mesaj)
        l.addStretch(1)
        self.b_dxf, self.b_pdf, b = W.QPushButton("Salveaza DXF"), W.QPushButton("Salveaza PDF"), W.QPushButton("Inchide")
        for x, f in ((self.b_dxf, self.salveaza_dxf), (self.b_pdf, self.salveaza_pdf), (b, self.accept)):
            x.setAutoDefault(False)
            x.clicked.connect(lambda _=0, f=f: f())
        for x in (self.b_dxf, self.b_pdf):
            x.setObjectName("ok")
        r = W.QHBoxLayout()
        r.addWidget(self.b_dxf)
        r.addWidget(self.b_pdf)
        l.addLayout(r)
        l.addWidget(b)
        self.vizor = Vizor()
        m = W.QHBoxLayout(self)
        m.setContentsMargins(0, 0, 0, 0)
        m.setSpacing(0)
        m.addWidget(st)
        m.addWidget(self.vizor, 1)
        self.resize(1240, 800)

        self.ceas = QtCore.QTimer(self)
        self.ceas.setSingleShot(True)
        self.ceas.setInterval(350)
        self.ceas.timeout.connect(self.reface)
        self.corp.currentIndexChanged.connect(self._alt_corp)
        self.format.currentIndexChanged.connect(self._schimbat)
        self.scara.currentIndexChanged.connect(self._schimbat)
        for b in (*self.ved.values(), self.sect, self.asc, self.cote):
            b.toggled.connect(self._schimbat)
        self.material.currentTextChanged.connect(self._material)
        self.dens.textEdited.connect(self._text)
        for c in (self.denumire, self.numar, self.desenat, self.data):
            c.textEdited.connect(self._text)
        self._alt_corp()

    # ---- schimbarile
    def _alt_corp(self, *_):
        """Alt corp: vederile care i se potrivesc si datele lui din indicator."""
        self.ceas.stop()
        c = self.corp.currentData()
        W.QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if c not in self._gata:
                d = dt.Desen(self.doc, c)
                self._gata[c] = (d, d.implicite(), d.volum())
            self.desen, im, self.volum = self._gata[c]
        except (EroareSolid, RuntimeError) as e:         # RuntimeError: erorile OpenCASCADE
            self.desen = None
            self._eroare(e)
            return
        finally:
            W.QApplication.restoreOverrideCursor()
        self._umplu = True
        for k, b in self.ved.items():
            b.setChecked(k in im["vederi"])
        self.sect.setChecked(im["sectiune"])
        self.asc.setChecked(im["ascunse"])
        f = self.doc.fise.get(str(c or 0), {})
        self.denumire.setText(f.get("denumire", self.nume_piesa if self.desen.ansamblu or self.corp.count() == 1 else self.desen.nume()))
        self.numar.setText(f.get("numar", ""))
        self.material.setCurrentText(f.get("material", ""))
        self.dens.setText(nr(f.get("densitate", dt.MATERIALE.get(self.material.currentText(), 7.85))))
        self._umplu = False
        self.reface()

    def _material(self, t):
        if t in dt.MATERIALE:
            self.dens.setText(nr(dt.MATERIALE[t]))
        self._text()

    def _text(self, *_):
        if not self._umplu:
            self._pastreaza()
            self.ceas.start()

    def _schimbat(self, *_):
        if not self._umplu:
            self.reface()

    def _pastreaza(self):
        """Datele din indicator raman in piesa (se salveaza odata cu ea); numele celui care deseneaza, pe calculator."""
        f = {"denumire": self.denumire.text(), "numar": self.numar.text(), "material": self.material.currentText()}
        if self.dens.valoare():
            f["densitate"] = self.dens.valoare()
        k = str(self.corp.currentData() or 0)
        if self.doc.fise.get(k) != f:
            self.doc.fise[k] = f
            self.doc.modificat = True
        self.setari.setValue("desenat", self.desenat.text())

    def _eroare(self, e):
        self.mesaj.setText(f"<span style='color:#b3261e'>Desenul nu a putut fi facut: {e}</span>")
        self.b_dxf.setEnabled(False)
        self.b_pdf.setEnabled(False)

    def reface(self):
        self.ceas.stop()
        if self.desen is None:
            return
        d = self.dens.valoare()
        masa = self.volum / 1e6 * d if d else None
        self.masa.setText(f"{nr(masa, 3)} kg" if masa else "-")
        W.QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.dwg, self.info = self.desen.fa(
                vederi=[k for k, b in self.ved.items() if b.isChecked()], sectiune=self.sect.isChecked(), ascunse=self.asc.isChecked(),
                cote=self.cote.isChecked(), format=self.format.currentData(), scara=self.scara.currentData(),
                date=dict(denumire=self.denumire.text(), numar=self.numar.text(), material=self.material.currentText(), masa=masa,
                          desenat=self.desenat.text(), data=self.data.text()))
            self.foaie = Foaie(self.dwg, self.info)
        except (EroareSolid, RuntimeError) as e:
            self._eroare(e)
            return
        finally:
            W.QApplication.restoreOverrideCursor()
        self.vizor.arata(self.foaie)
        are = [k for k, b in self.ved.items() if b.isChecked() and k != "izo"]
        self.sect.setEnabled(self.desen.V in are and self.desen.drum() is not None)
        self.sect.setToolTip("" if self.sect.isEnabled() else "Sectiunea se face numai prin gauri sau alezaje, in vederea \"%s\"" %
                             dt.VEDERI[self.desen.V].text)
        self.b_dxf.setEnabled(True)
        self.b_pdf.setEnabled(True)
        t = f"Format {self.info.format}, scara {dt.text_scara(self.info.scara)}."
        rau = list(dict.fromkeys(self.info.note))
        if not self.info.incape:
            rau.insert(0, "Vederile nu incap: alegeti alt format sau alta scara.")
        self.mesaj.setText(t + "".join(f"<br><span style='color:#b35900'>{x}</span>" for x in rau))

    # ---- fisierele
    def _cale(self, ext, filtru):
        n = (self.numar.text() or self.denumire.text() or "desen").strip()
        n = "".join("_" if c in '\\/:*?"<>|' else c for c in n)
        dosar = self.setari.value("dir_desen", "") or self.setari.value("dir_m3d", "") or ""
        cale, _ = W.QFileDialog.getSaveFileName(self, f"Salveaza desenul tehnic ({ext.upper()})", os.path.join(dosar, f"{n}.{ext}"), filtru)
        return cale

    def _scrie(self, cale, f):
        if self.ceas.isActive():                 # ultimele litere scrise in indicator
            self.reface()
        try:
            f(cale)
        except OSError as e:
            W.QMessageBox.critical(self, "Desen tehnic", f"Desenul nu a putut fi salvat:\n{cale}\n\n{e}")
            return
        self.setari.setValue("dir_desen", os.path.dirname(cale))
        self.mesaj.setText(f"<span style='color:#1b7a3d'>Salvat: {cale}</span>")

    def salveaza_dxf(self, cale=None):
        cale = cale or self._cale("dxf", "Desen DXF (*.dxf)")
        if cale:
            self._scrie(cale, lambda c: self.dwg.saveas(c))

    def salveaza_pdf(self, cale=None):
        cale = cale or self._cale("pdf", "PDF (*.pdf)")
        if cale:
            self._scrie(cale, lambda c: self.foaie.pdf(c))
