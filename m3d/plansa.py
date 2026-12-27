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
from .adaosuri import FELURI
from .caseta import MARIMI
from .cotare import Cotare, Vizor
from .iconite import iconita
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


class FereastraDesen(Cotare, W.QDialog):
    """Taburile cu butoane sus, optiunile in stanga, plansa in dreapta; orice schimbare se vede imediat."""

    def __init__(self, parinte, doc, setari, corp=None, nume="Piesa"):
        super().__init__(parinte, Qt.Window)
        self.doc, self.setari, self.nume_piesa = doc, setari, nume
        self.desen, self.foaie, self.dwg, self.info = None, None, None, None
        self._gata, self._umplu, self.pierdute = {}, False, 0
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
        b = W.QPushButton("Inchide")
        b.setAutoDefault(False)
        b.clicked.connect(lambda _=0: self.accept())
        l.addWidget(b)
        self.vizor = Vizor()
        self.ajutor = W.QLabel()
        self.ajutor.setObjectName("cap")
        self._cotare()
        self._butoane()
        dr = W.QVBoxLayout()
        dr.setSpacing(0)
        dr.addWidget(self.vizor, 1)
        dr.addWidget(self.ajutor)
        jos = W.QHBoxLayout()
        jos.setSpacing(0)
        jos.addWidget(st)
        jos.addLayout(dr, 1)
        m = W.QVBoxLayout(self)
        m.setContentsMargins(0, 0, 0, 0)
        m.setSpacing(0)
        m.addWidget(self.taburi)
        m.addLayout(jos, 1)
        self.resize(1280, 860)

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

    def _butoane(self):
        """Taburile Plansa, Cote si Vederi."""
        def A(text, f, ic, ajutor, sc=None, bifa=False):
            a = QtGui.QAction(iconita(ic) if ic else QtGui.QIcon(), text, self)
            a.setToolTip(ajutor + (f"  ({sc})" if sc else ""))
            if sc:
                a.setShortcut(sc)
            a.setCheckable(bifa)
            a.triggered.connect(lambda *_: f())
            return a
        self.a_dxf = A("Salveaza DXF", self.salveaza_dxf, "fisier_DXF", "Plansa ca DXF, cu piesa 1:1 si cote adevarate")
        self.a_pdf = A("Salveaza PDF", self.salveaza_pdf, "fisier_PDF", "Plansa ca PDF, la marimea formatului")
        self.a_toata = A("Toata foaia", self.vizor.potriveste, "incadreaza", "Toata foaia in fereastra (si cu dublu-clic)")
        aj = {"oriz": "Distanta orizontala intre doua puncte sau pe o linie", "vert": "Distanta verticala intre doua puncte sau pe o linie",
              "alin": "Distanta in linie dreapta", "unghi": "Unghiul dintre doua linii drepte", "diam": "Diametrul unui cerc sau arc",
              "raza": "Raza unui cerc sau arc"}
        self.a_unelte = {k: A(t, lambda k=k: self.unealta(k), "cota_" + k, aj[k], bifa=True) for k, t in FELURI.items()}
        self.a_unelte["origine"] = A("Origine", lambda: self.unealta("origine"), "origine",
                                     "Pune semnul de origine intr-un punct ales: de acolo se masoara cotele automate si tabelul de gauri", bifa=True)
        self.a_tabel = A("Tabel gauri", self.tabel_gauri, "tabel", "Numeroteaza gaurile rotunde si le scrie intr-un tabel (X, Y, diametru), "
                         "in locul notelor", bifa=True)
        self.a_grup = A("Grupeaza dupa diametru", self.grupeaza, None, "Numerotarea incepe cu gaurile cele mai mari", bifa=True)
        self.a_tloc = A("Locul ales de program", self.loc_automat, None, "Tabelul se intoarce unde l-ar pune programul")
        self.a_unelte["text"] = A("Text", lambda: self.unealta("text"), "text", "Scrie un text oriunde pe desen: clic unde sa inceapa", bifa=True)
        self.a_marimi = {h: A(f"Litere de {nr(h)} mm", lambda h=h: self.marimea_textului(h), None, "A textului ales; daca nu este ales "
                              "niciunul, a celor care urmeaza", bifa=True) for h in MARIMI}
        self.a_unelte["sterge"] = A("Sterge", lambda: self.unealta("sterge"), "sterge2d", "Sterge cote, note, sectiuni, detalii, si pe cele puse de program", bifa=True)
        self.a_mana = A("Sterge toate cotele puse de mana", lambda: self._pune(cote=None), None, "")
        self.a_inapoi = A("Adu inapoi cotele programului", lambda: self._pune(scoase=None), None, "")
        self.a_unelte["traseu"] = A("Traseu sectiune", lambda: self.unealta("traseu"), "traseu", "Sectiune pe un traseu ales: clic pe rand pe punctele "
                                    "prin care trece, apoi clic dreapta sau Enter", bifa=True)
        self.a_oblic = A("Bucati oblice (sectiune rotita)", lambda: None, None, "Fara bifa, intre doua puncte programul pune o treapta", bifa=True)
        self.a_separat = A("Pe vedere noua", lambda: None, None, "Fara bifa, sectiunea tine locul vederii din directia ei, daca se poate", bifa=True)
        self.a_capete = A("Numai intre capete (sectiune partiala)", lambda: None, None, "Se taie numai intre primul si ultimul punct; restul "
                          "vederii ramane vazut din afara", bifa=True)
        self.a_unelte["partiala"] = A("Sectiune partiala", lambda: self.unealta("partiala"), "partiala", "Taie numai ce este intr-un contur tras "
                                      "oriunde pe o vedere: clic pe rand in jurul zonei, apoi clic dreapta sau Enter", bifa=True)
        g = QtGui.QActionGroup(self)
        self.a_adanc = {}
        for x, t in ((False, "Planul ales de program (prin gaura din contur)"), (True, "Planul ales cu un clic pe alta vedere")):
            self.a_adanc[x] = A(t, lambda x=x: self.adancimea(x), None, "Al sectiunii partiale alese; daca nu este aleasa niciuna, al celor "
                                "care urmeaza", bifa=True)
            g.addAction(self.a_adanc[x])
        self.a_adanc[False].setChecked(True)
        self.a_unelte["detaliu"] = A("Detaliu", lambda: self.unealta("detaliu"), "detaliu", "Mareste ce este intr-un cerc tras oriunde pe o vedere",
                                     bifa=True)
        g = QtGui.QActionGroup(self)
        self.a_scari = {}
        for x in (None, 2, 5, 10, 20, 50):
            a = A("Scara aleasa de program" if x is None else f"Scara {dt.text_scara(x)}", lambda x=x: self.scara_detaliului(x), None,
                  "A detaliului ales; daca nu este ales niciunul, a celor care urmeaza", bifa=True)
            a.setChecked(x is None)
            g.addAction(a)
            self.a_scari[x] = a
        self.a_undo = A("Anuleaza", self.anuleaza, "undo", "Anuleaza", "Ctrl+Z")
        self.a_redo = A("Refa", self.refa, "redo", "Refa", "Ctrl+Y")
        d = A("", self.sterge_ales, None, "", "Del")
        self.addActions([self.a_undo, self.a_redo, d])
        self.taburi = W.QTabWidget()
        self.taburi.setUsesScrollButtons(False)
        self.taburi.setSizePolicy(W.QSizePolicy.Preferred, W.QSizePolicy.Fixed)
        for nume, ac in (("Plansa", (self.a_dxf, self.a_pdf, None, self.a_unelte["text"], None, self.a_toata)),
                         ("Cote", (*(self.a_unelte[k] for k in FELURI), None, self.a_unelte["origine"], self.a_tabel, self.a_unelte["text"], None,
                                   self.a_unelte["sterge"], self.a_undo, self.a_redo, None, self.a_toata, None, self.a_dxf, self.a_pdf)),
                         ("Vederi", (self.a_unelte["traseu"], self.a_unelte["partiala"], self.a_unelte["detaliu"], None, self.a_unelte["sterge"], self.a_undo, self.a_redo,
                                     None, self.a_toata, None, self.a_dxf, self.a_pdf))):
            tb = W.QToolBar(nume)
            tb.setMovable(False)
            tb.setIconSize(QtCore.QSize(34, 34))
            tb.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            for a in ac:
                tb.addAction(a) if a else tb.addSeparator()
            for a, m in ((self.a_tabel, (self.a_grup, self.a_tloc)), (self.a_unelte["sterge"], (self.a_mana, self.a_inapoi)),
                         (self.a_unelte["traseu"], (self.a_oblic, self.a_separat, self.a_capete)),
                         (self.a_unelte["partiala"], tuple(self.a_adanc.values())), (self.a_unelte["text"], tuple(self.a_marimi.values())), (self.a_unelte["detaliu"], tuple(self.a_scari.values()))):
                b = tb.widgetForAction(a)
                if b:
                    meniu = W.QMenu(b)
                    meniu.addActions(m)
                    b.setMenu(meniu)
                    b.setPopupMode(W.QToolButton.MenuButtonPopup)
            self.taburi.addTab(tb, nume)
        self.taburi.currentChanged.connect(lambda i: self._stari() if i else self.unealta(None))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and (self.un or self.ales):      # Esc renunta intai la cota inceputa, apoi la unealta
            if self.un and (self.un["p"] or self.un["m"] or self.un.get("cer")):
                self.unealta(self.un["fel"], True)
            else:
                self.unealta(None)
            return
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and self.un and self.un["fel"] in ("traseu", "partiala"):
            self.gata()
            return
        super().keyPressEvent(e)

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
        self._umplu, self.un, self.ales = True, None, None
        f = self.fisa()
        o = {**im, "cote": True, "format": None, "scara": None, **(f.get("optiuni") or {})}      # cele propuse sau cele alese data trecuta
        for k, b in self.ved.items():
            b.setChecked(k in o["vederi"])
        self.sect.setChecked(bool(o["sectiune"]) and self.desen.drum() is not None)
        self.asc.setChecked(bool(o["ascunse"]))
        self.cote.setChecked(bool(o["cote"]))
        self.format.setCurrentIndex(max(self.format.findData(o["format"]), 0))
        self.scara.setCurrentIndex(max(self.scara.findData(o["scara"]), 0))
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
        if self._umplu:
            return
        o = dict(vederi=[k for k, b in self.ved.items() if b.isChecked()], sectiune=self.sect.isChecked(), ascunse=self.asc.isChecked(),
                 cote=self.cote.isChecked(), format=self.format.currentData(), scara=self.scara.currentData())
        self.doc.fise.setdefault(self._cheie(), {})["optiuni"] = o
        self.doc.modificat = True
        self.reface()

    def _pastreaza(self):
        """Datele din indicator raman in piesa (se salveaza odata cu ea); numele celui care deseneaza, pe calculator."""
        f = {"denumire": self.denumire.text(), "numar": self.numar.text(), "material": self.material.currentText()}
        if self.dens.valoare():
            f["densitate"] = self.dens.valoare()
        f = {**self.fisa(), **f}
        if self.fisa() != f:
            self.doc.fise[self._cheie()] = f
            self.doc.modificat = True
        self.setari.setValue("desenat", self.desenat.text())

    def _eroare(self, e):
        self.mesaj.setText(f"<span style='color:#b3261e'>Desenul nu a putut fi facut: {e}</span>")
        self.a_dxf.setEnabled(False)
        self.a_pdf.setEnabled(False)

    def _fa(self, mana):
        d = self.dens.valoare()
        masa = self.volum / 1e6 * d if d else None
        self.masa.setText(f"{nr(masa, 3)} kg" if masa else "-")
        dwg, info = self.desen.fa(
            vederi=[k for k, b in self.ved.items() if b.isChecked()], sectiune=self.sect.isChecked(), ascunse=self.asc.isChecked(),
            cote=self.cote.isChecked(), format=self.format.currentData(), scara=self.scara.currentData(), adaos=self._adaos(), mana=mana,
            date=dict(denumire=self.denumire.text(), numar=self.numar.text(), material=self.material.currentText(), masa=masa,
                      desenat=self.desenat.text(), data=self.data.text()))
        return dwg, info, Foaie(dwg, info)

    def reface(self):
        self.ceas.stop()
        if self.desen is None:
            return
        W.QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.dwg, self.info, self.foaie = self._fa(False)
        except (EroareSolid, RuntimeError) as e:
            self._eroare(e)
            return
        finally:
            W.QApplication.restoreOverrideCursor()
        if self.un:                              # vederile s-au putut schimba: unealta ramane, cota inceputa nu
            self.un.update(v=None, p=[], m=None, ln=[], semn=[], cer=None)
        self.vizor.arata(self.foaie)
        self._straturi()
        are = [k for k, b in self.ved.items() if b.isChecked() and k != "izo"]
        s = self.info.plansa.sec.get(self.desen.V)
        a_lui = s is not None and s.id is not None
        rupta = self.desen.V in self.info.plansa.rup
        self.sect.setEnabled(self.desen.V in are and self.desen.drum() is not None and not a_lui and not rupta)
        self.sect.setToolTip("" if self.sect.isEnabled() else "In locul ei este sectiunea pe traseul ales" if a_lui else "Vederea are o sectiune partiala" if rupta else "Sectiunea se face numai prin gauri sau alezaje, in vederea \"%s\"" %
                             dt.VEDERI[self.desen.V].text)
        self.a_dxf.setEnabled(True)
        self.a_pdf.setEnabled(True)
        self._scrie_mesaj()

    def _scrie_mesaj(self):
        t = f"Format {self.info.format}, scara {dt.text_scara(self.info.scara)}."
        rau = list(dict.fromkeys(self.info.note))
        if not self.info.incape:
            rau.insert(0, "Vederile nu incap: alegeti alt format sau alta scara.")
        if self.pierdute:
            rau.append(dt.PIERDUTE % self.pierdute)
        self.mesaj.setText(t + "".join(f"<br><span style='color:#b35900'>{x}</span>" for x in rau))
        self._stari()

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
            f(cale, *self._fa(True))             # plansa intreaga, cu cotele puse de mana
        except OSError as e:
            W.QMessageBox.critical(self, "Desen tehnic", f"Desenul nu a putut fi salvat:\n{cale}\n\n{e}")
            return
        self.setari.setValue("dir_desen", os.path.dirname(cale))
        self.mesaj.setText(f"<span style='color:#1b7a3d'>Salvat: {cale}</span>")

    def salveaza_dxf(self, cale=None):
        cale = cale or self._cale("dxf", "Desen DXF (*.dxf)")
        if cale:
            self._scrie(cale, lambda c, dwg, _i, _f: dwg.saveas(c))

    def salveaza_pdf(self, cale=None):
        cale = cale or self._cale("pdf", "PDF (*.pdf)")
        if cale:
            self._scrie(cale, lambda c, _d, _i, foaie: foaie.pdf(c))
