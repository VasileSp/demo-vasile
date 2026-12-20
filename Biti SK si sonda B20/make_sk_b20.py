# -*- coding: utf-8 -*-
"""Genereaza IMAGO500_Biti_SK_si_Sonda_B20.pdf
Bitii contactelor de comanda (Steuerkontakte SK1...SK8) din programele IMAGO 500, unde actioneaza
in schema electrica 06-11396-00, si folosirea / programarea sondei de obiect B20.
Rulare:  python make_sk_b20.py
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

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "IMAGO500_Biti_SK_si_Sonda_B20.pdf")
W, H = A4
ML = 50
CW = W - 2 * ML
ACC = HexColor("#0B5394")
GREY = HexColor("#555555")
LIGHT = HexColor("#EEF3F8")
YEL = HexColor("#FFF6C8")
PINK = HexColor("#FDE7E9")
RED = HexColor("#B00020")
GRN = HexColor("#1A7F45")
ON = HexColor("#2F6FD6")
OFF = HexColor("#D9DEE5")

SC_BG = HexColor("#F4F4F4")
SC_TITLE = HexColor("#1F3C88")
SC_SEL = HexColor("#2F6FD6")
SC_SOFT = HexColor("#BFC7D1")
SC_FRAME = HexColor("#2B2B2B")

c = canvas.Canvas(OUT, pagesize=A4)
c.setTitle("IMAGO 500 - bitii SK din program si sonda B20")
c.setAuthor("Cuptor impregnare AHT 7500-gk 2 (53-11396)")
page = [0]


def header(title):
    page[0] += 1
    c.setFillColor(ACC)
    c.rect(0, H - 52, W, 52, fill=1, stroke=0)
    c.setFillColor(white)
    fs = 15
    while pdfmetrics.stringWidth(title, "AB", fs) > W - 2 * ML - 190:
        fs -= 0.5
    c.setFont("AB", fs)
    c.drawString(ML, H - 33, title)
    c.setFont("A", 8)
    c.drawRightString(W - ML, H - 33, "IMAGO 500 · Cuptor AHT 7500-gk 2 · 53-11396")
    c.setFillColor(GREY)
    c.setFont("A", 8)
    c.drawString(ML, 25, "Biții SK și sonda B20 · schema 06-11396-00 · manual cuptor cap. 6 · JUMO B70.3590")
    c.drawRightString(W - ML, 25, "Pagina %d" % page[0])
    c.setFillColor(black)


def para(x, y, text, size=10, font="A", width=None, lead=None, color=black):
    width = width or (W - 2 * ML - (x - ML))
    lead = lead or size * 1.35
    c.setFont(font, size)
    c.setFillColor(color)
    for raw in text.split("\n"):
        line = ""
        for w_ in raw.split(" "):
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


def title2(y, t):
    c.setFont("AB", 11.5)
    c.setFillColor(ACC)
    c.drawString(ML, y, t)
    c.setFillColor(black)
    return y - 16


def path(y, t):
    return para(ML, y, t, 10, "MB", color=ACC) - 4


def box(x, y, w, h, fill, stroke=None):
    c.setFillColor(fill)
    if stroke:
        c.setStrokeColor(stroke)
    c.roundRect(x, y, w, h, 4, fill=1, stroke=1 if stroke else 0)
    c.setFillColor(black)
    c.setStrokeColor(black)


def callout(x, y, lines, w=200, fill=YEL):
    lead = 11.5
    h = lead * len(lines) + 10
    box(x, y - h, w, h, fill, HexColor("#C9B458"))
    yy = y - 14
    for t in lines:
        c.setFont("AB" if t.startswith("!") else "A", 8.6)
        c.drawString(x + 7, yy, t.lstrip("!"))
        yy -= lead
    return y - h


def table(x, y, cols, rows, widths, size=8.6, rh=15, mono=(), head_fill=ACC):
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
            c.setFont("MB" if j in mono else "A", size)
            c.drawString(cx + 4, y - rh + 4.5, t)
            cx += wd
        y -= rh
    c.setStrokeColor(HexColor("#AAAAAA"))
    c.rect(x, y, sum(widths), rh * (len(rows) + 1), fill=0, stroke=1)
    c.setStrokeColor(black)
    return y - 10


def screen(x, y, title, rows, sel=None, w=250, foot=("", "", "", "EXIT"), note=None):
    rh = 15
    hh = 18 + rh * len(rows) + 8 + 16
    c.setFillColor(SC_FRAME)
    c.roundRect(x - 6, y - hh - 6, w + 12, hh + 12, 5, fill=1, stroke=0)
    c.setFillColor(SC_BG)
    c.rect(x, y - hh, w, hh, fill=1, stroke=0)
    c.setFillColor(SC_TITLE)
    c.rect(x, y - 18, w, 18, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("MB", 9)
    c.drawString(x + 5, y - 13, title)
    yy = y - 22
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


def byte(x, y, bits, label, cell=30):
    """Deseneaza octetul SK8...SK1. bits = sir de 8 caractere, stanga = SK8."""
    c.setFont("AB", 9)
    c.drawString(x, y + 4, label)
    y -= 6
    for i, b in enumerate(bits):
        n = 8 - i
        cx = x + i * cell
        c.setFillColor(ON if b == "1" else OFF)
        c.rect(cx, y - cell, cell - 2, cell, fill=1, stroke=0)
        c.setFillColor(white if b == "1" else black)
        c.setFont("MB", 15)
        c.drawCentredString(cx + cell / 2 - 1, y - cell + 9, b)
        c.setFillColor(black)
        c.setFont("A", 7.5)
        c.drawCentredString(cx + cell / 2 - 1, y - cell - 10, "SK%d" % n)
    return y - cell - 14


# ================================================================ pagina 1
header("1. Biții „Steuerkontakte” din program")
y = H - 85
c.setFont("AB", 19)
c.setFillColor(ACC)
c.drawString(ML, y, "SK1 este bitul din DREAPTA (LSB)")
c.setFillColor(black)
y -= 22
y = para(ML, y,
         "Fiecare segment (Abschnitt) dintr-un program IMAGO are un câmp de 8 cifre 0/1: contactele de comandă "
         "(Steuerkontakte). „1” = contactul este activ (EIN) pe toată durata segmentului, „0” = inactiv. "
         "Cuptorul folosește SK1…SK5; SK6…SK8 sunt libere.", 10)
y -= 6
y = callout(ML, y, [
    "!Dovada din manualul JUMO IMAGO 500 (B70.3590, pag. 27, „Programmeditor”)",
    "Câmpul se numește „Steuerkontakte 8...1 (1=Ein)” → de la stânga la dreapta: SK8, SK7, … , SK2, SK1.",
    "Contactele 9…16 nu apar pe ecranul aparatului (doar în programul Setup) – pe ecran se vede octetul de jos.",
], w=CW)
y -= 22
y = byte(ML + 10, y, "00000111", "Segmentul 1 al Programului 01:  00000111  →  SK3, SK2, SK1")
byte(ML + 290, y + 50, "00000010", "Segmentul 2:  00000010  →  SK2")
y -= 18
y = para(ML, y, "Verificare de bun-simț: dacă s-ar citi invers, 00000111 ar însemna SK6, SK7, SK8 – contacte fără nicio "
         "funcție în cuptor (manual cuptor pag. 29: „sunt folosite SK1–SK5”). Citit cu SK1 în dreapta, programul face "
         "exact ce descrie manualul cuptorului la pag. 31.", 9.6, "AI", color=GREY)
y -= 10
y = title2(y, "Rolul fiecărui bit (manual cuptor pag. 29)")
y = table(ML, y, ["Bit", "Pondere", "Ce face când e „1” în segment", "Unde acționează"], [
    ("SK1", "1", "deschide complet clapeta de aer evacuat Y3", "ieșire: contact 3:7–3:8 → Easy"),
    ("SK2", "2", "oprește timpul programului cât timp B20 < 150 °C", "intern IMAGO (LK2)"),
    ("SK3", "4", "trece la segmentul următor când B20 ≥ 150 °C", "intern IMAGO (LK2)"),
    ("SK4", "8", "oprește timpul programului cât timp B20 < 100 °C", "intern IMAGO (LK5)"),
    ("SK5", "16", "trece la segmentul următor când B20 ≥ 100 °C", "intern IMAGO (LK5)"),
    ("SK6…8", "32…128", "nefolosite", "–"),
], [48, 50, 240, 157], mono=(0, 1))
y -= 10
y = para(ML, y, "Ponderea contează doar dacă programul se citește din Setup sau prin Modbus (valoare zecimală): "
         "00000111 = 1+2+4 = 7, 00000010 = 2. Pe ecranul aparatului se lucrează direct cu cifrele 0/1.",
         9, "AI", color=GREY)
y -= 10
y = title2(y, "Programul 01 decodat (manual cuptor pag. 30–31)")
y = table(ML, y, ["Segm.", "Consemn", "Timp", "SK 8…1", "Ce se întâmplă"], [
    ("1", "170 °C", "00:00:10", "00000111", "clapetă deschisă; timp oprit până B20 = 150 °C; apoi salt"),
    ("2", "170 °C", "08:00:00", "00000010", "8 h la 170 °C, clapetă închisă; timp oprit dacă B20 < 150 °C"),
], [42, 58, 62, 70, 263], mono=(1, 2, 3))
y -= 8
y = para(ML, y, "170 °C este consemnul AERULUI (sonda B10, reglează arzătorul). 150 °C este pragul PIESEI (sonda B20, "
         "comparatorul LK2). Sunt două lucruri diferite. Timpul de 10 s din segmentul 1 nu contează – SK2 îl ține pe loc.",
         9.5)
c.showPage()

# ================================================================ pagina 2
header("2. Unde acționează biții în schema electrică")
y = H - 85
y = title2(y, "SK1 – singurul bit care iese din IMAGO")
y = para(ML, y, "Konfiguration → Ausgänge → Binärausgang 9 → Funktion = „Steuerk. 1P”. Ieșirea 9 este al doilea "
         "releu de pe placa OUT 3 (regula JUMO: contact N:7–N:8 = ieșirea N+6).", 9.8)
y -= 10
# lant SK1
steps = [("SK1 = 1", "în segment"), ("Bin.Ausg. 9", "contact 3:7–3:8"), ("Easy R10", "intrare A2.1"),
         ("Easy Q5 → K51", "deschide"), ("Clapetă Y3", "Joventa 24 V")]
bw, gap = 88, 13
for i, (a, b) in enumerate(steps):
    x = ML + i * (bw + gap)
    box(x, y - 40, bw, 40, LIGHT, ACC)
    c.setFont("AB", 9)
    c.drawCentredString(x + bw / 2, y - 17, a)
    c.setFont("A", 8)
    c.drawCentredString(x + bw / 2, y - 31, b)
    if i < len(steps) - 1:
        c.setStrokeColor(ACC)
        c.setLineWidth(1.5)
        c.line(x + bw + 1, y - 20, x + bw + gap - 2, y - 20)
        c.setFillColor(ACC)
        p = c.beginPath()
        ax = x + bw + gap - 1
        p.moveTo(ax, y - 20); p.lineTo(ax - 5, y - 17); p.lineTo(ax - 5, y - 23); p.close()
        c.drawPath(p, fill=1, stroke=0)
        c.setFillColor(black)
        c.setLineWidth(1)
        c.setStrokeColor(black)
y -= 52
y = para(ML, y, "SK1 = 0 → contactul 3:7–3:8 deschis → Easy comandă Q6 → K50 → clapeta Y3 se ÎNCHIDE.", 9.8, "AB")
y -= 4
y = para(ML, y, "Pe ecranul IMAGO (manual cuptor pag. 26) simbolul „Abluftklappe offen / geschlossen” arată starea SK1.",
         9.5)
y -= 14
y = title2(y, "SK2…SK5 – rămân în interiorul IMAGO")
y = para(ML, y, "SK2…SK5 nu au borne și nu trimit nimic la Easy sau la arzător. Ele lucrează împreună cu comparatoarele "
         "LK2 (150 °C) și LK5 (100 °C), care urmăresc sonda B20 (In 2), și acționează asupra generatorului de program: "
         "oprire timp (Programmstopp) sau salt la segmentul următor (Abschnittswechsel).", 9.8)
y -= 6
y = callout(ML, y, [
    "!Efectul indirect la arzător",
    "Cât timp SK2 ține programul pe loc, consemnul de aer rămâne cel al segmentului curent (170 °C) – arzătorul este",
    "reglat de IMAGO după B10 ca de obicei. B20 NU comandă direct puterea arzătorului.",
], w=CW)
y -= 18
y = title2(y, "Toate contactele IMAGO legate în schemă")
y = table(ML, y, ["Contact / borne", "Ieșire / intrare IMAGO", "Funcție", "Merge la"], [
    ("1:5–1:6", "Bin.Ausg. 1", "„Program start” (de citit în aparat)", "Easy R8"),
    ("1:7–1:8", "Bin.Ausg. 7", "ProgrammendeP – program terminat", "Easy R9 → H4, post-ventilare"),
    ("2:5–2:6", "Bin.Ausg. 2", "LK1 – arzător oprit la consemn + 5 °C", "arzător T1–T2 (în serie)"),
    ("2:7–2:8", "Bin.Ausg. 8", "1.Ausgang R1 – „+”", "arzător T6 → T8"),
    ("3:5–3:6", "Bin.Ausg. 3", "2.Ausgang R1 – „−”", "arzător T6 → T7"),
    ("3:7–3:8", "Bin.Ausg. 9", "Steuerk. 1P – SK1", "Easy R10 → Q5/Q6 → Y3"),
    ("33–34", "Bin.Ein. 1", "ProgrammstartP", "de la S1 → K100"),
    ("35–36", "Bin.Ein. 2", "ProgrammabbruchP", "de la S2 → K101"),
    ("37–38", "Bin.Ein. 3", "Prg.Auto/Hand Umsch.P", "de la S3 → K102"),
    ("2:2 / 2:3 / 2:4", "Analog.Ein. 2", "sonda B20 Pt100, 3 fire", "piesa din cuptor"),
], [82, 92, 185, 136], mono=(0,))
y -= 8
para(ML, y, "Lanțul de eliberare T1–T2 al arzătorului: K11 (Easy Q4) · N1 2:5–2:6 (LK1) · K7 (STB B7) · K8 (STB B8).",
     9, "AI", color=GREY)
c.showPage()

# ================================================================ pagina 3
header("3. Sonda de obiect B20 – montaj și conectare")
y = H - 85
y = para(ML, y, "B20 (Objektfühler) este un Pt100 care se introduce în piesa uscată (bobinaj, piesă impregnată). "
         "Ea măsoară temperatura PIESEI, nu a aerului. Reglajul arzătorului se face după sonda de aer B10 (In 1); "
         "B20 servește numai la condițiile programului: „așteaptă până piesa ajunge la 150 / 100 °C”.", 10)
y -= 8
y = title2(y, "Cum se folosește la fiecare șarjă")
y = para(ML + 10, y,
         "1. Sonda B20 se pune în cea mai „grea” piesă (cea mai masivă, care se încălzește ultima), în mijlocul ei, "
         "cu bun contact termic – nu lăsată în aer.\n"
         "2. Cablul se trece astfel încât să nu fie prins de ușă sau de cărucior.\n"
         "3. Înainte de start, pe ecranul de pornire IMAGO (sus stânga, „Objektfühler B20”) trebuie să apară "
         "temperatura camerei (~20–30 °C). O valoare aberantă (−, ----, 250+) = sondă întreruptă / scurtcircuit.\n"
         "4. Se alege programul care folosește pragul potrivit piesei (150 °C cu SK2/SK3 sau 100 °C cu SK4/SK5).\n"
         "5. În timpul segmentului de încălzire, timpul programului stă pe loc și pe ecran apare simbolul de așteptare "
         "B20 – este NORMAL până piesa ajunge la prag.", 9.7)
y -= 8
y = callout(ML, y, [
    "!Dacă B20 nu e pusă în piesă (stă în aer cald)",
    "Ajunge la 150 °C mult prea devreme → programul trece la segmentul de menținere înainte ca miezul piesei să fie",
    "cald, iar cele 8 ore se numără de la un moment greșit. Rezultat: impregnare incomplet întărită.",
], w=CW, fill=PINK)
y -= 16
y = title2(y, "Conectare (schema 06-11396-00)")
y = table(ML, y, ["Element", "Valoare"], [
    ("Intrare IMAGO", "In 2 = Analogeingang 2, bornele 2:2, 2:3, 2:4"),
    ("Schema", "foaia 15: „In 2 PT100 Objekt B20”; firele B20_1…B20_3 vin de la foaia 9"),
    ("Tip sondă", "Pt100, conexiune în 3 fire"),
    ("Fire (ca la In 1)", "1 fir singur (alb) + 2 fire comune (roșii) – verificați culorile pe sondă"),
    ("Între cele 2 fire comune", "~0 Ω (doar rezistența firelor)"),
    ("Între fir singur și comun", "~110 Ω la 25 °C (vezi tabelul de la pagina 4)"),
], [150, 345])
y -= 8
y = para(ML, y, "Bornele exacte ale firului singur / comune pe In 2 se iau după aceeași regulă ca la In 1 (tutorial IMAGO, "
         "pag. 8); schema nu precizează culorile. Măsurați cu ohmmetrul înainte de a conecta.", 9, "AI", color=GREY)
y -= 12
y = title2(y, "În regim manual (Handbetrieb)")
para(ML, y, "Biții SK aparțin programelor. În manual cuptorul merge la un consemn fix, fără program, deci SK2…SK5 nu "
     "acționează: B20 doar se afișează.", 9.7)
c.showPage()

# ================================================================ pagina 4
header("4. Programarea intrării B20 în IMAGO")
y = H - 85
y = path(y, "Konfiguration → Analogeingänge → Analogeingang 2")
yb = screen(ML, y, "Analogeingang 2", [
    ("Fühler", "Wid. 3-Leiter"), ("Linearisierung", "Pt100"), ("Offset", "0"),
    ("Messanfang", "0"), ("Messende", "250"), ("Filter", "0,6 s")], sel=0, w=260)
callout(ML + 285, y - 6, [
    "!Din fabrică In 2 = „Keine Fkt.”",
    "După o resetare intrarea este",
    "OPRITĂ: B20 nu se afișează, iar",
    "LK2 / LK5 nu mai lucrează →",
    "programul nu mai așteaptă piesa.",
    "",
    "!Offset",
    "doar pentru corecții de ±1–2 °C",
    "(comparație cu un termometru).",
], w=210)
y = yb - 26
y = para(ML, y, "Analogeingang 2 → Nachkalibrierung: Anfangswert = 0, Endwert = 1 (fără corecție).", 10, "MB", color=RED)
y = para(ML, y, "O recalibrare greșită dă valori complet aiurea (la In 1 a dat 262 °C în loc de 27 °C). Anulare: "
         "Anfangswert = Endwert → aparatul le readuce la 0 / 1. Ordinea de verificare: Nachkalibrierung, "
         "Linearisierung, Offset.", 9.5)
y -= 10
y = title2(y, "Verificare cu cutie de rezistențe (în locul sondei)")
y = para(ML, y, "Cutia de rezistențe între firul singur și un comun, punte între cele două borne comune:", 9.6)
y -= 2
yt = table(ML, y, ["Rezistență", "Afișaj B20", "Ce testați"], [
    ("100,0 Ω", "0 °C", "punctul zero"),
    ("109,7 Ω", "25 °C", "temperatura camerei"),
    ("138,5 Ω", "100 °C", "pragul LK5"),
    ("157,3 Ω", "150 °C", "pragul LK2"),
    ("175,9 Ω", "200 °C", "peste prag"),
], [80, 80, 140], mono=(0, 1))
callout(ML + 320, y, [
    "!Pentru a trece sigur de prag",
    "LK2: sub 156 Ω → piesa „rece”",
    "      peste 158,5 Ω → „caldă”",
    "LK5: sub 137,5 Ω / peste 139,5 Ω",
    "",
    "Schaltdifferenz = 1 °C (≈0,4 Ω)",
], w=175)
y = yt - 20
y = path(y, "Konfiguration → Limitkomparatoren → 2. și 5. Limitkomparator")
y1 = screen(ML, y, "2. Limitkomparator", [
    ("LK-Funktion", "LK-Typ 7"), ("Grenzwert", "150"), ("Schaltdifferenz", "1"),
    ("Range-Verhalten", "Relais AUS"), ("LK-Istwert", "Analog.Ein. 2"), ("LK-Sollwert", "Abgeschaltet")],
    sel=1, w=235, note="prag piesă 150 °C (manual cuptor pag. 26)")
y2 = screen(ML + 255, y, "5. Limitkomparator", [
    ("LK-Funktion", "LK-Typ 7"), ("Grenzwert", "100"), ("Schaltdifferenz", "1"),
    ("Range-Verhalten", "Relais AUS"), ("LK-Istwert", "Analog.Ein. 2"), ("LK-Sollwert", "Abgeschaltet")],
    sel=1, w=240, note="prag piesă 100 °C (manual cuptor pag. 26)")
y = min(y1, y2) - 28
callout(ML, y, [
    "!lk7 / lk8 compară cu o valoare FIXĂ (Grenzwert), nu cu consemnul (manual JUMO pag. 53)",
    "lk7 = activ peste prag · lk8 = activ sub prag. Dacă aparatul are deja lk8, NU îl schimbați – depinde de cum sunt",
    "legate SK2…SK5 (pagina 5). LK-Istwert trebuie să fie Analog.Ein. 2 (B20), NU Analog.Ein. 1 (B10, aerul).",
    "„Range-Verhalten = Relais AUS”: la sondă întreruptă comparatorul cade → programul rămâne pe loc (sigur).",
], w=CW)
c.showPage()

# ================================================================ pagina 5
header("5. Legătura SK2…SK5 ↔ B20 și programe noi")
y = H - 85
y = callout(ML, y, [
    "!Nedocumentat de furnizor – citiți din aparat înainte de orice resetare",
    "Fotografiați: Binärfunktionen → Steuerkontakt 1…5, Binärfunktionen → 2. și 5. Limitkomparator,",
    "Geber → Programm → Funktionssteuerung, Mathematik-Logik. IMAGO permite două variante:",
], w=CW, fill=PINK)
y -= 14
y = title2(y, "Varianta A – formule Logik (doar cu programul Setup JUMO)")
y = table(ML, y, ["Formulă", "Condiție", "Binärfunktionen → Logik X → Funktion"], [
    ("Logik 1", "SK2 ȘI NU LK2", "ProgrammstoppP"),
    ("Logik 2", "SK3 ȘI LK2", "AbschnittswechselP"),
    ("Logik 3", "SK4 ȘI NU LK5", "ProgrammstoppP"),
    ("Logik 4", "SK5 ȘI LK5", "AbschnittswechselP"),
], [70, 170, 255], mono=(1,))
y -= 12
y = title2(y, "Varianta B – din taste (Geber → Programm → Funktionssteuerung)")
y = table(ML, y, ["Comparator", "Tip / prag", "Activ prin", "Binärfunktion"], [
    ("2. Limitk.", "lk8 · 150 °C", "Steuerkontakt 2", "ProgrammstoppP"),
    ("3. Limitk.", "lk7 · 150 °C", "Steuerkontakt 3", "AbschnittswechselP"),
    ("5. Limitk.", "lk8 · 100 °C", "Steuerkontakt 4", "ProgrammstoppP"),
    ("6. Limitk.", "lk7 · 100 °C", "Steuerkontakt 5", "AbschnittswechselP"),
], [90, 110, 130, 165], mono=(1,))
y = para(ML, y, "Numerele LK3 și LK6 sunt o propunere; aparatul original poate folosi alte comparatoare.", 9, "AI", color=GREY)
y = para(ML, y, "Programmstopp lucrează „pe stare” (ține cât e activ semnalul); Abschnittswechsel lucrează „pe front” "
         "(manual JUMO pag. 58) – saltul se face o singură dată, în momentul atingerii pragului.", 9, "AI", color=GREY)
y -= 12
y = title2(y, "Cum alcătuiți biții pentru un program nou")
y = table(ML, y, ["Ce vreți în segment", "SK 8…1", "Observație"], [
    ("încălzire, clapetă deschisă, așteaptă 150 °C, apoi salt", "00000111", "segm. 1 din Programul 01"),
    ("menținere, timp oprit dacă piesa < 150 °C", "00000010", "segm. 2 din Programul 01"),
    ("încălzire, clapetă deschisă, așteaptă 100 °C, apoi salt", "00011001", "SK5 + SK4 + SK1"),
    ("menținere, timp oprit dacă piesa < 100 °C", "00001000", "SK4"),
    ("doar clapetă deschisă (evacuare solvent)", "00000001", "SK1, timpul curge normal"),
    ("răcire / segment fără condiții", "00000000", "timpul curge normal"),
], [255, 75, 165], mono=(1,))
y -= 8
y = para(ML, y, "Regula: scrieți 1 sub fiecare SK dorit, numărând de la DREAPTA (SK1) spre stânga. Nu combinați SK2/SK3 "
         "cu SK4/SK5 în același segment – două praguri diferite pe aceeași piesă se contrazic.", 9.5)
y -= 10
y = title2(y, "Introducere în aparat (manual cuptor pag. 28, JUMO cap. 5.3.1)")
y = para(ML + 10, y,
         "Tasta Prog → Programm editieren → nr. program → Programmkanal 1 → pentru fiecare segment: Sollwert, Zeit, "
         "apoi câmpul „Steuerkontakte 8...1” – fiecare poziție 0 sau 1. Ieșiți cu EXIT scurt (se salvează în EEPROM).",
         9.5)
y -= 10
y = title2(y, "Test complet pe banc cu Programul 01 (B20 simulată)")
para(ML + 10, y,
     "1. 109,7 Ω (25 °C), pornire program → segment 1, clapetă deschisă (3:7–3:8 închis), timpul stă la 10 s.\n"
     "2. 160 Ω (~158 °C) → salt la segmentul 2, clapeta se închide (3:7–3:8 deschis), timpul de 8 h curge.\n"
     "3. 150 Ω (~131 °C) → timpul segmentului 2 se oprește; înapoi la 160 Ω → timpul continuă.\n"
     "4. Sondă deconectată → programul ar trebui să rămână pe loc (cu Range-Verhalten = Relais AUS).", 9.5)
c.showPage()

c.save()
print("OK", OUT)
