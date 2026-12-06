# -*- coding: utf-8 -*-
"""Documentul PDF "Lista procedurilor" din dxf_manager.py, cu explicatia parametrilor de intrare.

    cd manual
    python make_proceduri.py

Iesire: manual/Proceduri_DXF_Manager.pdf (+ copie in ~/Desktop/DXF_Manager).
Lista se citeste AUTOMAT din program (ast): orice procedura noua apare singura.
Descrierea = docstring-ul din program, altfel DESC din proceduri_text.py.
Parametrii = SPECIAL[procedura][param] din proceduri_text.py, altfel GENERIC[param].
La sfarsit se afiseaza parametrii / procedurile fara explicatie (de completat in proceduri_text.py).
"""
import ast
import os
import re
import shutil
import sys
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageBreak, PageTemplate, Paragraph,
                                Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from proceduri_text import DESC, GENERIC, SPECIAL  # noqa: E402

SRC = os.path.join(REPO, "dxf_manager.py")
OUT = os.path.join(HERE, "Proceduri_DXF_Manager.pdf")
DESKTOP = os.path.join(os.path.expanduser("~"), "Desktop", "DXF_Manager")


def versiune():
    src = open(os.path.join(HERE, "make_manual.py"), encoding="utf-8").read()
    v = {}
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ("VERSIUNE", "DATA"):
            v[n.targets[0].id] = ast.literal_eval(n.value)
    return v["VERSIUNE"], v["DATA"]


VER, DATA = versiune()

# ---------------------------------------------------------------- citirea programului
src = open(SRC, encoding="utf-8").read()
LINES = src.splitlines()
TREE = ast.parse(src)

# sectiunile: comentariile "# ====...==== nume" de la marginea stanga
SECTIONS = []
for i, l in enumerate(LINES, 1):
    m = re.match(r"#\s*={6,}\s*(.+)$", l)
    if m:
        SECTIONS.append((i, m.group(1).strip()))


def section_of(lineno):
    name = "Inceputul programului"
    for ln, nm in SECTIONS:
        if ln < lineno:
            name = nm
    return name


def clean(s):
    return re.sub(r"\s+", " ", (s or "").replace("\u25be", "(sageata)")).strip()


def params_of(f, is_method):
    a = f.args
    args = a.args[1:] if is_method and a.args and a.args[0].arg in ("self", "cls") else a.args[:]
    nd = len(a.args) - len(a.defaults)
    out = []
    for i, x in enumerate(a.args):
        if x not in args:
            continue
        dv = a.defaults[i - nd] if i >= nd else None
        out.append((x.arg, ast.unparse(dv) if dv is not None else ""))
    if a.vararg:
        out.append(("*" + a.vararg.arg, ""))
    for x, dv in zip(a.kwonlyargs, a.kw_defaults):
        out.append((x.arg, ast.unparse(dv) if dv is not None else ""))
    if a.kwarg:
        out.append(("**" + a.kwarg.arg, ""))
    return out


def description(qual, f):
    d = ast.get_docstring(f)
    if d:
        return clean(d)
    if qual in DESC:
        return DESC[qual]
    prev = LINES[f.lineno - 2].strip() if f.lineno >= 2 else ""
    if prev.startswith("#") and not re.match(r"#\s*[-=]{6,}", prev):
        return clean(prev.lstrip("# "))
    return ""


MISSING_P, MISSING_D = [], []


def explain(qual, name):
    base = name.lstrip("*")
    t = SPECIAL.get(qual, {}).get(base) or GENERIC.get(base)
    if name.startswith("**"):
        return t or "parametri cu nume suplimentari (nume = valoare)"
    if name.startswith("*"):
        return t or "valori suplimentare, oricate"
    if base.startswith("_") and not t:
        return "nefolosit (cerut de interfata Tk / matplotlib)"
    if not t:
        MISSING_P.append(f"{qual}.{name}")
        return ""
    return t


procs = []      # (sectiune, clasa sau None, nume, calificat, linie, parametri, descriere)
for n in TREE.body:
    if isinstance(n, ast.FunctionDef):
        q = n.name
        procs.append((section_of(n.lineno), None, n.name, q, n.lineno, params_of(n, False), description(q, n)))
    elif isinstance(n, ast.ClassDef):
        cd = clean(ast.get_docstring(n)) or DESC.get(n.name, "")
        procs.append((section_of(n.lineno), n.name, None, n.name, n.lineno, None, cd))
        for m in n.body:
            if isinstance(m, ast.FunctionDef):
                q = f"{n.name}.{m.name}"
                procs.append((section_of(n.lineno), n.name, m.name, q, m.lineno, params_of(m, True), description(q, m)))
for p in procs:
    if not p[6] and p[2] is not None:
        MISSING_D.append(p[3])

