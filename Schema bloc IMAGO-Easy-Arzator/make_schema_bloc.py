# -*- coding: utf-8 -*-
"""Genereaza Schema_bloc_IMAGO500_Easy_Arzator.pdf
Interactiunea IMAGO 500 (N1) - Easy 800 (A1/A2.1) - arzator Br.1, cuptor AHT 7500-gk 2.
Sursa: schema electrica 06-11396-00 (foile 6, 8, 10-16) si BDA cap. 6.
Rulare:  python make_schema_bloc.py
"""
import os
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, white, black

F = "C:/Windows/Fonts/"
pdfmetrics.registerFont(TTFont("A", F + "arial.ttf"))
pdfmetrics.registerFont(TTFont("AB", F + "arialbd.ttf"))
pdfmetrics.registerFont(TTFont("AI", F + "ariali.ttf"))
pdfmetrics.registerFont(TTFont("M", F + "consola.ttf"))
pdfmetrics.registerFont(TTFont("MB", F + "consolab.ttf"))

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Schema_bloc_IMAGO500_Easy_Arzator.pdf")
W, H = landscape(A4)
ACC = HexColor("#0B5394")
GREY = HexColor("#555555")
LIGHT = HexColor("#EEF3F8")

# culori pe sistem (aceleasi in schema si in tabele)
C_EASY = (HexColor("#2E7D32"), HexColor("#E8F5E9"))
C_IMAGO = (HexColor("#1565C0"), HexColor("#E3F2FD"))
C_BURN = (HexColor("#C62828"), HexColor("#FFEBEE"))
C_FIELD = (HexColor("#6D4C41"), HexColor("#F5EFEB"))
C_OP = (HexColor("#6A1B9A"), HexColor("#F3E5F5"))
C_SAFE = (HexColor("#E65100"), HexColor("#FFF3E0"))

c = canvas.Canvas(OUT, pagesize=(W, H))
c.setTitle("Schema bloc IMAGO 500 - Easy 800 - arzator, AHT 7500-gk 2")
c.setAuthor("Cuptor impregnare AHT 7500-gk 2 (53-11396)")
page = [0]


