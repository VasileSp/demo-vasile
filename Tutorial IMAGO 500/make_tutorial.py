# -*- coding: utf-8 -*-
"""Genereaza Tutorial_IMAGO500_Contacte_Arzator.pdf
Configurarea iesirilor IMAGO 500 conform schemei electrice AHT 7500-gk (06-11396-00).
Rulare:  python make_tutorial.py
"""
import os
from reportlab.lib.pagesizes import A4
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

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Tutorial_IMAGO500_Contacte_Arzator.pdf")
W, H = A4
ML = 50
ACC = HexColor("#0B5394")
GREY = HexColor("#555555")
LIGHT = HexColor("#EEF3F8")
YEL = HexColor("#FFF6C8")
RED = HexColor("#B00020")

# culori "ecran IMAGO"
SC_BG = HexColor("#F4F4F4")
SC_TITLE = HexColor("#1F3C88")
SC_SEL = HexColor("#2F6FD6")
SC_SOFT = HexColor("#BFC7D1")
SC_FRAME = HexColor("#2B2B2B")

c = canvas.Canvas(OUT, pagesize=A4)
c.setTitle("Tutorial IMAGO 500 - contacte arzator AHT 7500-gk")
c.setAuthor("Cuptor impregnare AHT 7500-gk 2 (53-11396)")
page = [0]