# ---------------------------------------------------------------- PDF
FD = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
pdfmetrics.registerFont(TTFont("Arial", os.path.join(FD, "arial.ttf")))
pdfmetrics.registerFont(TTFont("Arial-Bold", os.path.join(FD, "arialbd.ttf")))
pdfmetrics.registerFont(TTFont("Arial-Italic", os.path.join(FD, "ariali.ttf")))
pdfmetrics.registerFont(TTFont("Consolas", os.path.join(FD, "consola.ttf")))
pdfmetrics.registerFont(TTFont("Consolas-Bold", os.path.join(FD, "consolab.ttf")))
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial-Italic",
                              boldItalic="Arial-Bold")
pdfmetrics.registerFontFamily("Consolas", normal="Consolas", bold="Consolas-Bold", italic="Consolas",
                              boldItalic="Consolas-Bold")

NAVY = colors.HexColor("#1f3b57")
BLUE = colors.HexColor("#1f4e79")
ORANGE = colors.HexColor("#d9731a")
GRID = colors.HexColor("#c9d1da")
HEADBG = colors.HexColor("#e8eef5")

ST = {
    "title": ParagraphStyle("title", fontName="Arial-Bold", fontSize=26, leading=32, textColor=NAVY, alignment=TA_CENTER),
    "sub": ParagraphStyle("sub", fontName="Arial", fontSize=13, leading=18, textColor=BLUE, alignment=TA_CENTER),
    "h1": ParagraphStyle("h1", fontName="Arial-Bold", fontSize=16, leading=20, textColor=NAVY, spaceBefore=6, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="Arial-Bold", fontSize=12.5, leading=16, textColor=ORANGE, spaceBefore=10, spaceAfter=3),
    "body": ParagraphStyle("body", fontName="Arial", fontSize=9.5, leading=13, spaceAfter=4),
    "sig": ParagraphStyle("sig", fontName="Consolas", fontSize=9.2, leading=12, textColor=BLUE),
    "desc": ParagraphStyle("desc", fontName="Arial", fontSize=8.8, leading=11.5, leftIndent=8, spaceAfter=2),
    "cell": ParagraphStyle("cell", fontName="Arial", fontSize=8.2, leading=10),
    "cellc": ParagraphStyle("cellc", fontName="Consolas", fontSize=8.2, leading=10),
    "cellh": ParagraphStyle("cellh", fontName="Arial-Bold", fontSize=8.2, leading=10, textColor=NAVY),
    "toc1": ParagraphStyle("toc1", fontName="Arial", fontSize=10, leading=13),
}


class Doc(BaseDocTemplate):
    def __init__(self, path):
        super().__init__(path, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm, topMargin=1.7 * cm,
                         bottomMargin=1.6 * cm, title=f"DXF Manager v{VER} - Lista procedurilor",
                         author="DXF Manager")
        fr = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="f")
        self.addPageTemplates([PageTemplate("p", [fr], onPage=self.deco)])

    def deco(self, c, d):
        if d.page == 1:
            return
        c.saveState()
        c.setFont("Arial", 8)
        c.setFillColor(colors.grey)
        c.drawString(self.leftMargin, A4[1] - 1.1 * cm, f"DXF Manager v{VER} - Lista procedurilor si parametrii lor")
        c.drawRightString(A4[0] - self.rightMargin, 1.0 * cm, f"pagina {d.page}")
        c.setStrokeColor(GRID)
        c.line(self.leftMargin, A4[1] - 1.25 * cm, A4[0] - self.rightMargin, A4[1] - 1.25 * cm)
        c.restoreState()

    def afterFlowable(self, fl):
        if isinstance(fl, Paragraph) and fl.style.name == "h1":
            key = f"s{id(fl)}"
            self.canv.bookmarkPage(key)
            self.notify("TOCEntry", (0, fl.getPlainText(), self.page, key))


def P(text, st):
    return Paragraph(text, ST[st])


def esc(s):
    return escape(s)


story = []
nf = sum(1 for p in procs if p[2] is not None and p[1] is None)
nm = sum(1 for p in procs if p[2] is not None and p[1] is not None)
nc = sum(1 for p in procs if p[2] is None)
story += [Spacer(1, 5 * cm), P("DXF Manager", "title"), Spacer(1, 0.4 * cm),
          P("Lista procedurilor din program<br/>si explicatia variabilelor de intrare", "sub"), Spacer(1, 1.2 * cm),
          P(f"Versiunea {VER}  -  {DATA}", "sub"), Spacer(1, 0.6 * cm),
          P(f"{nf} functii, {nc} clase cu {nm} metode  -  fisierul dxf_manager.py ({len(LINES)} linii)", "sub"),
          PageBreak()]

