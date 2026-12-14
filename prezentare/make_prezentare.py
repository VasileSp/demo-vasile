# -*- coding: utf-8 -*-
"""Prezentarea PowerPoint a programului DXF Manager (cu animatii si tranzitii).

    python make_prezentare.py

Iesire: Prezentare_DXF_Manager.pptx (aici, in repo -> se sincronizeaza pe GitHub)
        + copie in Desktop\\DXF_Manager (langa program si manual).

Se actualizeaza singura la fiecare versiune:
  - VERSIUNE si DATA sunt citite din manual/make_manual.py;
  - numarul de tutoriale, de verificari DXF si de linii de cod din dxf_manager.py;
  - prezinta doar ce face programul (fara istoricul modificarilor);
  - capturile de ecran sunt cele din manual/img (refacute cu: cd manual && python make_manual.py --imagini).
Dupa o modificare a programului: actualizati manualul, apoi rulati din nou acest script.
Nu editati .pptx de mana - se rescrie la fiecare rulare.
Animatiile si tranzitiile sunt scrise direct in XML (anim.py); merg si in PowerPoint 2007
(tranzitiile noi au varianta de rezerva).
"""
import ast
import os
import shutil
import sys

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anim import Animator  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
IMG = os.path.join(REPO, "manual", "img")
LUCRU = os.path.join(HERE, "_lucru")
OUT = os.path.join(HERE, "Prezentare_DXF_Manager.pptx")
DESKTOP = os.path.join(os.path.expanduser("~"), "Desktop", "DXF_Manager")

# ---------------------------------------------------------------- culori / fonturi
NAVY = "13293D"
BLUE = "1D4E89"
ORANGE = "F28C28"
LIGHT = "F3F5F8"
WHITE = "FFFFFF"
DARK = "222B33"
GRAY = "5B6770"
LINE = "C9D1DA"
ICE = "CFE0F2"
HEAD = "Cambria"
BODY = "Calibri"


# ---------------------------------------------------------------- date din proiect
def citeste_manual():
    src = open(os.path.join(REPO, "manual", "make_manual.py"), encoding="utf-8").read()
    val = {}
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            if n.targets[0].id in ("VERSIUNE", "DATA"):
                val[n.targets[0].id] = ast.literal_eval(n.value)
    return val["VERSIUNE"], val["DATA"]


def citeste_program():
    src = open(os.path.join(REPO, "dxf_manager.py"), encoding="utf-8").read()
    tut, chk = 0, []
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TUTORIALS" for t in n.targets):
            tut = len(n.value.elts)
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "DXF_CHECKS" for t in n.targets):
            chk = ast.literal_eval(n.value)
    return tut, chk, len(src.splitlines())


VER, DATA = citeste_manual()
N_TUT, DXF_CHECKS, N_LINII = citeste_program()


def img(name):
    p = os.path.join(IMG, name + ".png")
    if not os.path.isfile(p):
        sys.exit(f"Lipseste captura {p}\nRefaceti capturile: cd manual && python make_manual.py --imagini")
    return p


def decupaj(name, box, out):
    os.makedirs(LUCRU, exist_ok=True)
    p = os.path.join(LUCRU, out + ".png")
    Image.open(img(name)).crop(box).save(p)
    return p


# ---------------------------------------------------------------- unelte de desen
prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
A = Animator()
NR = [0]


def rgb(h):
    return RGBColor.from_string(h)


def new_slide(dark=False, trans="fade", dur=800):
    s = prs.slides.add_slide(BLANK)
    f = s.background.fill
    f.solid()
    f.fore_color.rgb = rgb(NAVY if dark else LIGHT)
    A.transition(s, trans, dur)
    NR[0] += 1
    return s


def fill_tf(tf, paras, size, color, bold, font, align, anchor, after=0, margin=0.05):
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        if after:
            para.space_after = Pt(after)
        runs = p if isinstance(p, list) else [(p, {})]
        for t, o in runs:
            r = para.add_run()
            r.text = t
            f = r.font
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", False)
            f.color.rgb = rgb(o.get("color", color))
            f.name = o.get("font", font)


def txt(s, x, y, w, h, paras, size=18, color=DARK, bold=False, font=BODY, align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.TOP, after=0, name=None):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    fill_tf(tb.text_frame, paras, size, color, bold, font, align, anchor, after)
    if name:
        tb.name = name
    return tb


def rect(s, x, y, w, h, fill=None, line=None, lw=1.0, shape=MSO_SHAPE.RECTANGLE, radius=None, text=None,
         size=16, color=WHITE, bold=True, font=BODY, align=PP_ALIGN.CENTER):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
    else:
        sh.fill.background()
    if line:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(lw)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    if radius is not None:
        sh.adjustments[0] = radius
    if text is not None:
        fill_tf(sh.text_frame, text, size, color, bold, font, align, MSO_ANCHOR.MIDDLE, margin=0.02)
    return sh


def pic(s, path, x, y, w, h, border=True):
    """Imagine incadrata (proportii pastrate) in dreptunghiul x,y,w,h. Intoarce (forma, (px,py,pw,ph))."""
    iw, ih = Image.open(path).size
    k = min(w / iw, h / ih)
    pw, ph = iw * k, ih * k
    px, py = x + (w - pw) / 2, y + (h - ph) / 2
    p = s.shapes.add_picture(path, Inches(px), Inches(py), Inches(pw), Inches(ph))
    if border:
        p.line.color.rgb = rgb(LINE)
        p.line.width = Pt(1)
    return p, (px, py, pw, ph, k)


def header(s, kicker, title):
    k = txt(s, 0.6, 0.32, 11, 0.4, kicker.upper(), size=13, color=ORANGE, bold=True)
    t = txt(s, 0.6, 0.62, 12.1, 0.8, title, size=32, color=NAVY, bold=True, font=HEAD)
    footer(s)
    A.add(s, k, "fade", trig="with", dur=400)
    A.add(s, t, "fly", trig="with", dur=600, dir="l")
    return t