def header(title):
    page[0] += 1
    c.setFillColor(ACC)
    c.rect(0, H - 40, W, 40, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("AB", 14)
    c.drawString(25, H - 26, title)
    c.setFont("A", 8)
    c.drawRightString(W - 25, H - 26, "Cuptor impregnare AHT 7500-gk 2 · 53-11396 · schema 06-11396-00")
    c.setFillColor(GREY)
    c.setFont("A", 7.5)
    c.drawString(25, 14, "Schema bloc de interacțiune IMAGO 500 (N1) – Easy 800 (A1/A2.1) – arzător Br.1")
    c.drawRightString(W - 25, 14, "Pagina %d" % page[0])
    c.setFillColor(black)


def block(x, y0, w, y1, col, title, sub=None):
    """bloc cu bara de titlu; y0 jos, y1 sus. Intoarce y de start pentru text."""
    fg, bg = col
    c.setFillColor(bg)
    c.setStrokeColor(fg)
    c.setLineWidth(1.4)
    c.roundRect(x, y0, w, y1 - y0, 5, fill=1, stroke=1)
    c.setFillColor(fg)
    c.roundRect(x, y1 - 20, w, 20, 5, fill=1, stroke=0)
    c.rect(x, y1 - 20, w, 8, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("AB", 9.5)
    c.drawCentredString(x + w / 2, y1 - 14, title)
    c.setFillColor(black)
    c.setLineWidth(1)
    y = y1 - 31
    if sub:
        c.setFont("AI", 7.3)
        c.setFillColor(GREY)
        for s in sub.split("\n"):
            c.drawCentredString(x + w / 2, y, s)
            y -= 9
        c.setFillColor(black)
        y -= 3
    return y


def lines(x, y, items, size=7.4, lead=None, w=None):
    """items: text; '!' = bold, '#' = mono bold, '~' = italic gri"""
    lead = lead or size * 1.32
    for t in items:
        f = "A"
        col = black
        if t.startswith("!"):
            f, t = "AB", t[1:]
        elif t.startswith("#"):
            f, t = "MB", t[1:]
        elif t.startswith("~"):
            f, t, col = "AI", t[1:], GREY
        c.setFont(f, size)
        c.setFillColor(col)
        c.drawString(x, y, t)
        y -= lead
    c.setFillColor(black)
    return y


def head(x, y, ang, col, s=5.5):
    import math
    c.setFillColor(col)
    p = c.beginPath()
    a = math.radians(ang)
    p.moveTo(x, y)
    p.lineTo(x - s * math.cos(a) + s * 0.55 * math.sin(a), y - s * math.sin(a) - s * 0.55 * math.cos(a))
    p.lineTo(x - s * math.cos(a) - s * 0.55 * math.sin(a), y - s * math.sin(a) + s * 0.55 * math.cos(a))
    p.close()
    c.drawPath(p, fill=1, stroke=0)
    c.setFillColor(black)


def wire(pts, col, both=False, dash=None, lw=1.3):
    """polilinie cu sageata la capat (si la inceput daca both)"""
    import math
    c.setStrokeColor(col)
    c.setLineWidth(lw)
    if dash:
        c.setDash(*dash)
    p = c.beginPath()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    c.drawPath(p, fill=0, stroke=1)
    c.setDash()
    (xa, ya), (xb, yb) = pts[-2], pts[-1]
    head(xb, yb, math.degrees(math.atan2(yb - ya, xb - xa)), col)
    if both:
        (xa, ya), (xb, yb) = pts[1], pts[0]
        head(xb, yb, math.degrees(math.atan2(yb - ya, xb - xa)), col)
    c.setStrokeColor(black)
    c.setLineWidth(1)


def label(xm, y, top, bottom=None, col=black):
    c.setFont("AB", 7.2)
    c.setFillColor(col)
    c.drawCentredString(xm, y + 3.5, top)
    if bottom:
        c.setFont("M", 6.4)
        c.setFillColor(GREY)
        c.drawCentredString(xm, y - 8.5, bottom)
    c.setFillColor(black)


# =================================================================== PAGINA 1
header("Schema bloc – interacțiunea IMAGO 500 · Easy 800 · arzător")

# ---- coloana stanga
LX, LW = 22, 140
y = block(LX, 418, LW, 545, C_OP, "Panou operator", "pupitru dulap electric")
lines(LX + 7, y, ["S1 alb    „Cuptor PORNIT”  → I7", "S2 roșu   „Cuptor OPRIT”   → I8",
                  "S3 galben „Automat PORNIT” → I9", "S4 albastru „Reset defect” → I10",
                  "H1…H4 lămpi  ← S4…S7", "A2 afișaj MFD (stări, mesaje)"], size=7.1)

y = block(LX, 262, LW, 405, C_FIELD, "Senzori / protecții câmp", "intrări Easy")
lines(LX + 7, y, ["Q1–Q3 protecții motoare → I1", "B1, B2 presostat recirc. → I2, I6",
                  "B3 presostat evacuare → I11", "S5 + S6 uși închise → I4",
                  "!STB B7 cameră → K7 → I3", "!STB B8 arzător → K8 → I12"], size=7.1)

y = block(LX, 168, LW, 249, C_FIELD, "Clapetă evacuare Y3", "servomotor Joventa 24 V")
lines(LX + 7, y, ["borna 2 deschide ← Q5 (K51)", "borna 3 închide  ← Q6 (K50)"], size=7.1)

# ---- Easy
EX, EW = 228, 150
y = block(EX, 168, EW, 545, C_EASY, "Easy 800 (A1 + A2.1)", "PLC Moeller – logica cuptorului\n(pornire, supraveghere, secvență)")
lines(EX + 7, y, [
    "!Ce face:",
    "• verifică uși, protecții, debit aer,",
    "   STB-uri, defecte (I1–I12, R5, R7)",
    "• Q1 → K1: pornește ventilatoarele",
    "   recirculare + evacuare",
    "• Q4 → K11: eliberează arzătorul",
    "• S1/S2/S3: comandă IMAGO",
    "   (start / anulare / manual-automat)",
    "• R10 (SK1) → Q5/Q6: clapetă Y3",
    "• post-ventilare 30 min la oprire",
    "• lămpi H1–H4, claxon H5 (Q7)",
    "",
    "!Nu face:",
    "• nu reglează puterea arzătorului",
    "• nu măsoară temperatura",
    "",
    "~Căruciorul (FU1, R1–R5, Q2/Q3) e tot",
    "~în Easy, dar nu interacționează",
    "~cu IMAGO sau arzătorul.",
], size=7.1)

# ---- IMAGO
IX, IW = 470, 160
y = block(IX, 262, IW, 455, C_IMAGO, "JUMO IMAGO 500 (N1)", "regulator de program")
lines(IX + 7, y, [
    "!Regulator 1: PID în 3 puncte cu pas",
    "• valoare reală = In1 (B10)",
    "• consemn = program (auto) sau",
    "   tastele soft (manual)",
    "• calculează singur „+” / „−”",
    "!LK1: oprește arzătorul",
    "   la consemn + 5 °C (pornește",
    "   din nou sub consemn + 4 °C)",
    "!SK1: clapeta evacuare deschisă",
    "!SK2–SK5 (după B20, prin LK2/LK5):",
    "   timpul stă / trece la segmentul",
    "   următor – rămân în IMAGO",
], size=7.1)

# senzori IMAGO
y = block(IX, 470, IW, 545, C_FIELD, "Sonde PT100")
lines(IX + 7, y + 2, ["!B10 aer recirculat → In1", "   = temperatura REGLATĂ",
                      "!B20 obiect (piesă) → In2", "   = condiții program (SK2–SK5)"], size=7.1)
wire([(IX + IW / 2, 470), (IX + IW / 2, 456)], C_FIELD[0], lw=1.6)

# ---- Arzator
BX, BW = 712, 108
y = block(BX, 262, BW, 455, C_BURN, "Arzător Br.1", "gaz 300 kW\nWeishaupt WG30")
lines(BX + 7, y, [
    "!T1–T2 eliberare",
    "  (lanț serie, jos)",
    "!T8 „+” servomotor",
    "  deschide (↑ putere)",
    "!T7 „−” servomotor",
    "  închide (↓ putere)",
    "!T6 comun reglaj",
    "",
    "B4 → H14 „pornit”",
    "S3 → H15 + K103",
    "   „defect arzător”",
], size=7.0)

# ---- legaturi stanga <-> Easy
wire([(LX + LW, 495), (EX, 495)], C_OP[0], lw=1.6)
label((LX + LW + EX) / 2, 495, "butoane", "I7–I10", C_OP[0])
wire([(EX, 445), (LX + LW, 445)], C_EASY[0], lw=1.6)
label((LX + LW + EX) / 2, 445, "lămpi", "S4–S7", C_EASY[0])
wire([(LX + LW, 335), (EX, 335)], C_FIELD[0], lw=1.6)
label((LX + LW + EX) / 2, 335, "stări", "I1–I12", C_FIELD[0])
wire([(EX, 208), (LX + LW, 208)], C_EASY[0], lw=1.6)
label((LX + LW + EX) / 2, 208, "clapetă", "Q5 / Q6", C_EASY[0])

# ---- Easy -> IMAGO (intrari binare)
xm = (EX + EW + IX) / 2
for yy, t, b in [(432, "Start program", "S1·K100 → Bin.1"),
                 (404, "Anulare program", "S2·K101 → Bin.2"),
                 (376, "Manual / Automat", "S3·K102 → Bin.3")]:
    wire([(EX + EW, yy), (IX, yy)], C_EASY[0], lw=1.5)
    label(xm, yy, t, b, C_EASY[0])
# ---- IMAGO -> Easy (contacte releu)
for yy, t, b in [(336, "Program pornit", "1:5–1:6 → R8"),
                 (308, "Program terminat", "1:7–1:8 → R9"),
                 (280, "SK1 clapetă evacuare", "3:7–3:8 → R10")]:
    wire([(IX, yy), (EX + EW, yy)], C_IMAGO[0], lw=1.5)
    label(xm, yy, t, b, C_IMAGO[0])

# ---- IMAGO -> arzator (reglaj 3 puncte)
xm2 = (IX + IW + BX) / 2
wire([(IX + IW, 418), (BX, 418)], C_IMAGO[0], lw=2.2)
label(xm2, 418, "„+” mai mult", "2:7–2:8 → T8", C_IMAGO[0])
wire([(IX + IW, 380), (BX, 380)], C_IMAGO[0], lw=2.2)
label(xm2, 380, "„−” mai puțin", "3:5–3:6 → T7", C_IMAGO[0])
c.setFont("AI", 6.6)
c.setFillColor(GREY)
c.drawCentredString(xm2, 350, "impulsuri; niciunul =")
c.drawCentredString(xm2, 342, "servomotorul stă pe loc")
c.setFillColor(black)

# ---- arzator -> Easy (defect)
wire([(BX + 22, 262), (BX + 22, 225), (EX + EW, 225)], C_BURN[0], lw=1.5)
label((EX + EW + IX) / 2, 225, "Defect arzător", "K103 + F2 → R7", C_BURN[0])

# ---- lant eliberare arzator
c.setFont("AB", 9)
c.setFillColor(C_SAFE[0])
c.drawString(EX, 148, "Lanț de eliberare arzător (Br.1 T1 → T2) – contacte în SERIE: arzătorul poate funcționa "
             "doar dacă TOATE sunt închise")
c.setFillColor(black)
chain = [
    (C_EASY, "K11", "Easy Q4", "eliberare din PLC"),
    (C_IMAGO, "N1 2:5–2:6", "IMAGO LK1", "închis sub consemn + 5 °C"),
    (C_SAFE, "K7", "STB B7 cameră", "atras = temp. normală"),
    (C_SAFE, "K8", "STB B8 arzător", "atras = temp. normală"),
]
cx, cw, cg, cy0, cy1 = EX + 18, 108, 30, 72, 128
c.setFont("MB", 8)
c.drawRightString(cx - 4, (cy0 + cy1) / 2 - 3, "T1")
prev = None
for i, (col, t1, t2, t3) in enumerate(chain):
    x = cx + i * (cw + cg)
    fg, bg = col
    c.setFillColor(bg)
    c.setStrokeColor(fg)
    c.setLineWidth(1.4)
    c.roundRect(x, cy0, cw, cy1 - cy0, 4, fill=1, stroke=1)
    c.setLineWidth(1)
    c.setFillColor(fg)
    c.setFont("MB", 9)
    c.drawCentredString(x + cw / 2, cy1 - 15, t1)
    c.setFillColor(black)
    c.setFont("AB", 7.2)
    c.drawCentredString(x + cw / 2, cy1 - 30, t2)
    c.setFont("A", 6.8)
    c.drawCentredString(x + cw / 2, cy1 - 43, t3)
    if i:
        wire([(x - cg, (cy0 + cy1) / 2), (x, (cy0 + cy1) / 2)], C_SAFE[0], lw=1.8)
last = cx + 3 * (cw + cg) + cw
wire([(last, (cy0 + cy1) / 2), (BX + 80, (cy0 + cy1) / 2), (BX + 80, 262)], C_SAFE[0], lw=1.8)
c.setFont("MB", 8)
c.setFillColor(C_SAFE[0])
c.drawString(BX + 84, 200, "T2")
c.setFillColor(black)

# ---- legenda
c.setFont("AI", 6.8)
c.setFillColor(GREY)
c.drawString(LX, 44, "Săgețile arată sensul semnalului. Verde = semnale de la Easy, albastru = de la IMAGO, "
             "roșu = de la arzător, portocaliu = lanț de siguranță.")
c.drawString(LX, 34, "Cablaj conform schemei 06-11396-00; logica internă Easy/IMAGO este dedusă din cablaj și "
             "din BDA cap. 6, nu citită din programele aparatelor. Releele interne IMAGO sunt notate după borne "
             "(N:5–N:6), nu K1…K10, ca să nu se confunde cu K7/K8 STB.")
c.setFillColor(black)
c.showPage()


# =================================================================== PAGINA 2
header("Semnale de interfață și secvența de funcționare")


def table(x, y, cols, rows, widths, col=ACC, size=7.4, rh=13.5):
    c.setFillColor(col)
    c.rect(x, y - rh, sum(widths), rh, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("AB", size)
    cx = x
    for t, wd in zip(cols, widths):
        c.drawString(cx + 3.5, y - rh + 4, t)
        cx += wd
    y -= rh
    for i, r in enumerate(rows):
        if i % 2 == 0:
            c.setFillColor(LIGHT)
            c.rect(x, y - rh, sum(widths), rh, fill=1, stroke=0)
        c.setFillColor(black)
        cx = x
        for j, (t, wd) in enumerate(zip(r, widths)):
            c.setFont("MB" if j == 0 else "A", size)
            c.drawString(cx + 3.5, y - rh + 4, t)
            cx += wd
        y -= rh
    c.setStrokeColor(HexColor("#AAAAAA"))
    c.rect(x, y, sum(widths), rh * (len(rows) + 1), fill=0, stroke=1)
    c.setStrokeColor(black)
    return y


def sect(x, y, t, col):
    c.setFont("AB", 9.5)
    c.setFillColor(col)
    c.drawString(x, y, t)
    c.setFillColor(black)
    return y - 5


X1, X2 = 22, 440
y = H - 62
y = sect(X1, y, "Easy → IMAGO (ieșiri A2.1 → relee → intrări binare N1)", C_EASY[0])
y = table(X1, y, ["Easy", "Releu", "IMAGO", "Funcție"],
          [("S1", "K100", "Bin. 01", "Start program"),
           ("S2", "K101", "Bin. 02", "Anulare (întrerupere) program"),
           ("S3", "K102", "Bin. 03", "Comutare manual / automat")],
          [40, 42, 50, 268], C_EASY[0])
y -= 14
y = sect(X1, y, "IMAGO → Easy (contacte releu N1 → intrări A2.1)", C_IMAGO[0])
y = table(X1, y, ["IMAGO", "Funcție IMAGO", "Easy", "Folosit pentru"],
          [("1:5–1:6", "Program start", "R8", "program în desfășurare"),
           ("1:7–1:8", "Program sfârșit", "R9", "proces terminat → H4 verde, post-ventilare"),
           ("3:7–3:8", "Steuerk. 1 (SK1)", "R10", "Q5/Q6 → clapeta evacuare Y3")],
          [52, 92, 34, 222], C_IMAGO[0])
y -= 14
y = sect(X1, y, "IMAGO → arzător (reglaj putere în 3 puncte, foaia 6)", C_IMAGO[0])
y = table(X1, y, ["IMAGO", "Ieșire regulator", "Arzător", "Efect"],
          [("2:7–2:8", "1.Ausgang R1", "T6 → T8", "„+”: servomotorul deschide, crește puterea"),
           ("3:5–3:6", "2.Ausgang R1", "T6 → T7", "„−”: servomotorul închide, scade puterea"),
           ("2:5–2:6", "1. Limitk. (LK1)", "T1–T2", "eliberare: se deschide la consemn + 5 °C")],
          [52, 92, 56, 200], C_IMAGO[0])
y -= 14
y = sect(X1, y, "Easy ↔ arzător și siguranțe", C_EASY[0])
y = table(X1, y, ["Semnal", "Element", "Funcție"],
          [("Q4", "K11", "Easy eliberează arzătorul (în lanțul T1–T2)"),
           ("R7", "K103 + F2", "defect arzător / siguranță arzător declanșată"),
           ("I3", "K7 (3-4)", "STB cameră B7 – supratemperatură"),
           ("I12", "K8 (3-4)", "STB arzător B8 – supratemperatură"),
           ("I2/I6/I11", "B1/B2/B3", "debit aer ventilatoare (presostate)"),
           ("Q1", "K1", "ventilatoare recirculare + evacuare pornite")],
          [58, 70, 272], C_EASY[0])

# ---- secventa
y = H - 62
y = sect(X2, y, "Secvența în regim automat", ACC) - 8
steps = [
    ("1", "Operatorul apasă S1 „Cuptor PORNIT”. Easy verifică ușile (I4), protecțiile (I1), STB-urile (I3, I12) "
          "și lipsa defectelor, apoi pornește ventilatoarele (Q1 → K1)."),
    ("2", "Presostatele confirmă debitul de aer (I2, I6, I11). Easy închide K11 (Q4) – prima condiție din lanțul "
          "de eliberare al arzătorului.*"),
    ("3", "Operatorul apasă S3 „Automat PORNIT”. Easy trece IMAGO pe automat (S3 → K102) și pornește programul "
          "(S1 → K100). IMAGO confirmă pe 1:5–1:6 → R8."),
    ("4", "IMAGO compară B10 (aer recirculat) cu consemnul segmentului și trimite impulsuri „+” (2:7–2:8 → T8) "
          "sau „−” (3:5–3:6 → T7) la servomotorul arzătorului. Puterea se reglează continuu, automat."),
    ("5", "Dacă B10 trece de consemn + 5 °C, LK1 deschide 2:5–2:6: arzătorul se oprește. Sub consemn + 4 °C "
          "contactul se închide la loc."),
    ("6", "Segmentele cu SK1 închid 3:7–3:8 → R10; Easy deschide clapeta Y3 (Q5 → K51), altfel o închide "
          "(Q6 → K50)."),
    ("7", "SK2…SK5 (după B20 obiect, prin LK2/LK5) opresc timpul programului sau trec la segmentul următor. "
          "Acestea lucrează doar în IMAGO – nu trimit nimic la Easy sau la arzător."),
    ("8", "La sfârșitul programului IMAGO închide 1:7–1:8 → R9. Easy oprește arzătorul (K11), aprinde H4 verde "
          "„Proces terminat” și ține ventilatoarele 30 min în post-ventilare.*"),
]
c.setFont("A", 7.6)
for n, t in steps:
    c.setFillColor(ACC)
    c.circle(X2 + 6, y + 2.5, 6, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("AB", 7.5)
    c.drawCentredString(X2 + 6, y, n)
    c.setFillColor(black)
    words, line = t.split(" "), ""
    for w_ in words:
        tt = (line + " " + w_).strip()
        if pdfmetrics.stringWidth(tt, "A", 7.6) > 375:
            c.setFont("A", 7.6)
            c.drawString(X2 + 17, y, line)
            y -= 10
            line = w_
        else:
            line = tt
    c.setFont("A", 7.6)
    c.drawString(X2 + 17, y, line)
    y -= 15

y -= 2
y = sect(X2, y, "Defecte – cine oprește arzătorul", C_BURN[0]) - 8
for t in [
    "• STB B7 / B8: K7 / K8 cad → lanțul T1–T2 se întrerupe DIRECT (hardware), indiferent de Easy sau IMAGO; "
    "Easy vede I3 / I12 și dă alarmă.",
    "• Defect arzător (K103) sau siguranța F2 → R7: Easy aprinde H2 roșu și claxonul H5 (Q7). Reset cu S4 (I10).",
    "• Sondă B10 întreruptă: LK1 trece pe „Relais AUS” → 2:5–2:6 deschis → arzător oprit.",
    "• Ușă deschisă (I4) sau lipsă debit aer: Easy oprește încălzirea prin K11.*",
]:
    words, line = t.split(" "), ""
    for w_ in words:
        tt = (line + " " + w_).strip()
        if pdfmetrics.stringWidth(tt, "A", 7.6) > 390:
            c.setFont("A", 7.6)
            c.drawString(X2 + 2, y, line)
            y -= 10
            line = "   " + w_
        else:
            line = tt
    c.setFont("A", 7.6)
    c.drawString(X2 + 2, y, line)
    y -= 13

c.setFont("AI", 7)
c.setFillColor(GREY)
c.drawString(X2, y - 2, "* Pașii marcați sunt deduși din cablaj și din BDA cap. 6; programul Easy nu a fost citit.")
c.setFillColor(black)
c.showPage()
c.save()
print("OK", OUT)