story.append(P("Cum se citeste documentul", "h1"))
for t in [
    "Fiecare procedura apare cu <b>numele si parametrii</b> (asa cum sunt scrisi in program), <b>linia</b> din "
    "dxf_manager.py la care incepe, o <b>descriere</b> si un tabel cu <b>variabilele de intrare</b>: numele, "
    "valoarea implicita (daca parametrul se poate omite) si explicatia.",
    "Procedurile sunt grupate pe sectiunile programului, in ordinea din fisier. Clasele (ferestrele programului si "
    "fereastra principala App) apar cu metodele lor; la metode parametrul <font face='Consolas'>self</font> "
    "(obiectul insusi) nu se mai trece.",
    "Documentul se genereaza automat din program (<font face='Consolas'>manual/make_proceduri.py</font>), deci "
    "corespunde exact versiunii de pe prima pagina.",
]:
    story.append(P(t, "body"))
story.append(P("Notatii folosite des", "h2"))
notes = [
    ("primitiva P", "('L', A, B) = segment de la A la B;  ('A', centru, raza, unghi_start, unghi_final, cerc_complet) = arc "
                    "in sens trigonometric (cerc_complet = True la cerc)."),
    ("element g", "dict cu k = 'L' (linie) sau 'A' (arc), s = start, e = final, c = centru, R = raza, ccw = sens "
                  "trigonometric; un lant segs este o lista de astfel de elemente, parcurse in ordine."),
    ("punct", "pereche (x, y) in mm, in coordonatele desenului; unghiurile sunt in grade, de la axa OX, trigonometric."),
    ("entitate", "obiect DXF din biblioteca ezdxf (LINE, ARC, CIRCLE, LWPOLYLINE, DIMENSION, TEXT ...)."),
    ("doc / msp", "desenul DXF deschis si spatiul lui model (unde sunt entitatile)."),
    ("ev", "eveniment de mouse sau tastatura transmis de interfata (matplotlib / Tk)."),
    ("tol, nd", "toleranta de comparare in mm, respectiv numarul de zecimale la rotunjire."),
]
t = Table([[P(f"<b>{esc(a)}</b>", "cell"), P(esc(b), "cell")] for a, b in notes], colWidths=[3.2 * cm, None])
t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, GRID), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                       ("BACKGROUND", (0, 0), (0, -1), HEADBG)]))
story += [t, Spacer(1, 0.4 * cm)]

toc = TableOfContents()
toc.levelStyles = [ST["toc1"]]
story += [P("Cuprins", "h2"), toc, PageBreak()]


def proc_block(p):
    sec, cls, name, qual, ln, params, desc = p
    sig = f"<b>{esc(name)}</b>({esc(', '.join(n + ('=' + d if d else '') for n, d in params))})"
    head = Table([[P(sig, "sig"), P(f"<font color='#888888'>linia {ln}</font>", "cell")]],
                 colWidths=[None, 2.0 * cm])
    head.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.5, GRID), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("LEFTPADDING", (0, 0), (0, 0), 0), ("TOPPADDING", (0, 0), (-1, -1), 4),
                              ("ALIGN", (1, 0), (1, 0), "RIGHT")]))
    parts = [head]
    if desc:
        parts.append(P(esc(desc), "desc"))
    if params:
        rows = [[P("Parametru", "cellh"), P("Implicit", "cellh"), P("Explicatie", "cellh")]]
        for n, d in params:
            ex = explain(qual, n)
            rows.append([P(esc(n), "cellc"), P(esc(d) if d else "-", "cellc"), P(esc(ex) if ex else "-", "cell")])
        tb = Table(rows, colWidths=[3.0 * cm, 2.3 * cm, None], repeatRows=1)
        tb.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, GRID), ("BACKGROUND", (0, 0), (-1, 0), HEADBG),
                                ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
        parts += [Spacer(1, 2), tb]
    else:
        parts.append(P("<i>Fara parametri de intrare.</i>", "desc"))
    parts.append(Spacer(1, 5))
    return KeepTogether(parts) if len(params or ()) <= 12 else parts


cur_sec = None
for p in procs:
    sec, cls, name, qual, ln, params, desc = p
    if sec != cur_sec:
        cur_sec = sec
        title = sec[0].upper() + sec[1:]
        story.append(P(esc(title), "h1"))
    if name is None:            # clasa
        story.append(P(f"Clasa {esc(cls)}  <font size='9' color='#888888'>(linia {ln})</font>", "h2"))
        if desc:
            story.append(P(esc(desc), "body"))
        continue
    b = proc_block(p)
    story += b if isinstance(b, list) else [b]

doc = Doc(OUT)
doc.multiBuild(story)
print(f"Scris: {OUT}  ({nf} functii, {nc} clase, {nm} metode)")
if MISSING_D:
    print(f"Fara descriere ({len(MISSING_D)}):", ", ".join(MISSING_D))
if MISSING_P:
    print(f"Parametri fara explicatie ({len(set(MISSING_P))}):", ", ".join(sorted(set(MISSING_P))))
if os.path.isdir(DESKTOP):
    shutil.copy2(OUT, os.path.join(DESKTOP, os.path.basename(OUT)))
    print("Copiat in", DESKTOP)