def footer(s, dark=False):
    c = "8FA3B8" if dark else GRAY
    txt(s, 0.6, 7.02, 6, 0.3, f"DXF Manager  v{VER}", size=10, color=c)
    txt(s, 11.2, 7.02, 1.55, 0.3, str(NR[0]), size=10, color=c, align=PP_ALIGN.RIGHT)


def items(s, x, y, w, rows, size=17, gap=0.62, dur=400):
    """Randuri 'eticheta  descriere' cu punct portocaliu; apar unul dupa altul."""
    for lab, desc in rows:
        d = rect(s, x, y + 0.11 * size / 17, 0.15, 0.15, fill=ORANGE, shape=MSO_SHAPE.OVAL)
        t = txt(s, x + 0.28, y - 0.04, w - 0.28, gap,
                [[(lab, {"bold": True, "color": NAVY}), ("   " + desc, {})]] if desc else [[(lab, {"bold": True, "color": NAVY})]],
                size=size)
        A.add(s, d, "zoom", trig="after", dur=250)
        A.add(s, t, "rise", trig="with", dur=dur)
        y += gap
    return y


def marker(s, x, y, n, d=0.42, fill=ORANGE):
    return rect(s, x - d / 2, y - d / 2, d, d, fill=fill, line=WHITE, lw=1.5, shape=MSO_SHAPE.OVAL,
                text=str(n), size=15)


def caption(s, x, y, w, text, size=14):
    return txt(s, x, y, w, 0.35, text, size=size, color=GRAY, align=PP_ALIGN.CENTER)


def note(s, text):
    s.notes_slide.notes_text_frame.text = text


# ================================================================ 1. titlu
s = new_slide(dark=True, trans="fade", dur=1000)
k = txt(s, 0.7, 1.55, 5.8, 0.4, "MINI-CAD PENTRU ATELIER", size=15, color=ORANGE, bold=True)
t = txt(s, 0.7, 1.95, 6.0, 1.2, "DXF Manager", size=60, color=WHITE, bold=True, font=HEAD)
sub = txt(s, 0.7, 3.2, 5.6, 1.6,
          "Desen si cotare DXF, baza de desene, documentatie PDF si programe CNC - intr-un singur program.",
          size=21, color=ICE)
chip = rect(s, 0.7, 5.0, 3.9, 0.55, fill=ORANGE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5,
            text=f"Versiunea {VER}   |   {DATA}", size=16, color=NAVY)
p, _ = pic(s, img("fereastra"), 6.75, 1.35, 6.0, 4.6, border=False)
p.line.color.rgb = rgb(ORANGE)
p.line.width = Pt(2)
footer(s, dark=True)
A.add(s, k, "fade", trig="with", dur=500)
A.add(s, t, "fly", trig="with", dur=800, dir="l")
A.add(s, p, "fly", trig="with", dur=900, dir="r")
A.add(s, sub, "fade", trig="after", dur=700)
A.add(s, chip, "zoom", trig="after", dur=500)
note(s, "DXF Manager: program scris in Python pentru desenele de atelier - de la schita pana la programul CNC.")