def header(title):
    page[0] += 1
    c.setFillColor(ACC)
    c.rect(0, H - 52, W, 52, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("AB", 15)
    c.drawString(ML, H - 33, title)
    c.setFont("A", 8)
    c.drawRightString(W - ML, H - 33, "IMAGO 500 · Cuptor AHT 7500-gk 2 · 53-11396")
    c.setFillColor(GREY)
    c.setFont("A", 8)
    c.drawString(ML, 25, "Tutorial configurare ieșiri IMAGO 500 conform schemei electrice 06-11396-00 (foile 6, 9, 15)")
    c.drawRightString(W - ML, 25, "Pagina %d" % page[0])
    c.setFillColor(black)


def para(x, y, text, size=10, font="A", width=None, lead=None, color=black):
    """text simplu cu wrap; intoarce y final"""
    width = width or (W - 2 * ML - (x - ML))
    lead = lead or size * 1.35
    c.setFont(font, size)
    c.setFillColor(color)
    for raw in text.split("\n"):
        words = raw.split(" ")
        line = ""
        for w_ in words:
            t = (line + " " + w_).strip()
            if pdfmetrics.stringWidth(t, font, size) > width and line:
                c.drawString(x, y, line)
                y -= lead
                line = w_
            else:
                line = t
        c.drawString(x, y, line)
        y -= lead
    c.setFillColor(black)
    return y


def box(x, y, w, h, fill, stroke=None):
    c.setFillColor(fill)
    if stroke:
        c.setStrokeColor(stroke)
    c.roundRect(x, y, w, h, 4, fill=1, stroke=1 if stroke else 0)
    c.setFillColor(black)
    c.setStrokeColor(black)


def screen(x, y, title, rows, sel=None, w=250, foot=("", "", "", "EXIT"), note=None):
    """Desenează un ecran IMAGO 500 (schematic). rows: lista de (stanga, dreapta).
    y = marginea de sus. sel = indexul randului selectat (inversat)."""
    rh = 15
    hh = 18 + rh * len(rows) + 8 + 16
    # carcasa
    c.setFillColor(SC_FRAME)
    c.roundRect(x - 6, y - hh - 6, w + 12, hh + 12, 5, fill=1, stroke=0)
    c.setFillColor(SC_BG)
    c.rect(x, y - hh, w, hh, fill=1, stroke=0)
    # bara titlu
    c.setFillColor(SC_TITLE)
    c.rect(x, y - 18, w, 18, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("MB", 9)
    c.drawString(x + 5, y - 13, title)
    yy = y - 18 - 4
    for i, (l, r) in enumerate(rows):
        yy -= rh
        if i == sel:
            c.setFillColor(SC_SEL)
            c.rect(x + 2, yy - 3, w - 4, rh, fill=1, stroke=0)
            c.setFillColor(white)
        else:
            c.setFillColor(black)
        c.setFont("M", 9)
        c.drawString(x + 7, yy + 1, l)
        if r:
            c.setFont("MB", 9)
            c.drawRightString(x + w - 7, yy + 1, r)
    # softkeys
    sw = w / 4
    for i, t in enumerate(foot):
        c.setFillColor(SC_SOFT)
        c.rect(x + i * sw + 1, y - hh + 1, sw - 2, 14, fill=1, stroke=0)
        c.setFillColor(black)
        c.setFont("M", 7.5)
        c.drawCentredString(x + i * sw + sw / 2, y - hh + 5, t)
    c.setFillColor(black)
    if note:
        c.setFont("AI", 8)
        c.setFillColor(GREY)
        c.drawString(x, y - hh - 18, note)
        c.setFillColor(black)
    return y - hh - 6


def callout(x, y, lines, w=200, fill=YEL):
    lead = 11.5
    h = lead * len(lines) + 10
    box(x, y - h, w, h, fill, HexColor("#C9B458"))
    yy = y - 14
    for t in lines:
        f = "AB" if t.startswith("!") else "A"
        c.setFont(f, 8.6)
        c.drawString(x + 7, yy, t.lstrip("!"))
        yy -= lead
    return y - h


def table(x, y, cols, rows, widths, size=8.6, rh=15, head_fill=ACC):
    c.setFillColor(head_fill)
    c.rect(x, y - rh, sum(widths), rh, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("AB", size)
    cx = x
    for t, wd in zip(cols, widths):
        c.drawString(cx + 4, y - rh + 4.5, t)
        cx += wd
    y -= rh
    for i, r in enumerate(rows):
        if i % 2 == 0:
            c.setFillColor(LIGHT)
            c.rect(x, y - rh, sum(widths), rh, fill=1, stroke=0)
        c.setFillColor(black)
        cx = x
        for j, (t, wd) in enumerate(zip(r, widths)):
            f = "MB" if j in (1, 3) else "A"
            c.setFont(f, size)
            c.drawString(cx + 4, y - rh + 4.5, t)
            cx += wd
        y -= rh
    c.setStrokeColor(HexColor("#AAAAAA"))
    c.rect(x, y, sum(widths), rh * (len(rows) + 1), fill=0, stroke=1)
    c.setStrokeColor(black)
    return y


# ---------------------------------------------------------------- pagina 1
header("Tutorial IMAGO 500 – contactele arzătorului")
y = H - 85
c.setFont("AB", 20)
c.setFillColor(ACC)
c.drawString(ML, y, "Cum trebuie să arate ecranele de configurare")
c.setFillColor(black)
y -= 22
y = para(ML, y, "Uscător cu cameră AHT 7500-gk 2 · regulator de program JUMO IMAGO 500 (N1) · arzător Weishaupt WG30", 11, "A", color=GREY)
y -= 8
y = para(ML, y,
         "Acest tutorial arată, ecran cu ecran, cum trebuie configurat IMAGO 500 pentru ca releele de pe sloturile "
         "OUT 2 și OUT 3 să comande arzătorul exact ca în schema electrică 06-11396-00: oprirea arzătorului "
         "(LK1), creșterea puterii („+”), scăderea puterii („−”) și clapeta de aer evacuat (SK1).", 10.5)
y -= 6
y = callout(ML, y, [
    "!IMPORTANT – citiți înainte",
    "• Ecranele din acest document sunt reprezentări SCHEMATICE: textele meniurilor sunt cele",
    "   din aparat (germană), dar culorile și așezarea pot diferi ușor față de afișajul real.",
    "• Valorile sunt deduse din schema electrică și din manualul JUMO B70.3590. Configurația",
    "   existentă în aparat NU a fost citită – comparați întâi, modificați doar dacă diferă.",
    "• ÎNAINTE de orice modificare fotografiați fiecare ecran de configurare așa cum este.",
    "• Lucrați cu cuptorul OPRIT (fără program în derulare).",
], w=W - 2 * ML)
y -= 22
c.setFont("AB", 12)
c.drawString(ML, y, "Cuprins")
y -= 18
for t in ["1. Corespondența contacte – ieșiri binare (din schemă)",
          "2. Intrarea în nivelul de configurare (cod 0002)",
          "3. Regulatorul 1 – tip „3Pkt.Schritt” (trei puncte cu pas)",
          "4. Ieșirile binare 2, 8, 3, 9 (4, 10 rezervă)",
          "5. Comparatorul de limită 1 – oprire arzător la consemn + 5 °C",
          "6. Parametrii regulatorului (nivel parametri, cod 0001)",
          "7. Verificarea în funcționare",
          "8. Intrarea sondei PT100 (In 1) + capcana recalibrării",
          "9. Depanare – probleme reale și soluții",
          "10. Test pe banc (fără cuptor)"]:
    c.setFont("A", 10.5)
    c.drawString(ML + 12, y, t)
    y -= 16
y -= 10
c.setFont("AB", 12)
c.drawString(ML, y, "Taste folosite")
y -= 16
y = para(ML + 12, y,
         "Săgeți sus/jos – mută selecția (rândul inversat, albastru) · Tasta de confirmare (OK/Enter) – intră în "
         "meniu sau confirmă valoarea · EXIT – un nivel înapoi (ținut > 2 s: înapoi la ecranul principal). "
         "Codurile și numerele se introduc cifră cu cifră, cu săgețile.", 10)
c.showPage()

# ---------------------------------------------------------------- pagina 2
header("1. Corespondența contacte – ieșiri binare")
y = H - 85
y = para(ML, y,
         "Sloturile OUT 1…4 ale IMAGO 500 au plăci cu 2 relee (2 contacte normal deschise). Aparatul le "
         "numerotează astfel (manual JUMO pag. 16 și 56):", 10.5)
y -= 4
c.setFont("AB", 11)
c.setFillColor(ACC)
c.drawString(ML + 12, y, "contact  N:5 – N:6  =  Binärausgang N          contact  N:7 – N:8  =  Binärausgang N+6")
c.setFillColor(black)
y -= 14
y = para(ML, y, "Numerele releelor din schemă confirmă regula (K1…K4 și K7…K10).", 9.5, "AI", color=GREY)
y -= 8
rows = [
    ("OUT 1", "1:5–1:6", "K1", "Binärausgang 1", "Program start", "(vezi pag. 7)"),
    ("OUT 1", "1:7–1:8", "K7", "Binärausgang 7", "Program terminat", "(vezi pag. 7)"),
    ("OUT 2", "2:5–2:6", "K2", "Binärausgang 2", "Arzător OPRIT (LK1)", "1. Limitk."),
    ("OUT 2", "2:7–2:8", "K8", "Binärausgang 8", "Arzător „+” (crește)", "1.Ausgang R1"),
    ("OUT 3", "3:5–3:6", "K3", "Binärausgang 3", "Arzător „−” (scade)", "2.Ausgang R1"),
    ("OUT 3", "3:7–3:8", "K9", "Binärausgang 9", "SK1 clapetă aer evacuat", "Steuerk. 1P"),
    ("OUT 4", "4:5–4:6", "K4", "Binärausgang 4", "Rezervă", "Abgeschaltet"),
    ("OUT 4", "4:7–4:8", "K10", "Binärausgang 10", "Rezervă", "Abgeschaltet"),
]
y = table(ML, y, ["Slot", "Contact", "Releu", "Ieșire binară", "Funcție în schemă", "„Funktion” în IMAGO"],
          rows, [42, 58, 38, 95, 132, 130])
y -= 22
c.setFont("AB", 11)
c.drawString(ML, y, "Unde ajung contactele la arzător (foaia 6, „Gasbrenner”)")
y -= 6
rows2 = [
    ("2:5–2:6", "T1 – T2", "Autorizare arzător (Freigabe), în serie cu K11 și K7/K8 – deschis = arzător oprit"),
    ("2:7–2:8", "T6 → T8", "Reglaj arzător „+”: servomotorul deschide (putere mai mare)"),
    ("3:5–3:6", "T6 → T7", "Reglaj arzător „−”: servomotorul închide (putere mai mică)"),
]
y = table(ML, y, ["Contact", "Borne arzător", "Efect"], rows2, [70, 80, 345])
y -= 18
y = para(ML, y,
         "Reglajul puterii este deci „în trei puncte cu pas”: cât timp contactul „+” e închis servomotorul "
         "arzătorului deschide, cât timp „−” e închis închide, iar când niciunul nu e închis rămâne pe poziție. "
         "Contactul 2:5–2:6 NU reglează puterea – doar permite sau oprește funcționarea arzătorului.", 10)
y -= 6
y = para(ML, y, "Notă: „In 6” din schemă (foaia 9) este o intrare PT100 a înregistratorului Logoscreen (sonda B16) – "
         "nu are legătură cu arzătorul.", 9.5, "AI", color=GREY)
c.showPage()

# ---------------------------------------------------------------- pagina 3
header("2. Intrarea în nivelul de configurare")
y = H - 85
y = para(ML, y, "Pasul 1 – Din ecranul principal țineți apăsată tasta de meniu până apare lista meniurilor. "
         "Selectați „Konfigurationsebene” și confirmați.", 10.5)
y -= 8
yb = screen(ML, y, "Menü", [
    ("Programmeditor", ""), ("Programmstartmenü", ""), ("Anwenderebene", ""),
    ("Bedienerebene", ""), ("Parameterebene", ""), ("Konfigurationsebene", ""),
    ("Geräte-Info", ""), ("Service-Modus", ""), ("Ereignisliste", "")], sel=5,
    foot=("", "", "", "EXIT"))
callout(ML + 280, y - 10, [
    "!Konfigurationsebene",
    "= nivelul de configurare.",
    "Aici se stabilește ce face fiecare",
    "ieșire, intrare, regulator.",
    "",
    "!Parameterebene",
    "= nivelul de parametri (PID,",
    "timp cursă servomotor) – pasul 6.",
], w=205)
y = yb - 30
y = para(ML, y, "Pasul 2 – Introduceți codul de acces. Cod din fabrică pentru configurare: 0002 "
         "(pentru parametri: 0001). Dacă nu este acceptat, codul a fost schimbat de Meier – cereți-l service-ului.", 10.5)
y -= 8
yb = screen(ML, y, "Konfigurationsebene", [("Code", "0 0 0 2")], sel=0, foot=("", "", "", "EXIT"))
y = yb - 30
y = para(ML, y, "Pasul 3 – Apare lista secțiunilor de configurare. Le vom folosi pe cele marcate:", 10.5)
y -= 8
yb = screen(ML, y, "Konfiguration", [
    ("Analogeingänge", ""), ("Regler", "← pas 3"), ("Geber", ""),
    ("Limitkomparatoren", "← pas 5"), ("Ausgänge", "← pas 4"), ("Binärfunktionen", ""),
    ("Mathematik-Logik", ""), ("Anzeige", ""), ("Schnittstellen", ""), ("Geräte-Daten", "")], sel=4)
c.showPage()

# ---------------------------------------------------------------- pagina 4
header("3. Regulatorul 1 – trei puncte cu pas")
y = H - 85
y = para(ML, y, "Konfiguration → Regler → Regler 1 → Konfiguration", 11, "MB", color=ACC)
y -= 6
yb = screen(ML, y, "Regler 1 / Konfiguration", [
    ("Reglerart", "3Pkt.Schritt"), ("Wirksinn", "Invers"), ("Verriegelung Hand", "Frei"),
    ("Hand-Stellgrad", "101"), ("Range-Stellgrad", "101")], sel=0)
callout(ML + 280, y - 6, [
    "!Reglerart = 3Pkt.Schritt",
    "Regulator în trei puncte cu pas.",
    "Numai așa regulatorul are două ieșiri:",
    "1.Ausgang R1 = deschide („+”)",
    "2.Ausgang R1 = închide („−”)",
    "",
    "!Wirksinn = Invers",
    "Încălzire: dă putere când",
    "temperatura < consemn.",
], w=205)
y = yb - 34
y = para(ML, y, "Konfiguration → Regler → Regler 1 → Eingänge", 11, "MB", color=ACC)
y -= 6
yb = screen(ML, y, "Regler 1 / Eingänge", [
    ("Istwert", "Analog.Ein. 1"), ("Externer Sollwert", "Abgeschaltet"),
    ("Programm-Sollwert", "Sollw.1 PK1"), ("Hand-Stellgrad", "Abgeschaltet")], sel=0)
callout(ML + 280, y - 6, [
    "!Istwert = Analog.Ein. 1",
    "Valoarea reală = sonda B10",
    "(aer recirculat, intrarea In 1).",
    "",
    "!Programm-Sollwert = Sollw.1 PK1",
    "Consemnul vine din programul",
    "automat (canal de program 1).",
], w=205)
y = yb - 34
y = para(ML, y,
         "Valorile „Hand-Stellgrad” și „Range-Stellgrad” de mai sus sunt cele din fabrică (101 = ultimul grad de "
         "comandă) – lăsați-le cum le găsiți în aparat. Esențiale pentru arzător sunt doar „Reglerart”, "
         "„Wirksinn” și „Istwert”.", 9.5, "AI", color=GREY)
c.showPage()

# ---------------------------------------------------------------- pagina 5
header("4. Ieșirile binare (contactele releelor)")
y = H - 85
y = para(ML, y, "Konfiguration → Ausgänge → Binärausgänge", 11, "MB", color=ACC)
y -= 4
y = para(ML, y, "Pentru fiecare ieșire: selectați „Funktion”, confirmați, alegeți din listă valoarea de mai jos, "
         "confirmați. „Ausgangsart” rămâne „keine” (fără întârziere, fără impulsuri).", 10)
y -= 6
xL, xR = ML, ML + 262
w2 = 235
y1 = screen(xL, y, "Binärausgang 2", [("Funktion", "1. Limitk."), ("Ausgangsart", "keine"),
                                       ("Ein-Zeit", "0"), ("Aus-Zeit", "0")], sel=0, w=w2,
            note="contact 2:5–2:6 · arzător OPRIT (LK1) → T1–T2")
y2 = screen(xR, y, "Binärausgang 8", [("Funktion", "1.Ausgang R1"), ("Ausgangsart", "keine"),
                                       ("Ein-Zeit", "0"), ("Aus-Zeit", "0")], sel=0, w=w2,
            note="contact 2:7–2:8 · arzător „+” → T8")
y = min(y1, y2) - 34
y1 = screen(xL, y, "Binärausgang 3", [("Funktion", "2.Ausgang R1"), ("Ausgangsart", "keine"),
                                       ("Ein-Zeit", "0"), ("Aus-Zeit", "0")], sel=0, w=w2,
            note="contact 3:5–3:6 · arzător „−” → T7")
y2 = screen(xR, y, "Binärausgang 9", [("Funktion", "Steuerk. 1P"), ("Ausgangsart", "keine"),
                                       ("Ein-Zeit", "0"), ("Aus-Zeit", "0")], sel=0, w=w2,
            note="contact 3:7–3:8 · SK1 clapetă aer evacuat")
y = min(y1, y2) - 34
y1 = screen(xL, y, "Binärausgang 4", [("Funktion", "Abgeschaltet"), ("Ausgangsart", "keine")], sel=0, w=w2,
            note="contact 4:5–4:6 · rezervă")
y2 = screen(xR, y, "Binärausgang 10", [("Funktion", "Abgeschaltet"), ("Ausgangsart", "keine")], sel=0, w=w2,
            note="contact 4:7–4:8 · rezervă")
y = min(y1, y2) - 32
callout(ML, y, [
    "!Atenție la „+” și „−”",
    "La JUMO, 1.Ausgang (prima ieșire a regulatorului) = deschide, 2.Ausgang = închide. Dacă după punerea în",
    "funcțiune arzătorul SCADE puterea când cuptorul e rece, schimbați între ele funcțiile ieșirilor 8 și 3",
    "(sau verificați „Wirksinn”). Vezi verificarea de la pagina 7.",
], w=W - 2 * ML)
c.showPage()

# ---------------------------------------------------------------- pagina 6
header("5. Comparatorul de limită 1 (LK1)")
y = H - 85
y = para(ML, y, "Konfiguration → Limitkomparatoren → 1. Limitkomparator", 11, "MB", color=ACC)
y -= 6
yb = screen(ML, y, "1. Limitkomparator", [
    ("LK-Funktion", "LK-Typ 5"), ("Grenzwert", "5"), ("Schaltdifferenz", "1"),
    ("Wirkungsweise", "Absolut"), ("Range-Verhalten", "Relais AUS"),
    ("Einschaltverzög.", "0 s"), ("Ausschaltverzög.", "0 s"), ("Quittierung", "keine"),
    ("Wischerzeit", "0 s"), ("LK-Istwert", "Istwert R1"), ("LK-Sollwert", "Sollwert R1")], sel=0, w=260)
callout(ML + 285, y - 6, [
    "!Grenzwert = 5",
    "Arzătorul se oprește la",
    "consemn + 5 °C.",
    "",
    "!Schaltdifferenz = 1",
    "Repornește sub consemn + 4 °C.",
    "",
    "!Range-Verhalten = Relais AUS",
    "Sondă întreruptă → releul cade",
    "→ arzătorul se oprește (siguranță).",
    "",
    "!LK-Istwert / LK-Sollwert",
    "Compară temperatura reală a",
    "regulatorului 1 cu consemnul lui.",
], w=200)
y = yb - 30
c.setFont("AB", 11)
c.drawString(ML, y, "De ce „LK-Typ 5” (lk5)?")
y -= 16
y = para(ML, y,
         "Contactul 2:5–2:6 este un contact normal deschis legat ÎN SERIE cu autorizarea arzătorului (T1–T2). "
         "Ca arzătorul să poată funcționa, releul trebuie să fie ATRAS cât timp temperatura este sub "
         "consemn + 5 °C și să CADĂ peste această valoare. Asta este exact funcția lk5 (manual pag. 53): "
         "„Ein” sub w + AL. Cu lk6 ar fi invers – arzătorul ar porni doar când e deja prea cald.", 10)
y -= 10
# diagrama lk5
gx, gy, gw, gh = ML + 40, y - 120, 300, 100
c.setStrokeColor(black)
c.line(gx, gy, gx + gw, gy)
c.line(gx, gy, gx, gy + gh)
c.setFont("A", 8)
c.drawString(gx - 30, gy + gh - 22, "atras")
c.drawString(gx - 30, gy + 2, "căzut")
c.drawString(gx + gw + 4, gy - 3, "temperatura x")
wx = gx + 120
alx = gx + 200
c.setDash(3, 3)
c.line(wx, gy, wx, gy + gh)
c.line(alx, gy, alx, gy + gh)
c.setDash()
c.drawCentredString(wx, gy - 12, "w (consemn)")
c.drawCentredString(alx, gy - 12, "w + 5 °C")
c.setStrokeColor(ACC)
c.setLineWidth(2.2)
c.line(gx, gy + gh - 25, alx, gy + gh - 25)
c.line(alx, gy + gh - 25, alx, gy + 1)
c.line(alx, gy + 1, gx + gw, gy + 1)
c.setLineWidth(1)
c.setStrokeColor(black)
c.setFont("A", 8.5)
c.drawString(gx + 10, gy + gh - 18, "releu atras = contact 2:5–2:6 închis = arzător PERMIS")
c.drawString(alx + 6, gy + 12, "arzător OPRIT")
c.showPage()

# ---------------------------------------------------------------- pagina 7
header("6. Parametri   ·   7. Verificare")
y = H - 85
y = para(ML, y, "Menü → Parameterebene (cod 0001) → Regler 1 → Parametersatz 1", 11, "MB", color=ACC)
y -= 6
yb = screen(ML, y, "Regler 1 / Parametersatz 1", [
    ("Reglerstruktur 1", "PID"), ("Proportionalbereich", "> 0"), ("Vorhaltzeit", "... s"),
    ("Nachstellzeit", "... s"), ("Kontaktabstand", "0...2"), ("Stellgliedlaufzeit", "= cursa servo"),
    ("Stellgradbegrenzung", "100 %")], sel=5, w=260)
callout(ML + 285, y - 6, [
    "!Reglerstruktur: PI sau PID",
    "(la 3Pkt.Schritt doar acestea).",
    "!Proportionalbereich > 0",
    "La 0 regulatorul nu reglează!",
    "!Kontaktabstand",
    "Zonă moartă între „+” și „−”.",
    "!Stellgliedlaufzeit",
    "Timpul în care servomotorul",
    "arzătorului merge min → max",
    "(din fabrică 60 s). Măsurați-l",
    "cu cronometrul sau luați-l din",
    "documentația Weishaupt WG30.",
], w=200)
y = yb - 22
y = para(ML, y, "Valorile PID existente în aparat (Xp, Tn, Tv) au fost reglate la punerea în funcțiune – "
         "NU le modificați decât dacă reglajul oscilează.", 9.5, "AI", color=GREY)
y -= 10
c.setFont("AB", 12)
c.setFillColor(ACC)
c.drawString(ML, y, "7. Verificarea în funcționare")
c.setFillColor(black)
y -= 18
checks = [
    ("Cuptor rece, program pornit:", "pe ecran apare simbolul „Stellglied auf”; LED/releul K8 (2:7–2:8) "
     "pulsează; servomotorul arzătorului DESCHIDE (crește puterea)."),
    ("Temperatura aproape de consemn:", "„+” și „−” (K8/K3) pulsează scurt și alternativ; servomotorul face "
     "pași mici."),
    ("Consemn coborât sub temperatura reală:", "apare „Stellglied zu”; releul K3 (3:5–3:6) pulsează; "
     "servomotorul ÎNCHIDE."),
    ("Temperatura > consemn + 5 °C:", "releul K2 cade, contactul 2:5–2:6 se deschide, arzătorul se oprește "
     "(autorizarea T1–T2 întreruptă). Repornește sub consemn + 4 °C."),
    ("Segment de program cu SK1:", "releul K9 (3:7–3:8) atras, clapeta de aer evacuat se deschide complet."),
    ("Ecran „Binärausgänge”:", "din ecranul principal → „Binärausgänge” se vede starea fiecărei ieșiri "
     "(1…12) – util pentru a verifica pe ce ieșire apare comanda."),
]
for t1, t2 in checks:
    c.setFont("AB", 9.5)
    c.rect(ML, y - 1, 8, 8, fill=0, stroke=1)
    c.drawString(ML + 14, y, t1)
    y = para(ML + 14, y - 13, t2, 9.5)
    y -= 4
y -= 6
callout(ML, y, [
    "!Dacă ceva nu corespunde",
    "Reveniți la configurația fotografiată inițial. Schema electrică de referință: 06-11396-00, foile 6 (arzător),",
    "9 (Logoscreen) și 15 (IMAGO 500). Manual JUMO: B70.3590 – pag. 16, 35, 46, 53, 56–57.",
], w=W - 2 * ML)
c.showPage()

# ---------------------------------------------------------------- pagina 8
header("8. Intrarea sondei PT100 (In 1) + recalibrarea")
y = H - 85
y = para(ML, y, "Secțiunile 8–10 provin din punerea efectivă în funcțiune a acestui regulator – nu doar din schemă. "
         "Sunt capcanele reale întâlnite la reglaj.", 10, "AI", color=GREY)
y -= 8
y = para(ML, y, "Konfiguration → Analogeingänge → Analogeingang 1", 11, "MB", color=ACC)
y -= 6
yb = screen(ML, y, "Analogeingang 1", [
    ("Fühlerart", "Wid. 3-Leiter"), ("Linearisierung", "Pt100"), ("Offset", "0"),
    ("Messanfang", "0"), ("Messende", "250"), ("Filter", "0,6 s")], sel=0, w=260)
callout(ML + 285, y - 6, [
    "!Sonda B10 (aer recirculat)",
    "PT100 pe 3 fire:",
    "• 2 fire roșii = comune",
    "   (borne 3 și 4)",
    "• 1 fir alb = singur (borna 2)",
    "",
    "!Linearisierung = Pt100",
    "La temp. camerei, cu ~110 Ω,",
    "trebuie să arate ~25 °C.",
], w=200)
y = yb - 30
y = para(ML, y, "Analogeingang 1 → Nachkalibrierung   (capcana nr. 1!)", 11, "MB", color=RED)
y -= 6
yb = screen(ML, y, "Nachkalibrierung", [("Anfangswert", "0"), ("Endwert", "1")], sel=0, w=260)
callout(ML + 285, y - 6, [
    "!O recalibrare greșită aici",
    "a făcut aparatul să afișeze",
    "262 °C în loc de 27 °C!",
    "",
    "!Anulare: pune Anfangswert",
    "și Endwert EGALE → aparatul",
    "le resetează la 0 și 1",
    "(fără nicio corecție).",
], w=200)
y = yb - 26
y = callout(ML, y, [
    "!De ce păcălește recalibrarea",
    "Aplică o corecție cu PANTĂ (afișat = pantă × măsurat + deplasare). Dacă punctele sunt greșite, valoarea",
    "afișată e complet aiurea, deși sonda e bună. Un Offset normal (în grade, 1:1) NU repară asta – offsetul e",
    "doar pentru ±1–2 °C la final. Ordinea de verificare: 1) Nachkalibrierung, 2) Linearisierung, 3) Offset.",
], w=W - 2 * ML)
c.showPage()

# ---------------------------------------------------------------- pagina 9
header("9. Depanare – probleme reale și soluții")
y = H - 85
y = para(ML, y, "Probleme întâlnite la reglajul acestui regulator, cu cauza și remediul. "
         "„CRITIC” = cele care fac regulatorul să pară „mort” (nu comandă nimic).", 10)
y -= 12
items = [
    ("Afișează ~262 °C (mult prea mult)",
     "Nachkalibrierung greșită pe Analogeingang 1.",
     "Anulează: Anfangswert = Endwert → devin 0 / 1 (pag. 8)."),
    ("CRITIC – Sollwert urmărește Istwert (merg împreună)",
     "Programm-Sollwert = Abgeschaltet → regulatorul e cu valoare fixă și urmărește valoarea reală.",
     "Regler 1 → Eingänge → Programm-Sollwert = Sollw.1 PK1."),
    ("CRITIC – Nu comandă deloc clapeta arzătorului",
     "Reglerart = 2PKT (doar on/off), SAU Proportionalbereich (Xp) = 0, SAU Stellgrad Ende / limită max = 0.",
     "Reglerart = 3Pkt.Schritt; Xp > 0 (ex. 10); Stellgradbegrenzung / Stellgrad Ende = 100."),
    ("CRITIC – Clapeta SCADE puterea când cuptorul e rece",
     "Wirksinn = Direkt (răcire) în loc de încălzire.",
     "Regler 1 → Konfiguration → Wirksinn = Invers."),
    ("Stellgrad (%) nu se afișează nicăieri",
     "La 3Pkt.Schritt fără potențiometru de poziție NU există Stellgrad – e normal.",
     "Urmărește comanda pe Br.+/Br.− sau pe relee (Out2/Out3), nu pe un procent."),
    ("Nu intră în manual (săgețile schimbă consemnul)",
     "Verriegelung Hand = Gesperrt (manual blocat).",
     "Regler 1 → Konfiguration → Verriegelung Hand = Frei."),
]
GRN = HexColor("#1A7F45")
for sym, cau, rem in items:
    y = para(ML, y, sym, 10, "AB", color=ACC)
    y = para(ML + 14, y - 1, "Cauză: " + cau, 9.3)
    y = para(ML + 14, y, "Remediu: " + rem, 9.3, color=GRN)
    y -= 7
y -= 2
callout(ML, y, [
    "!Aparatul își salvează singur setările",
    "Configurația, parametrii și programele se scriu în memoria internă (EEPROM) și NU se pierd la oprire.",
    "Nu-ți trebuie cablu/PC pentru asta – cablul Setup e doar pentru o copie externă. Ieși din meniuri cu",
    "EXIT scurt ca să se salveze.",
], w=W - 2 * ML)
c.showPage()

# ---------------------------------------------------------------- pagina 10
header("10. Test pe banc (fără cuptor)")
y = H - 85
y = para(ML, y, "Verifică regulatorul izolat de cuptor, simulând sonda cu o cutie de rezistențe (decade box) sau un "
         "potențiometru ~200 Ω pe Analogeingang 1.", 10.5)
y -= 6
c.setFont("AB", 10.5)
c.setFillColor(ACC)
c.drawString(ML, y, "Montajul sondei simulate (3 fire, ca în aparat)")
c.setFillColor(black)
y -= 15
y = para(ML + 12, y, "• cutia de rezistențe între borna 2 (alb) și borna 3 (roșu)\n"
         "• un fir-punte între bornele 3 și 4 (cele 2 roșii sunt comune, ~0 Ω între ele)", 9.8)
y -= 4
y = para(ML, y, "Valori Pt100 (ce trebuie să afișeze aparatul):", 10, "AB")
y -= 2
rows = [
    ("100,0 Ω", "0 °C"), ("109,7 Ω", "25 °C"), ("119,4 Ω", "50 °C"),
    ("138,5 Ω", "100 °C"), ("157,3 Ω", "150 °C"), ("175,9 Ω", "200 °C"),
]
y = table(ML, y, ["Rezistență pe cutie", "Afișaj așteptat"], rows, [150, 120])
y -= 18
c.setFont("AB", 10.5)
c.setFillColor(ACC)
c.drawString(ML, y, "Cum vezi comanda arzătorului pe banc")
c.setFillColor(black)
y -= 15
y = para(ML + 12, y,
         "Pe ecranul cuptorului, în dreapta, apar două indicatoare de poziție a ieșirilor: K1 (sus) și K2 (jos).", 9.8)
y -= 1
y = para(ML + 12, y,
         "• K1 (sus) = „+” (DESCHIDE / Br.+): comută intermitent când Istwert < Sollwert (cere putere).\n"
         "• K2 (jos) = „−” (ÎNCHIDE / Br.−): comută când temperatura crește / depășește consemnul.", 9.8)
y -= 3
y = para(ML + 12, y,
         "Adevărul sigur: multimetru pe continuitate pe Out2 (2:7–2:8 = Br.+) – pulsează când e rece; "
         "Out3 (3:5–3:6 = Br.−) – pulsează când e cald.", 9.8)
y -= 8
y = callout(ML, y, [
    "!De ce comută „închide” chiar dacă ești sub consemn",
    "Regulatorul e PID: componenta derivativă (Vorhaltzeit) reacționează la VITEZA de creștere. Când atingi",
    "sonda cu mâna, temperatura urcă brusc → derivata comandă scurt „închide” (K2), ca să nu depășească.",
    "În cuptorul real, unde temperatura crește lent, nu vei vedea această „nervozitate”. E comportament normal.",
], w=W - 2 * ML)
y -= 12
y = para(ML, y, "Pornirea pe banc: fără Easy, nicio intrare binară nu ține „anulare”, deci programul pornește "
         "direct din tasta Start a IMAGO. În cuptor se pornește din butonul „Automatik Ein” (Easy pornește "
         "ventilatoarele și dă Start către IMAGO).", 9.5, "AI", color=GREY)
c.showPage()

c.save()
print("OK", OUT)
