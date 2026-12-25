"""Stilul comun al prezentarilor: slide, text, casete, capturi cu marcaje, liste de pasi (o prezentare pe proces)."""
import os
import sys

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sys.path[:0] = [HERE, BASE]
from anim import Animator          # noqa: E402
import stanta_calc as sc           # noqa: E402
import stanta_studio as app        # noqa: E402

IMG = os.path.join(BASE, "manual", "img")
NAVY, BLUE, ORANGE, LIGHT, WHITE = "13293D", "1F5FA8", "F28C28", "F3F5F8", "FFFFFF"
DARK, GRAY, LINE, ICE, GREEN, RED = "222B33", "5B6770", "C9D1DA", "CFE0F2", "2C8A3D", "C62828"
STAGES = ["Piesa", "Banda", "Pasii", "Stanta 3D", "Desene"]

SUBSOL = [f"Stanta Studio {app.VERSIUNE}"]
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
A = Animator()
nr = 0


def rgb(h):
    return RGBColor.from_string(h)


def slide(dark=False, trans="fade"):
    global nr
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(NAVY if dark else LIGHT)
    A.transition(s, trans, 700)
    nr += 1
    c = "8FA3B8" if dark else GRAY
    txt(s, 0.6, 7.05, 6, 0.3, SUBSOL[0], 10, c)
    txt(s, 11.2, 7.05, 1.55, 0.3, str(nr), 10, c, align=PP_ALIGN.RIGHT)
    return s


def put(tf, paras, size, color, bold, font, align, anchor):
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    tf.vertical_anchor = anchor
    for i, p in enumerate([paras] if isinstance(paras, str) else paras):
        q = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        q.alignment = align
        for t, o in (p if isinstance(p, list) else [(p, {})]):
            r = q.add_run()
            r.text = t
            r.font.size, r.font.name = Pt(o.get("size", size)), font
            r.font.bold = o.get("bold", bold)
            r.font.color.rgb = rgb(o.get("color", color))


def txt(s, x, y, w, h, paras, size=18, color=DARK, bold=False, font="Calibri", align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.TOP):
    b = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    put(b.text_frame, paras, size, color, bold, font, align, anchor)
    return b


def box(s, x, y, w, h, fill, text="", size=15, color=WHITE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, line=None, bold=True,
        align=PP_ALIGN.CENTER, radius=0.12):
    b = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    b.fill.solid()
    b.fill.fore_color.rgb = rgb(fill)
    b.shadow.inherit = False
    if line:
        b.line.color.rgb = rgb(line)
    else:
        b.line.fill.background()
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        b.adjustments[0] = radius
    if text:
        put(b.text_frame, text, size, color, bold, "Calibri", align, MSO_ANCHOR.MIDDLE)
    return b


def pic(s, name, x, y, w, h, crop=None):
    """Captura incadrata in x, y, w, h; crop = (st, sus, dr, jos) in fractii. Intoarce forma si functia
    pozitie(fx, fy) pentru marcaje (fractii din captura intreaga)."""
    f = os.path.join(IMG, name + ".png")
    iw, ih = Image.open(f).size
    c = crop or (0, 0, 1, 1)
    cw, ch = iw * (c[2] - c[0]), ih * (c[3] - c[1])
    k = min(w / cw, h / ch)
    pw, ph = cw * k, ch * k
    px, py = x + (w - pw) / 2, y + (h - ph) / 2
    p = s.shapes.add_picture(f, Inches(px), Inches(py), Inches(pw), Inches(ph))
    p.crop_left, p.crop_top, p.crop_right, p.crop_bottom = c[0], c[1], 1 - c[2], 1 - c[3]
    p.line.color.rgb = rgb(LINE)
    A.add(s, p, "fade", trig="after", dur=400)
    return p, lambda fx, fy: (px + (fx - c[0]) * iw * k, py + (fy - c[1]) * ih * k)


def mark(s, x, y, n):
    m = box(s, x - 0.19, y - 0.19, 0.38, 0.38, ORANGE, str(n), 14, shape=MSO_SHAPE.OVAL, line=WHITE)
    A.add(s, m, "zoom", trig="after", dur=200)


def head(s, title, stage=None):
    if stage is None:
        txt(s, 0.55, 0.42, 12.2, 0.8, title, 32, NAVY, True, "Cambria")
        return
    for i, t in enumerate(STAGES):
        on = i == stage
        box(s, 0.6 + i * 2.45, 0.25, 2.3, 0.36, BLUE if on else "E3E9EF", f"{i + 1}  {t}", 12, WHITE if on else GRAY,
            bold=on, radius=0.4)
    txt(s, 0.55, 0.72, 12.2, 0.75, title, 30, NAVY, True, "Cambria")


def todo(s, rows, x=0.6, y=1.75, w=3.75, gap=1.08):
    """Pasii de facut, numerotati ca marcajele de pe captura."""
    for i, (a, b) in enumerate(rows):
        n = box(s, x, y + 0.03, 0.4, 0.4, ORANGE, str(i + 1), 15, shape=MSO_SHAPE.OVAL)
        t = txt(s, x + 0.5, y - 0.03, w - 0.5, gap, [[(a, {"bold": True, "color": NAVY, "size": 17})],
                                                     [(b, {"size": 14, "color": GRAY})]])
        A.add(s, n, "fade", trig="after", dur=200)
        A.add(s, t, "fade", trig="with", dur=300)
        y += gap


def save(name, title):
    A.apply()
    prs.core_properties.title = title
    prs.core_properties.author = app.AUTOR
    f = os.path.join(BASE, name)
    prs.save(f)
    print("Prezentare:", f, nr, "slide-uri")