# ================================================================ 2. ce face
s = new_slide(trans="push")
header(s, "Pe scurt", "Ce face programul")
CARDS = [
    ("Desenare si modificare", "Linii, arce, cercuri, poligoane, canale; trim, offset, racordare, oglindire, rotire."),
    ("Cotare", "Cote orizontale, verticale, aliniate, diametre, raze, unghiuri; tolerante ISO."),
    ("Pozitionare", "Coincidenta, Paralel, Perpendicular: piesa se aseaza dupa un punct sau o latura."),
    ("Tehnologie", "Filete puse pe desen, tabel de gauri, roti dintate, alezaj cu pana."),
    ("Baza de desene", "Cod, denumire, destinatie; cautare, export PDF, nota de comanda."),
    ("Programe CNC", "Postprocesor Fidia (G-code) si Fermat WFT 13 (Heidenhain TNC 640): gaurire, contur, pocket."),
]
for i, (tt, dd) in enumerate(CARDS):
    x = 0.6 + (i % 3) * 4.1
    y = 1.65 + (i // 3) * 2.65
    c = rect(s, x, y, 3.85, 2.4, fill=WHITE, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06)
    m = marker(s, x + 0.65, y + 0.62, f"{i + 1:02d}", d=0.7, fill=NAVY if i % 2 else ORANGE)
    a = txt(s, x + 1.15, y + 0.35, 2.6, 0.6, tt, size=19, color=NAVY, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    b = txt(s, x + 0.3, y + 1.12, 3.3, 1.2, dd, size=14, color=GRAY)
    A.add(s, c, "zoom", trig="after", dur=400)
    A.add(s, m, "growturn", trig="with", dur=500)
    A.add(s, a, "fade", trig="with", dur=500)
    A.add(s, b, "fade", trig="with", dur=600)

# ================================================================ 3. fereastra
s = new_slide(trans="fade")
header(s, "Interfata", "Fereastra programului")
p, (px, py, pw, ph, k) = pic(s, img("fereastra"), 0.6, 1.55, 8.9, 5.35)
A.add(s, p, "fade", trig="after", dur=600)
REG = [  # (regiune in pixeli pe captura, pozitia markerului, eticheta, descriere)
    ((4, 2, 1496, 184), (1440, 172), "Bara de unelte",
     "4 randuri: Fisier, Desenare, Cotare, Modificare, Masina, Macro, Pozitionare, Tehnologie, Ajutor."),
    ((2, 190, 1498, 224), (330, 207), "Randul 4",
     "Orto, Agatare, Grila, Axe, Cote, Constructie, Profil, zecimale."),
    ((2, 228, 604, 872), (300, 560), "Panoul din stanga",
     "Baza desene sau Postprocesor; se ascunde din butoanele de deasupra desenului."),
    ((610, 228, 1498, 872), (660, 470), "Desenul",
     "Zoom cu rotita, mutare, agatare pe puncte; originea 0;0 marcata."),
    ((2, 874, 1498, 899), (1300, 886), "Bara de stare",
     "Indicatia pasului curent si coordonatele cursorului."),
]
ly = 1.6
for i, (box, mk, lab, desc) in enumerate(REG):
    x0, y0, x1, y1 = box
    r = rect(s, px + x0 * k, py + y0 * k, (x1 - x0) * k, (y1 - y0) * k, line=ORANGE, lw=2.25)
    m = marker(s, px + mk[0] * k, py + mk[1] * k, i + 1, d=0.4)
    lm = marker(s, 9.95, ly + 0.2, i + 1, d=0.4)
    lt = txt(s, 10.3, ly - 0.03, 2.85, 1.05, [[(lab, {"bold": True, "color": NAVY, "size": 15})], desc],
             size=12, color=GRAY)
    A.add(s, r, "wipe", trig="after", dur=450, dir="l")
    A.add(s, m, "zoom", trig="with", dur=350)
    A.add(s, lm, "zoom", trig="with", dur=350)
    A.add(s, lt, "rise", trig="with", dur=450)
    ly += 1.05

# ================================================================ 4. bara de unelte
s = new_slide(trans="wipe")
header(s, "Interfata", "Bara de unelte - totul la un click")
p, _ = pic(s, img("bara"), 0.6, 1.6, 12.1, 1.85)
A.add(s, p, "wipe", trig="after", dur=800, dir="l")
items(s, 0.7, 3.85, 12.0, [
    ("Randul 1", "Fisier (Deschide, Nou, Salveaza, In baza), Vizualizare, Masina, Macro, Pozitionare"),
    ("Randul 2", "Desenare (Punct ... Poligon) si Cotare (Orizontala ... Editeaza cota)"),
    ("Randul 3", "Modificare (Trim / Separare ... ↶ Anuleaza), Tehnologie (Filet, Tolerante), Ajutor (Tutoriale, Manual)"),
    ("Randul 4", "Orto F8, Agatare F3, Grila F7, Axe, Cote, Constructie, Profil, zecimale"),
    ("Sageata ▾", "langa un buton deschide variantele lui (ex. Paralel / Perpendicular, Cerc, Canal)"),
], size=16, gap=0.56)

# ================================================================ 5. desenare
s = new_slide(trans="push")
header(s, "Desenare", "Desen precis: mouse sau coordonate")
items(s, 0.7, 1.75, 6.6, [
    ("Punct, Linie, Polilinie", "click pe desen sau coordonate tastate"),
    ("Dreptunghi, Cerc, Arc 3p", "cercul are variante (tangent la 2 linii, la 2 cercuri ...)"),
    ("Tangenta, Bisectoare", "tangente la cercuri, bisectoarea unghiului"),
    ("Canal, Poligon", "canale drepte sau pe cerc; poligon regulat"),
    ("Calcule in campuri", "12,5+3*2   sqrt(2)   cos(30)*40   pi*20"),
    ("Agatare F3", "capete, mijloace, centre, intersectii, tangente; originea 0;0 are prioritate"),
], size=16, gap=0.78)
p, (px, py, pw, ph, k) = pic(s, img("ex2_flansa"), 7.7, 1.55, 5.0, 5.0)
A.add(s, p, "zoom", trig="with", dur=900)
c = caption(s, 7.7, 6.6, 5.0, "Flansa din exemplul 2 al manualului")
A.add(s, c, "fade", trig="with", dur=600)

# ================================================================ 5b. caseta de langa cursor
s = new_slide(trans="wipe")
header(s, "Desenare", "Valorile apar langa cursor")
p, (px, py, pw, ph, k) = pic(s, img("caseta"), 0.6, 1.55, 6.9, 5.2)
A.add(s, p, "fade", trig="after", dur=700)
items(s, 7.9, 1.75, 4.9, [
    ("Urmaresc mouse-ul", "X/Y, lungime si unghi, latime si inaltime, raza si diametru"),
    ("Tastati direct", "cifrele intra in campul curent, fara click"),
    ("Valoare fixata", "campul tastat devine portocaliu; mouse-ul da restul"),
    ("Tab / Enter / Esc", "campul urmator / gata / renunta"),
    ("Scriere clasica", "@60;0   @40<90   C   d20  merg in orice camp"),
], size=16, gap=0.95)

# ================================================================ 6. modificare
s = new_slide(trans="fade")
header(s, "Modificare", "Unelte de modificare")
t = txt(s, 0.6, 1.45, 12.1, 0.5,
        "Trim  ·  Separare / Inchidere profil  ·  Prelungire  ·  Intersectie  ·  Offset  ·  Uneste  ·  Racordare  ·  "
        "Tesire  ·  Oglindire  ·  Rotire  ·  Rotire-copiere  ·  Translatie  ·  Sterge  ·  ↶ Anuleaza (Ctrl+Z)",
        size=15, color=BLUE, bold=True, align=PP_ALIGN.CENTER)
A.add(s, t, "fade", trig="after", dur=500)
for i, (nm, cap) in enumerate([("ex2c_tangente", "Cercuri tangente"), ("ex2d_offset", "Offset (copii paralele)"),
                               ("ex2e_prelungire", "Prelungire pana la limita"), ("ex2g_oglindire", "Oglindire")]):
    x = 0.6 + i * 3.1
    p, _ = pic(s, img(nm), x, 2.2, 2.85, 3.9)
    c = caption(s, x, 6.2, 2.85, cap)
    A.add(s, p, "rise", trig="after", dur=500)
    A.add(s, c, "fade", trig="with", dur=500)

# ================================================================ 7. proprietati la mouse
s = new_slide(trans="push")
header(s, "Agatare si proprietati", "Programul arata ce este sub mouse")
p, (px, py, pw, ph, k) = pic(s, img("agatare_tan"), 0.6, 1.6, 7.0, 5.1)
A.add(s, p, "fade", trig="after", dur=600)
items(s, 8.0, 1.8, 4.8, [
    ("Linie", "inceput, sfarsit, unghi fata de OX, lungime"),
    ("Cerc / arc", "centrul X;Y si diametrul"),
    ("Agatare", "marcajul arata tipul punctului: Cap, Mij, Cen, Int, Tan, Orig"),
    ("Originea", "in preajma lui 0;0 originea are prioritate"),
    ("Constructie", "linii ajutatoare pentru desen"),
], size=16, gap=0.95)

# ================================================================ 8. cotare
s = new_slide(trans="fade")
header(s, "Cotare", "Cote si tolerante")
p1, _ = pic(s, img("ex1_placa"), 0.6, 1.6, 5.6, 4.6)
p2, _ = pic(s, img("tolerante"), 6.5, 1.6, 3.4, 4.6)
c1 = caption(s, 0.6, 6.3, 5.6, "Placa cotata: orizontala, verticala, diametru, raza")
c2 = caption(s, 6.5, 6.3, 3.4, "Calculator tolerante ISO 286")
A.add(s, p1, "fade", trig="after", dur=600)
A.add(s, c1, "fade", trig="with", dur=600)
A.add(s, p2, "fly", trig="after", dur=600, dir="r")
A.add(s, c2, "fade", trig="with", dur=600)
items(s, 10.2, 1.8, 2.9, [
    ("Orizontala", ""), ("Verticala", ""), ("Aliniata", ""), ("Diametru", ""), ("Raza", ""), ("Unghiulara", ""),
    ("Editeaza cota", ""), ("Zecimale", "")], size=16, gap=0.55)

# ================================================================ 8b. intindere cu puncte fixe
def desen_intindere():
    """Placa 100 x 50 cu punct fix in coltul din dreapta, comprimata la 70 prin tragerea capatului cotei."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.2, 4.4), dpi=150)
    ax.plot([0, 100, 100, 0, 0], [0, 0, 50, 50, 0], color="#8a96a3", lw=1.6, ls=(0, (5, 3)))
    ax.fill([30, 100, 100, 30], [0, 0, 50, 50], color="#dbe9f7")
    ax.plot([30, 100, 100, 30, 30], [0, 0, 50, 50, 0], color="#13293D", lw=2.4)
    ax.annotate("", xy=(30, 25), xytext=(0, 25), arrowprops=dict(arrowstyle="->", color="#e8590c", lw=2.2))
    ax.plot([100], [0], marker="^", ms=18, mfc="#ff8a00", mec="#5a2a00", mew=1.4, ls="none")
    ax.text(100, -9, "punct fix", ha="center", va="top", fontsize=12, color="#5a2a00")
    for x_ in (30, 100):
        ax.plot([x_, x_], [0, -22], color="#2f6fb5", lw=0.9)
    ax.annotate("", xy=(30, -19), xytext=(100, -19), arrowprops=dict(arrowstyle="<->", color="#2f6fb5", lw=1.4))
    ax.text(65, -17, "70", ha="center", va="bottom", fontsize=15, color="#2f6fb5", fontweight="bold")
    ax.text(30, 53, "100 -> 70", ha="left", va="bottom", fontsize=12, color="#8a96a3")
    ax.set_xlim(-8, 112)
    ax.set_ylim(-30, 62)
    ax.set_aspect("equal")
    ax.axis("off")
    os.makedirs(LUCRU, exist_ok=True)
    out = os.path.join(LUCRU, "intindere.png")
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


s = new_slide(trans="push")
header(s, "Intindere / comprimare", "Trageti capatul cotei - piesa urmeaza")
p_, _ = pic(s, desen_intindere(), 0.6, 1.6, 6.4, 4.6)
A.add(s, p_, "fade", trig="after", dur=700)
c_ = caption(s, 0.6, 6.3, 6.4, "Coltul fix ramane; se muta latura din stanga")
A.add(s, c_, "fade", trig="with", dur=500)
items(s, 7.4, 1.75, 5.4, [
    ("Dublu-click pe cota", "valoarea pe desen; sageata stanga / dreapta = partea care se muta, fara = simetric"),
    ("Trageti capatul cotei", "cu Editeaza cota: piesa se redeseneaza real cand opriti mouse-ul"),
    ("Valoare exacta", "in caseta de langa cursor + Enter, sau agatat pe un punct"),
    ("Puncte fixe", "▾ langa Editeaza cota: triunghi portocaliu, salvat in DXF"),
    ("Raman pe loc", "si la Paralel, rotire, mutare: piesa se roteste in jurul punctului fix"),
], size=15, gap=0.98)

# ================================================================ 8c. forta de stantare + centrul de presiune
def desen_forta():
    """Placa 100 x 50 cu gaura Ø20: centrul de presiune calculat de program (cut_center), desenat cu matplotlib."""
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sys.path.insert(0, REPO)
    import dxf_manager as M
    prims = [("L", (0, 0), (100, 0)), ("L", (100, 0), (100, 50)), ("L", (100, 50), (0, 50)), ("L", (0, 50), (0, 0)),
             ("A", (30, 25), 10.0, 0.0, 360.0, True)]
    cx, cy, L = M.cut_center(prims)
    fig, ax = plt.subplots(figsize=(7.2, 4.4), dpi=150)
    ax.fill([0, 100, 100, 0], [0, 0, 50, 50], color="#dbe9f7")
    ax.plot([0, 100, 100, 0, 0], [0, 0, 50, 50, 0], color="#13293D", lw=2.4)
    t = [i * 2 * math.pi / 120 for i in range(121)]
    ax.fill([30 + 10 * math.cos(v) for v in t], [25 + 10 * math.sin(v) for v in t], color="white")
    ax.plot([30 + 10 * math.cos(v) for v in t], [25 + 10 * math.sin(v) for v in t], color="#13293D", lw=2.4)
    ax.plot([50], [25], marker="+", ms=14, mec="#8a96a3", mew=1.4)
    ax.text(56, 16, "mijlocul placii", ha="left", va="top", fontsize=10, color="#8a96a3")
    ax.plot([cx], [cy], marker="o", ms=17, mfc="white", mec="#d9480f", mew=2.2)
    ax.plot([cx], [cy], marker="+", ms=28, mec="#d9480f", mew=1.8)
    ax.annotate(f"Centrul de presiune\nX = {cx:.3f}   Y = {cy:.3f}".replace(".", ","), (cx, cy), xytext=(40, 30),
                textcoords="offset points", fontsize=11, color="white", fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.35", fc="#d9480f", ec="none"),
                arrowprops=dict(arrowstyle="-", color="#d9480f", lw=1.4))
    ax.set_xlim(-8, 112)
    ax.set_ylim(-8, 62)
    ax.set_aspect("equal")
    ax.axis("off")
    os.makedirs(LUCRU, exist_ok=True)
    out = os.path.join(LUCRU, "forta_cp.png")
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


s = new_slide(trans="push")
header(s, "Forta de stantare", "Forta, presa si centrul de presiune")
p_, _ = pic(s, desen_forta(), 0.6, 1.6, 6.4, 4.4)
A.add(s, p_, "fade", trig="after", dur=700)
c_ = caption(s, 0.6, 6.15, 6.4, "Gaura trage centrul de presiune spre ea: acolo vine axa presei")
A.add(s, c_, "fade", trig="with", dur=500)
items(s, 7.4, 1.75, 5.4, [
    ("Selectati contururile", "click = tot conturul, Ctrl+click = un element; totul se reface singur"),
    ("Tabel pe contururi", "tip, lungime, centrul fiecaruia, forta; randul TOTAL"),
    ("Rezultate", "F = L x s x tau_f, extragere ke x F, presa 1,3 x (F + Fe), in kN si tf"),
    ("Centrul de presiune", "media ponderata cu lungimile, aratat pe desen"),
    ("Copiaza tabelul", "se lipeste direct in Excel"),
], size=15, gap=0.98)

# ================================================================ 9. pozitionare
s = new_slide(trans="push")
header(s, "Pozitionare", "Aseaza piesa unde trebuie")
p, _ = pic(s, img("ex2j_coincidenta"), 0.6, 1.6, 5.8, 4.7)
A.add(s, p, "fade", trig="after", dur=600)
c = caption(s, 0.6, 6.4, 5.8, "Coincidenta: piesa se muta cu punctul ales in tinta")
A.add(s, c, "fade", trig="with", dur=500)
items(s, 6.9, 1.75, 5.9, [
    ("Coincidenta", "un punct al piesei (capat, centru sau un Punct desenat in ea) ajunge in tinta, "
                    "de ex. in originea 0;0 - piesa se muta intreaga"),
    ("Paralel", "o latura devine paralela cu alta; un profil din interiorul altui contur se roteste intreg"),
    ("Perpendicular", "linia aleasa se roteste in jurul intersectiei pana devine perpendiculara"),
    ("Rotire, Translatie", "cu unghi sau deplasare exacta, cu previzualizare"),
], size=16, gap=1.15)

# ================================================================ 10. macro
s = new_slide(trans="fade")
header(s, "Macro", "Piese complete din cateva valori")
for i, (nm, cap) in enumerate([("roata", "Roata dintata cu tabelul datelor"),
                               ("alezaj_pana", "Alezaj cu canal de pana"),
                               ("coordonate", "Desen din coordonate")]):
    w = [6.2, 3.0, 2.45][i]
    x = [0.6, 7.05, 10.3][i]
    p, _ = pic(s, img(nm), x, 2.0, w, 3.7)
    c = caption(s, x, 5.9, w, cap)
    A.add(s, p, "rise", trig="after", dur=550)
    A.add(s, c, "fade", trig="with", dur=500)

# ================================================================ 11. tehnologie
s = new_slide(trans="push")
header(s, "Tehnologie", "Filete si tabel de gauri")
p1, _ = pic(s, img("filet"), 0.6, 1.6, 5.9, 4.3)
p2, _ = pic(s, img("tabel_gauri"), 6.85, 1.6, 5.9, 4.3)
A.add(s, p1, "fly", trig="after", dur=600, dir="l")
A.add(s, p2, "fly", trig="with", dur=600, dir="r")
b = txt(s, 0.6, 6.2, 12.1, 0.75,
        ["Filetul ales se pune pe desen cu mouse-ul sau pe punctele alese dintr-o fereastra.",
         "Tabelul de gauri numeroteaza gaurile fata de origine; la cercuri concentrice se ia doar cel interior."],
        size=15, color=GRAY, align=PP_ALIGN.CENTER)
A.add(s, b, "fade", trig="after", dur=700)

# ================================================================ 12. baza de desene
s = new_slide(trans="fade")
header(s, "Baza de desene", "Toate desenele intr-un singur loc")
p, _ = pic(s, decupaj("fereastra", (0, 228, 604, 872), "panou_baza"), 0.6, 1.55, 5.2, 5.4)
A.add(s, p, "wipe", trig="after", dur=700, dir="b")
items(s, 6.3, 1.8, 6.5, [
    ("Fisa desenului", "cod, denumire, destinatie, descriere"),
    ("Cautare", "in toate campurile sau intr-unul anume"),
    ("Export PDF", "desenele selectate, cu cote, gata de tiparit"),
    ("Nota de comanda", "lista pieselor pentru atelier"),
    ("In baza", "desenul curent se salveaza direct in baza"),
    ("Sincronizare", "baza si desenele merg pe GitHub, intre calculatoare"),
], size=17, gap=0.82)

# ================================================================ 13. verificare / curatare DXF
s = new_slide(trans="push")
header(s, "DXF importat", "Verificare DXF si Curatare DXF")
rep_ = [c for c in DXF_CHECKS if c[2]]
sem_ = [c for c in DXF_CHECKS if not c[2]]
b1 = rect(s, 0.6, 1.65, 3.6, 1.35, fill=NAVY, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12,
          text=[[("Verificare DXF", {"size": 22, "bold": True})],
                [(f"{len(DXF_CHECKS)} verificari, aratate pe desen", {"size": 14, "bold": False})]])
ar = rect(s, 4.35, 2.05, 0.9, 0.55, fill=BLUE, shape=MSO_SHAPE.RIGHT_ARROW)
b2 = rect(s, 5.4, 1.65, 3.6, 1.35, fill=ORANGE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12, color=NAVY,
          text=[[("Curatare DXF", {"size": 22, "bold": True})],
                [(f"{len(rep_)} probleme reparate automat", {"size": 14, "bold": False})]])
b3 = rect(s, 9.4, 1.65, 3.35, 1.35, fill=WHITE, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12,
          color=NAVY, text=[[("Ctrl+Z", {"size": 22, "bold": True})],
                             [("toata curatarea = o singura operatie", {"size": 13, "bold": False})]])
A.add(s, b1, "zoom", trig="after", dur=500)
A.add(s, ar, "wipe", trig="after", dur=400, dir="l")
A.add(s, b2, "zoom", trig="after", dur=500)
A.add(s, b3, "fade", trig="after", dur=500)
lst = rect(s, 0.6, 3.3, 8.4, 2.0, fill=WHITE, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.04)
A.add(s, lst, "fade", trig="after", dur=400)
half = (len(rep_) + 1) // 2
for j, grp in enumerate((rep_[:half], rep_[half:])):
    t = txt(s, 0.8 + j * 4.15, 3.45, 4.0, 3.3,
            [[("✔ ", {"color": ORANGE, "bold": True}), (c[1].split(" (")[0].split(":")[0], {})] for c in grp],
            size=13, color=DARK, after=5)
    A.add(s, t, "rise", trig="after" if j == 0 else "with", dur=600)
t = txt(s, 9.4, 3.3, 3.35, 3.55,
        [[("Doar semnalate:", {"bold": True, "color": NAVY})]] +
        [[("• " + c[1].split(" (")[0], {})] for c in sem_] +
        [[("Gol maxim intre capete: implicit 0,01 mm", {"italic": True, "color": GRAY})]],
        size=13, color=DARK, after=5)
A.add(s, t, "fade", trig="after", dur=600)
items(s, 0.7, 5.6, 8.3, [
    ("Verificare", "click pe o problema = elementele ei se coloreaza pe desen"),
    ("Curatare", "bifati ce se repara, apoi Curata problemele bifate"),
], size=15, gap=0.55)
note(s, "Butoanele sunt deasupra desenului, in dreapta. Click pe o problema = se coloreaza pe desen.")

# ================================================================ 13b. desene PLD (Kovoprog / AGIEVision)
def desen_pld():
    """Exemplul exemplu_kovoprog.pld convertit de program, desenat cu matplotlib (in _lucru)."""
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sys.path.insert(0, REPO)
    import dxf_manager as M
    doc, _ = M.pld_doc(os.path.join(REPO, M.PLD_EXAMPLE))
    fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=150)
    for e in doc.modelspace():
        aux = e.dxf.layer == M.PLD_AUX_LAYER
        kw = dict(color="#8a96a3" if aux else "#13293D", lw=1.4 if aux else 2.2, ls=(0, (5, 3)) if aux else "-")
        if e.dxftype() == "LINE":
            ax.plot([e.dxf.start.x, e.dxf.end.x], [e.dxf.start.y, e.dxf.end.y], **kw)
        else:
            c, r = e.dxf.center, e.dxf.radius
            a0, a1 = (0.0, 360.0) if e.dxftype() == "CIRCLE" else (e.dxf.start_angle, e.dxf.end_angle)
            if a1 < a0:
                a1 += 360.0
            t = [math.radians(a0 + (a1 - a0) * i / 120) for i in range(121)]
            ax.plot([c.x + r * math.cos(v) for v in t], [c.y + r * math.sin(v) for v in t], **kw)
    ax.set_aspect("equal")
    ax.axis("off")
    os.makedirs(LUCRU, exist_ok=True)
    out = os.path.join(LUCRU, "pld_exemplu.png")
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


s = new_slide(trans="push")
header(s, "Electroeroziune cu fir", "Desene PLD (Kovoprog / AGIEVision)")
f1 = rect(s, 0.6, 1.65, 2.6, 1.0, fill=WHITE, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12,
          color=NAVY, text=[[("fisier .pld", {"size": 20, "bold": True})]])
a1 = rect(s, 3.35, 1.88, 0.8, 0.5, fill=BLUE, shape=MSO_SHAPE.RIGHT_ARROW)
f2 = rect(s, 4.3, 1.65, 2.9, 1.0, fill=NAVY, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12,
          text=[[("DXF Manager", {"size": 20, "bold": True})]])
a2 = rect(s, 7.35, 1.88, 0.8, 0.5, fill=BLUE, shape=MSO_SHAPE.RIGHT_ARROW)
f3 = rect(s, 8.3, 1.65, 4.45, 1.0, fill=ORANGE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12, color=NAVY,
          text=[[("linii si arce DXF exacte", {"size": 20, "bold": True})]])
for sh_, ef_ in ((f1, "zoom"), (a1, "wipe"), (f2, "zoom"), (a2, "wipe"), (f3, "zoom")):
    A.add(s, sh_, ef_, trig="after", dur=450, **({"dir": "l"} if ef_ == "wipe" else {}))
p_, _ = pic(s, desen_pld(), 0.6, 3.0, 6.6, 3.8)
A.add(s, p_, "fade", trig="after", dur=700)
items(s, 7.5, 3.15, 5.3, [
    ("Deschide", "fisierele .pld se deschid direct, ca un DXF"),
    ("Valori exacte", "coordonate, centre si raze din fisier"),
    ("Auxiliare", "cercuri / arce ajutatoare punctat, strat AUXILIAR"),
    ("Un folder intreg", "Conversie PLD -> DXF, si in subfoldere"),
    ("Nimic suprascris", "DXF existent -> nume_pld.dxf; raport la final"),
], size=15, gap=0.68)
note(s, "Desenele masinii de electroeroziune se deschid fara programul masinii. Conversia in masa: sageata de "
        "langa Salveaza -> Conversie PLD -> DXF.")

# ================================================================ 14. postprocesor - gaurire
s = new_slide(trans="push")
header(s, "Postprocesor CNC", "Program de gaurire din tabelul de gauri")
p1, _ = pic(s, img("postprocesor_tab"), 0.6, 1.6, 4.9, 5.1)
p2, _ = pic(s, img("gaurire_dialog"), 5.8, 1.6, 7.0, 4.0)
A.add(s, p1, "fade", trig="after", dur=600)
A.add(s, p2, "fly", trig="after", dur=700, dir="r")
items(s, 5.9, 5.75, 6.9, [
    ("Cicluri G82-G86", "gaurire, gaurire adanca, tarodare, alezare; scule si regimuri calculate"),
    ("Doua masini", "Fidia (G-code .nc) sau Fermat WFT 13 orizontala (TNC 640 Klartext .H, cicluri 200-207)"),
], size=15, gap=0.5)

# ================================================================ 14. frezare
s = new_slide(trans="fade")
header(s, "Postprocesor CNC", "Frezare: contur, pocket, trocoidal")
for i, (nm, cap) in enumerate([("frezare_traseu", "Contur exterior cu intrare"),
                               ("pocket", "Pocket (buzunar) cu insule"),
                               ("trocoidal", "Canal trocoidal")]):
    x = 0.6 + i * 4.1
    p, _ = pic(s, img(nm), x, 1.7, 3.85, 3.6)
    c = caption(s, x, 5.4, 3.85, cap, size=15)
    A.add(s, p, "zoom", trig="after", dur=600)
    A.add(s, c, "fade", trig="with", dur=500)
b = txt(s, 0.6, 6.0, 12.1, 0.8,
        "Traseul se calculeaza din semifabricat, zona de lucru si punctul de intrare; programul generat se vede si se copiaza.",
        size=15, color=GRAY, align=PP_ALIGN.CENTER)
A.add(s, b, "fade", trig="after", dur=600)

# ================================================================ 14b. simulator 3D
s = new_slide(trans="fade")
header(s, "Postprocesor CNC", "Simulator 3D: programul verificat inainte de masina")
p, _ = pic(s, img("simulator_fidia"), 0.5, 1.6, 8.2, 4.75)
A.add(s, p, "zoom", trig="after", dur=700)
items(s, 8.95, 1.7, 4.1, [
    ("Un buton", "Simulator 3D: programul, sculele si piesa trec direct in browser"),
    ("Masina gantry", "masa fixa, portal pe ghidaje X, carucior Y, berbec Z; materialul se ia pe masura ce merge scula"),
    ("Pe blocuri", "rulare 1x-500x, bloc cu bloc, salt la orice linie, timp de prelucrare"),
    ("Alarme", "rapid in material, ax oprit, I J gresite, gaura strapunsa, curse"),
], size=14, gap=0.62)
c = caption(s, 0.5, 6.45, 8.2, "Fermat WFT 13: programul cu BLK FORM se simuleaza imediat in simulatorul Fermat")
A.add(s, c, "fade", trig="after", dur=500)

# ================================================================ 14c. directive 3D
s = new_slide(trans="fade")
header(s, "Postprocesor CNC", "Directive 3D: piesa ceruta -> program -> verificare")
p, _ = pic(s, img("directive_desen"), 0.5, 1.6, 6.1, 3.9)
A.add(s, p, "zoom", trig="after", dur=600)
p2, _ = pic(s, img("simulator_abateri"), 6.8, 1.6, 6.0, 3.5)
A.add(s, p2, "fade", trig="after", dur=600)
items(s, 0.6, 5.65, 12.2, [
    ("Pe desen", "Extrudare piesa, Buzunar, Gauri (filet, H7, lamaj, tesitura) - salvate in DXF"),
    ("Vizualizare 3D", "piesa ceruta direct in fereastra Directive 3D, rotita cu mouse-ul"),
    ("Operatii automate", "planare, buzunare (si deschise spre margine), gaurire, alezare, tarodare, contur"),
    ("Abateri", "simulatorul coloreaza materialul ramas (galben) si taiat in plus (rosu)"),
], size=13, gap=0.36)

# ================================================================ 14c2. bride
s = new_slide(trans="fade")
header(s, "Postprocesor CNC", "Bride: zone de interdictie ocolite automat")
p, _ = pic(s, img("bride_desen"), 0.5, 1.6, 5.6, 3.6)
A.add(s, p, "zoom", trig="after", dur=600)
p2, _ = pic(s, img("simulator_bride"), 6.4, 1.6, 6.4, 3.7)
A.add(s, p2, "fade", trig="after", dur=600)
items(s, 0.6, 5.6, 12.2, [
    ("Brida", "dreptunghi + inaltime peste Z0, plasata cu click pe desen"),
    ("Program", "Z siguranta peste bride, gauri de sub brida scoase, frezarile urca peste zona"),
    ("Simulator", "bride rosii, alarma COLIZIUNE cu BRIDA"),
], size=13, gap=0.42)

# ================================================================ 14d. sectiune pe traseu
s = new_slide(trans="fade")
header(s, "Desen tehnic", "Sectiune pe traseu ales, din directivele 3D")
p, _ = pic(s, img("sectiune_desen"), 0.5, 1.6, 7.6, 4.6)
A.add(s, p, "zoom", trig="after", dur=600)
items(s, 8.4, 2.0, 4.5, [
    ("Traseu", "linie sau polilinie peste piesa"),
    ("A-A", "contur, hasura, cote adancimi din Z0"),
    ("Exact", "intersectii cu liniile si arcele reale; varf de burghiu conic"),
    ("In desen", "apare in PDF si la nota de comanda"),
], size=14, gap=0.85)

# ================================================================ 15. tutoriale si manual
s = new_slide(trans="push")
header(s, "Ajutor", "Tutoriale animate si manual PDF")
p, _ = pic(s, img("tutoriale"), 0.6, 1.6, 7.4, 4.6)
A.add(s, p, "fade", trig="after", dur=600)
stats = [(str(N_TUT), "tutoriale cu demonstratie pe desen"),
         (str(len(DXF_CHECKS)), "verificari pentru DXF-urile importate"),
         (f"{N_LINII:,}".replace(",", "."), "linii de program Python")]
for i, (big, small) in enumerate(stats):
    y = 1.6 + i * 1.55
    a = txt(s, 8.4, y, 4.4, 0.85, big, size=48, color=ORANGE, bold=True, font=HEAD)
    b = txt(s, 8.45, y + 0.85, 4.4, 0.5, small, size=15, color=GRAY)
    A.add(s, a, "zoom", trig="after", dur=500)
    A.add(s, b, "fade", trig="with", dur=500)
c = caption(s, 0.6, 6.3, 7.4, "Pasii se executa singuri pe desen si sunt cititi cu voce; manualul PDF din buton")
A.add(s, c, "fade", trig="with", dur=500)

# ================================================================ 16. sincronizare
s = new_slide(trans="fade")
header(s, "Doua calculatoare, aceleasi date", "Sincronizare prin GitHub")
boxes = [("PC birou", "proiectare|modificari program"), ("GitHub", "ramura dxf-manager|copie de siguranta"),
         ("PC fabrica", "versiune portabila|fara instalare")]
shp = []
for i, (tt, dd) in enumerate(boxes):
    x = 0.9 + i * 4.3
    b = rect(s, x, 2.0, 3.2, 1.9, fill=NAVY if i != 1 else ORANGE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12,
             text=[[(tt, {"size": 24, "bold": True})]] + [[(r, {"size": 14, "bold": False})] for r in dd.split("|")],
             color=WHITE if i != 1 else NAVY)
    shp.append(b)
arrows = []
for i in range(2):
    x = 0.9 + i * 4.3 + 3.3
    a = rect(s, x, 2.6, 0.9, 0.7, fill=BLUE, shape=MSO_SHAPE.LEFT_RIGHT_ARROW)
    arrows.append(a)
A.add(s, shp[0], "zoom", trig="after", dur=500)
A.add(s, arrows[0], "wipe", trig="after", dur=400, dir="l")
A.add(s, shp[1], "zoom", trig="after", dur=500)
A.add(s, arrows[1], "wipe", trig="after", dur=400, dir="l")
A.add(s, shp[2], "zoom", trig="after", dur=500)
items(s, 1.0, 4.4, 11.5, [
    ("Sincronizeaza.bat", "la pornire aduce ultima versiune (pull); dupa fiecare modificare trimite (commit + push)"),
    ("Ce se sincronizeaza", "programul, baza de desene, desenele, manualul PDF si aceasta prezentare"),
    ("Versiune portabila", "DXF_Manager.exe cu datele in folderul date\\ - merge pe orice PC cu Windows"),
], size=16, gap=0.68)

# ================================================================ 18. final
s = new_slide(dark=True, trans="fade", dur=1000)
t = txt(s, 0.7, 2.2, 11.9, 1.2, "DXF Manager", size=60, color=WHITE, bold=True, font=HEAD, align=PP_ALIGN.CENTER)
sub = txt(s, 0.7, 3.4, 11.9, 0.8, "De la schita la programul CNC - in acelasi program.", size=24, color=ICE,
          align=PP_ALIGN.CENTER)
chip = rect(s, 4.7, 4.5, 3.9, 0.55, fill=ORANGE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5,
            text=f"Versiunea {VER}   |   {DATA}", size=16, color=NAVY)
hint = txt(s, 0.7, 5.4, 11.9, 0.5, "Manual complet: butonul Manual din program (Manual_DXF_Manager.pdf)",
           size=15, color="8FA3B8", align=PP_ALIGN.CENTER)
footer(s, dark=True)
A.add(s, t, "zoom", trig="with", dur=900)
A.add(s, sub, "fade", trig="after", dur=600)
A.add(s, chip, "zoom", trig="after", dur=500)
A.add(s, hint, "fade", trig="after", dur=500)

# ---------------------------------------------------------------- salvare
A.apply()
prs.core_properties.title = f"DXF Manager v{VER}"
prs.core_properties.subject = "Prezentarea programului DXF Manager"
prs.save(OUT)
print(f"Scris: {OUT}  ({len(prs.slides)} slide-uri, v{VER})")
if os.path.isdir(DESKTOP):
    shutil.copy2(OUT, os.path.join(DESKTOP, os.path.basename(OUT)))
    print(f"Copiat in {DESKTOP}")
