"""Construieste manualul PDF al programului Schema Relee.
   python make_manual.py             -> figuri (matplotlib) + PDF, cu capturile existente din img/
   python make_manual.py --capturi   -> reface intai capturile din program (Chrome fara ecran, SchemaRelee.html#demo-armonici)
Rezultat: Manual_Schema_Relee.pdf aici; construieste.py --portabil il copiaza in folderul portabil.
Textul descrie doar ce face programul acum (fara istoric de modificari)."""
import os, sys, math, subprocess
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Image, Table,
                                TableStyle, PageBreak, KeepTogether)
from reportlab.platypus.tableofcontents import TableOfContents
from PIL import Image as PILImage

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "img")
OUT = os.path.join(HERE, "Manual_Schema_Relee.pdf")
HTML = os.path.join(os.path.dirname(HERE), "SchemaRelee.html")
DATA = "13.12.2026"
os.makedirs(IMG, exist_ok=True)

F = r"C:\Windows\Fonts"
pdfmetrics.registerFont(TTFont("A", os.path.join(F, "arial.ttf")))
pdfmetrics.registerFont(TTFont("AB", os.path.join(F, "arialbd.ttf")))
pdfmetrics.registerFont(TTFont("AI", os.path.join(F, "ariali.ttf")))
pdfmetrics.registerFont(TTFont("M", os.path.join(F, "consola.ttf")))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("A", normal="A", bold="AB", italic="AI", boldItalic="AB")

AC = colors.HexColor("#0e7490")
ST = {
    "t": ParagraphStyle("t", fontName="AB", fontSize=26, leading=32, alignment=TA_CENTER, textColor=colors.HexColor("#0f172a")),
    "st": ParagraphStyle("st", fontName="A", fontSize=13, leading=18, alignment=TA_CENTER, textColor=colors.HexColor("#475569")),
    "h1": ParagraphStyle("h1", fontName="AB", fontSize=17, leading=22, spaceBefore=6, spaceAfter=8, textColor=AC),
    "h2": ParagraphStyle("h2", fontName="AB", fontSize=12.5, leading=16, spaceBefore=10, spaceAfter=4, textColor=colors.HexColor("#0f172a")),
    "p": ParagraphStyle("p", fontName="A", fontSize=10, leading=14, spaceAfter=5),
    "b": ParagraphStyle("b", fontName="A", fontSize=10, leading=13.5, leftIndent=14, bulletIndent=4, spaceAfter=2),
    "f": ParagraphStyle("f", fontName="A", fontSize=10.5, leading=15, alignment=TA_CENTER, spaceBefore=3, spaceAfter=6, textColor=colors.HexColor("#1e3a8a")),
    "c": ParagraphStyle("c", fontName="AI", fontSize=8.8, leading=11, alignment=TA_CENTER, textColor=colors.HexColor("#475569"), spaceAfter=8),
    "n": ParagraphStyle("n", fontName="A", fontSize=9.5, leading=13, backColor=colors.HexColor("#ecfeff"), borderColor=AC, borderWidth=.6, borderPadding=6, spaceBefore=6, spaceAfter=10),
    "m": ParagraphStyle("m", fontName="M", fontSize=7.6, leading=9.6, backColor=colors.HexColor("#f8fafc"), borderPadding=5, spaceBefore=4, spaceAfter=8),
    "td": ParagraphStyle("td", fontName="A", fontSize=8.8, leading=11),
    "th": ParagraphStyle("th", fontName="AB", fontSize=8.8, leading=11, textColor=colors.white),
}
S = []
def H1(t): S.append(PageBreak()); S.append(Paragraph(t, ST["h1"]))
def H2(t): S.append(Paragraph(t, ST["h2"]))
def P(t): S.append(Paragraph(t, ST["p"]))
def B(*l):
    for t in l: S.append(Paragraph(t, ST["b"], bulletText="•"))
def FORM(t): S.append(Paragraph(t, ST["f"]))
def NOTA(t): S.append(Paragraph(t, ST["n"]))
def MONO(t): S.append(Paragraph(t.replace(" ", "&nbsp;").replace("\n", "<br/>"), ST["m"]))
def TAB(rows, w, head=True):
    d = [[Paragraph(str(c), ST["th"] if (head and i == 0) else ST["td"]) for c in r] for i, r in enumerate(rows)]
    t = Table(d, colWidths=[x * cm for x in w], repeatRows=1 if head else 0)
    st = [("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#cbd5e1")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")])]
    if head: st.append(("BACKGROUND", (0, 0), (-1, 0), AC))
    t.setStyle(TableStyle(st)); S.append(t); S.append(Spacer(1, 8))
def IMGF(f, w, cap):
    p = os.path.join(IMG, f); im = PILImage.open(p); h = w * im.height / im.width
    S.append(KeepTogether([Image(p, w * cm, h * cm), Paragraph(cap, ST["c"])]))

# ---------------- figuri explicative ----------------
plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.grid": True, "grid.color": "#e2e8f0", "axes.edgecolor": "#94a3b8"})
SP = {"6 pulsuri fara bobina": {5: .60, 7: .38, 11: .08, 13: .06, 17: .04, 19: .03, 23: .02, 25: .02},
      "6 pulsuri cu bobina de retea": {5: .30, 7: .10, 11: .06, 13: .04, 17: .03, 19: .02, 23: .015, 25: .01},
      "12 pulsuri": {11: .08, 13: .05, 23: .02, 25: .015},
      "monofazat (PC, LED, surse)": {3: .75, 5: .5, 7: .27, 9: .12, 11: .07, 13: .05, 15: .04, 17: .03, 19: .02, 21: .015, 23: .01, 25: .01}}
t = np.linspace(0, .02, 800); w = 2 * np.pi * 50; ms = t * 1000

def fig1():
    f1 = 100 * np.sin(w * t); f5 = 20 * np.sin(5 * w * t + np.pi); f7 = 14 * np.sin(7 * w * t)
    fig, ax = plt.subplots(figsize=(8, 3.1))
    ax.plot(ms, f1, "--", color="#94a3b8", label="fundamentala 50 Hz (100 %)")
    ax.plot(ms, f5, color="#f97316", lw=1, label="armonica 5, 250 Hz (20 %)")
    ax.plot(ms, f7, color="#16a34a", lw=1, label="armonica 7, 350 Hz (14 %)")
    ax.plot(ms, f1 + f5 + f7, color="#b91c1c", lw=2.2, label="suma = forma reala (THD 24 %)")
    ax.set_xlabel("timp [ms]"); ax.set_ylabel("valoare instantanee [%]"); ax.legend(loc="upper right", fontsize=7.5); ax.set_xlim(0, 20)
    fig.tight_layout(); fig.savefig(os.path.join(IMG, "fig1_suma.png"), dpi=170); plt.close(fig)

def fig2():
    fig, axs = plt.subplots(2, 2, figsize=(8, 4.6), sharey=True)
    H = list(range(2, 26))
    for ax, (n, sp) in zip(axs.flat, SP.items()):
        v = [sp.get(h, 0) * 100 for h in H]
        ax.bar(H, v, color="#0284c7"); ax.set_title(f"{n}  (THDi {math.sqrt(sum(k*k for k in sp.values()))*100:.0f} %)", fontsize=9)
        ax.set_xticks([3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25]); ax.set_ylim(0, 80)
    for ax in axs[:, 0]: ax.set_ylabel("% din fundamentala")
    for ax in axs[1]: ax.set_xlabel("ordinul armonicii h")
    fig.tight_layout(); fig.savefig(os.path.join(IMG, "fig2_spectre.png"), dpi=170); plt.close(fig)

def fig3():
    sp = SP["monofazat (PC, LED, surse)"]; fig, ax = plt.subplots(figsize=(8, 3.2)); cul = ["#a16207", "#111827", "#6b7280"]; tot = 0
    for k in range(3):
        a = -2 * np.pi * k / 3; i = 10 * np.sin(w * t + a) + sum(10 * sp[h] * np.sin(h * (w * t + a)) for h in sp)
        tot = tot + i; ax.plot(ms, i, color=cul[k], lw=1.1, label=f"curent L{k+1}")
    ax.plot(ms, tot, color="#2563eb", lw=2.4, label="curent in nul = suma")
    ax.set_xlabel("timp [ms]"); ax.set_ylabel("curent [A]"); ax.set_xlim(0, 20); ax.legend(fontsize=7.5, loc="upper right", ncol=2)
    fig.tight_layout(); fig.savefig(os.path.join(IMG, "fig3_nul.png"), dpi=170); plt.close(fig)

def fig4():
    z50 = 1 / 50; R = z50 / math.sqrt(17); h = np.linspace(1, 25, 1200)
    Zr = R + 1j * 4 * R * h
    Q = 40e3; U = 230; B = Q / (3 * U * U)
    Yc = 1j * B * h; Yd = 1j * B * h / (1 - .07 * h * h)
    fig, ax = plt.subplots(figsize=(8, 3.4))
    ax.plot(h, abs(Zr) * 1000, color="#64748b", lw=1.6, label="doar reteaua (Scc 7,9 MVA)")
    ax.plot(h, abs(1 / (1 / Zr + Yc)) * 1000, color="#dc2626", lw=2, label="retea + condensatoare 40 kvar, fara dezacord")
    ax.plot(h, abs(1 / (1 / Zr + Yd)) * 1000, color="#16a34a", lw=2, label="retea + condensatoare cu bobine p = 7 %")
    for x in (5, 7, 11, 13, 17, 19, 23, 25): ax.axvline(x, color="#cbd5e1", lw=.8, ls=":")
    ax.set_yscale("log"); ax.set_xlabel("ordinul armonicii h  (frecventa = h x 50 Hz)"); ax.set_ylabel("|Z| vazuta de armonici [mΩ]")
    ax.set_xlim(1, 25); ax.legend(fontsize=7.5, loc="upper left")
    fig.tight_layout(); fig.savefig(os.path.join(IMG, "fig4_rezonanta.png"), dpi=170); plt.close(fig)

def capturi():
    ch = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if not os.path.exists(ch): ch = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    url = "file:///" + HTML.replace("\\", "/")
    for v in ("", "-u", "-schema"):
        subprocess.run([ch, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1600,1000", "--virtual-time-budget=6000",
                        "--screenshot=" + os.path.join(IMG, f"demo{v}.png"), url + "#demo-armonici" + v], capture_output=True, timeout=120)

def decupaj():
    PILImage.open(os.path.join(IMG, "demo.png")).crop((290, 70, 1310, 930)).save(os.path.join(IMG, "c_dialog.png"))
    PILImage.open(os.path.join(IMG, "demo-u.png")).crop((290, 120, 1310, 580)).save(os.path.join(IMG, "c_tensiune.png"))
    PILImage.open(os.path.join(IMG, "demo-schema.png")).crop((236, 72, 1000, 470)).save(os.path.join(IMG, "c_schema.png"))
    PILImage.open(os.path.join(IMG, "demo-schema.png")).crop((282, 118, 385, 158)).resize((412, 160), PILImage.LANCZOS).save(os.path.join(IMG, "c_aparat.png"))

if "--capturi" in sys.argv: capturi()
fig1(); fig2(); fig3(); fig4(); decupaj()

# ---------------- continut ----------------
S += [Spacer(1, 5 * cm), Paragraph("Schema Relee", ST["t"]), Spacer(1, 10),
      Paragraph("Editor si simulator de scheme electrice cu relee, contactoare si aparataj de forta", ST["st"]), Spacer(1, 6),
      Paragraph("Manual de utilizare, cu capitol extins despre analiza armonicilor", ST["st"]), Spacer(1, 3 * cm),
      Paragraph(DATA, ST["st"])]
S.append(PageBreak()); S.append(Paragraph("Cuprins", ParagraphStyle("hc", parent=ST["h1"])))
toc = TableOfContents(); toc.levelStyles = [ParagraphStyle("t1", fontName="AB", fontSize=10.5, leading=15, leftIndent=0),
                                            ParagraphStyle("t2", fontName="A", fontSize=9.5, leading=12.5, leftIndent=16)]
S.append(toc)

H1("1. Despre program")
P("Schema Relee deseneaza scheme electrice de comanda si de forta pe mai multe plansi ale aceluiasi proiect si le <b>simuleaza real</b>: "
  "programul rezolva circuitul (tensiuni si curenti pe fiecare fir, in curent alternativ la 50 Hz si in curent continuu), "
  "actioneaza bobinele, contactele, temporizarile, protectiile si motoarele exact ca in realitate. Pe langa desen si simulare, programul:")
B("dimensioneaza automat aparatajul unui motor (sigurante, intrerupatoare, contactoare, relee termice) si <b>cablul</b>, cu cabluri in paralel la curenti mari;",
  "are o colectie de calcule electrice si electromecanice (cablu si cadere de tensiune pana la 2500 A si peste, scurtcircuit, compensare etc.);",
  "genereaza scheme tip (pornire directa, inversor, stea-triunghi, baterie de compensare, analiza armonicilor ...);",
  "are baterii de compensare a factorului de putere cu regulator automat;",
  "are componente R, L, C mono si trifazate, consumatori neliniari si un <b>analizor de armonici</b> cu grafic si raport text;",
  "exporta PDF (cu indicator completabil) si DXF.")
H2("Pornire")
P("Programul este un singur fisier, <b>SchemaRelee.html</b>. Se deschide in Chrome sau Edge (dublu clic sau trageti fisierul in browser) "
  "ori cu <b>SchemaRelee.exe</b> din folderul portabil. Nu are nevoie de instalare sau de internet. Dupa o versiune noua a fisierului, "
  "salvati proiectul (Ctrl+S) si reincarcati pagina (Ctrl+R).")
H2("Sincronizare intre calculatoare")
P("Programul este pastrat pe GitHub (ramura <b>schema-relee</b>). Pe alt calculator (de exemplu la fabrica) se ia o singura data cu "
  "<font name='M'>git clone -b schema-relee https://github.com/VasileSp/demo-vasile.git Schema_Relee</font>, apoi, de fiecare data, cu "
  "<font name='M'>git pull</font>. Detaliile sunt in CITESTE_SYNC.txt.")

H1("2. Desenarea schemei")
P("In stanga este biblioteca de aparate, pe categorii colorate (Alimentare, Protectii, Bobine, Contacte, Masura, Compensare, Actionari, "
  "Sarcini, <b>Componente</b>, Diverse ...). Cautarea de sus gaseste un aparat dupa nume. Un aparat se trage pe plansa sau se alege si se "
  "pune cu clic. Firele se trag din borna in borna; doua fire se leaga la capete sau in T, iar firele care doar se incruciseaza NU se leaga.")
B("<b>Eticheta (tag)</b>: KM1, Q1, M1 ... Contactele cu aceeasi eticheta ca o bobina apartin acelui aparat, oriunde ar fi in proiect.",
  "<b>Potentiale</b> (etichete de trimitere): leaga un fir de pe o plansa cu acelasi nume de pe alta plansa.",
  "<b>Text</b> (tasta I): text liber pe plansa; dublu clic il editeaza.",
  "<b>Panoul din dreapta</b>: parametrii aparatului selectat (curent nominal, putere, tensiune ...).",
  "<b>Verificare</b> (jos): fire libere, etichete fara bobina, aparate prea mici pentru motorul lor etc., cu buton de corectare.",
  "<b>Ecran complet</b> (F11) ascunde panourile si lasa doar desenul.")

H1("3. Simularea")
P("Butonul <b>Simuleaza</b> porneste simularea pe toate plansele. Butoanele, intrerupatoarele si comutatoarele se actioneaza cu clic. "
  "Firele aflate sub tensiune se coloreaza, punctele care curg pe fire arata sensul si marimea curentului, bobinele alimentate devin galbene. "
  "Jurnalul (Succesiune evenimente) si Cronograma arata ce s-a intamplat si cand.")
H2("Modul didactic")
P("Bifa <b>Mod didactic</b> afiseaza pe plansa tensiunea si curentul fiecarui aparat, marcheaza drumul curentului si contactul care "
  "intrerupe un circuit, iar la fiecare eveniment explica ce s-a intamplat (de exemplu: bobina KM1 alimentata, contactele NO se inchid). "
  "Este gandit pentru invatarea electricitatii.")
H2("Releele de timp in simulare")
P("Cat timp un releu de timp numara, temporizarea se vede direct pe plansa:")
B("in bobina releului (KT) timpul ramas scade secunda cu secunda, cu cifre portocalii, iar bara de langa bobina se umple; "
  "cand timpul s-a scurs, bara devine verde si contactele temporizate comuta;",
  "langa fiecare contact temporizat al releului apar timpul ramas si o bara de progres, pe orice plansa s-ar afla contactul;",
  "jurnalul spune cand incepe temporizarea si dupa cat timp comuta contactele, de exemplu: <i>KT1 excitat, incepe temporizarea de 4 s</i>;",
  "in modul didactic, eticheta bobinei arata <i>numara: 2 / 4 s</i>, iar explicatia unui circuit oprit de un contact temporizat spune "
  "cate secunde mai sunt pana comuta.")
P("Releul cu intarziere la actionare (TON) incepe sa numere cand bobina primeste tensiune; releul cu intarziere la revenire (TOFF) "
  "comuta contactele imediat si numara dupa ce bobina pierde tensiunea. Pe exemplul <b>Pornire stea-triunghi</b> din Generator se vede "
  "trecerea din stea in triunghi dupa timpul reglat.")
P("<b>Atentie la tipul releului.</b> La stea-triunghi trebuie releu cu <b>intarziere la actionare</b>. Cu un releu cu intarziere la "
  "revenire, contactul temporizat NO se inchide imediat si contactorul de triunghi intra odata cu cel de retea. Tipul se schimba fara "
  "a sterge releul: selectati bobina KT si alegeti in proprietati <b>Tip releu de timp</b>; sub lista este explicat cum se comporta "
  "tipul ales. Daca un releu cu intarziere la revenire are si contact temporizat NO si contact temporizat NC, Verificarea avertizeaza.")

H1("4. Dimensionare automata si cabluri")
P("La un motor (M3, M6) se scriu puterea, tensiunea, cos φ si randamentul. Cand bifa <b>Actualizeaza circuitul la schimbarea motorului</b> "
  "este pusa, aparatajul motorului se redimensioneaza automat: sigurante si intrerupatoare (pana la 4000 A), contactoare (pana la 2650 A), "
  "relee termice (pana la 2000 A). Bateria automata de compensare primeste puterea reactiva a motoarelor. Pentru un proiect desenat "
  "inainte, butonul <b>Dimensioneaza dupa M1</b> din Verificare (sau <b>Actualizeaza circuitul acum</b>) face acelasi lucru.")
H2("Cablul motorului pe schema")
P("Sub puterea motorului apare automat cablul, de exemplu <b>Cablu 4 x 3x185+95 mm² Cu</b>: cupru, PVC, cablu pe perete, incarcare 110 % din In, "
  "cadere de tensiune maxim 3 % pe lungimea din campul <i>Lungime cablu</i>. Peste 240 mm² se pun cabluri in paralel. "
  "Daca scrieti un cablu in campul <i>Cablu</i>, acela ramane si nu se mai calculeaza.")
H2("Calculul de sectiune (Calcule, Sectiune cablu si cadere de tensiune)")
B("curenti pana la 2500 A si peste, cu <b>cabluri in paralel</b>: 0 = programul alege numarul minim, sau scrieti numarul dorit;",
  "sectiunea maxima pe cablu (95 ... 300 mm²), izolatie PVC sau XLPE, pozare B1, B2, C sau <b>E (pat perforat)</b>;",
  "factorul de grupare tine cont de cablurile in paralel puse unul langa altul si de celelalte circuite;",
  "rezultat: formatia (de exemplu 8 x 3x240+120 mm² Cu), curentul pe fiecare cablu, Iz total, caderea de tensiune, pierderile, PE si conditia Ib ≤ In ≤ Iz.")

H1("5. Componente R, L, C si consumatori neliniari")
P("Categoria <b>Componente</b> contine elemente pasive care se pot lega oriunde in circuit si sunt simulate exact:")
TAB([["Aparat", "Parametri", "Comportare"],
     ["Rezistor R", "R [Ω]", "curent in faza cu tensiunea; disipa P = R·I²"],
     ["Condensator C", "C [µF]", "XC = 1/(2π·f·C): scade cu frecventa; curent inaintea tensiunii cu 90°"],
     ["Bobina L", "L [mH], R proprie [Ω]", "XL = 2π·f·L: creste cu frecventa; curent in urma tensiunii"],
     ["Rezistente / condensatoare / bobine trifazate", "valoarea pe faza", "trei elemente in stea; borna N (punctul de stea) se poate lega sau lasa libera"]], [4.2, 3.6, 9])
P("In categoria <b>Sarcini</b> sunt doi consumatori <b>neliniari</b>, care absorb pe langa curentul de 50 Hz si curenti armonici:")
TAB([["Aparat", "Ce reprezinta", "Spectru folosit"],
     ["Consumator neliniar trifazat", "redresor / convertizor de frecventa, putere P, cos φ", "6 pulsuri fara bobina, 6 pulsuri cu bobina de retea sau 12 pulsuri"],
     ["Consumator neliniar monofazat", "calculatoare, iluminat LED, surse in comutatie", "spectru monofazat (armonica 3 = 75 %)"],
     ["Convertizor de frecventa (Actionari)", "VFD cu motor", "6 pulsuri fara bobina"]], [4.6, 6, 6.2])

H1("6. Analiza armonicilor")
P("Acest capitol explica pe larg ce sunt armonicile, de unde vin, ce stricaciuni fac, cum se masoara, ce limite impun standardele si cum se "
  "reduc, apoi arata cum se foloseste analizorul de armonici din program. Exemplele numerice sunt cele din schema generata "
  "<b>Generator, Analiza armonicilor</b>, ca sa le puteti reproduce pas cu pas.")
H2("6.1 Ce este o armonica")
P("Reteaua furnizeaza o tensiune sinusoidala de 50 Hz. Un consumator <b>liniar</b> (rezistenta, motor, bobina, condensator) absoarbe tot un "
  "curent sinusoidal. Un consumator <b>neliniar</b> (redresor, convertizor, sursa in comutatie, LED, cuptor cu arc, sudura) absoarbe un curent "
  "deformat: in impulsuri, numai cand tensiunea depaseste tensiunea condensatorului din spatele redresorului.")
P("Matematicianul Fourier a aratat ca orice semnal periodic se descompune intr-o suma de sinusoide: una cu frecventa retelei, numita "
  "<b>fundamentala</b> (h = 1, 50 Hz), si altele cu frecvente multiplu intreg, numite <b>armonici</b>: armonica h are frecventa h × 50 Hz "
  "(armonica 3 = 150 Hz, 5 = 250 Hz, 7 = 350 Hz ...).")
FORM("i(t) = √2·I<sub>1</sub>·sin(ωt + φ<sub>1</sub>) + √2·I<sub>3</sub>·sin(3ωt + φ<sub>3</sub>) + √2·I<sub>5</sub>·sin(5ωt + φ<sub>5</sub>) + ...")
IMGF("fig1_suma.png", 16, "Figura 1. O fundamentala plus armonicile 5 si 7 dau un curent deformat (linia rosie). Analizorul face drumul invers: "
     "din forma reala gaseste fiecare componenta.")
P("Fiecare armonica are o <b>amplitudine</b> (valoare efectiva I<sub>h</sub>, de obicei data in % din fundamentala) si o <b>faza</b>. "
  "Armonicile pare (2, 4, 6) apar doar cand semnalul nu este simetric (redresoare monoalternanta, defecte); in instalatii normale "
  "conteaza armonicile impare.")

H2("6.2 De unde provin")
TAB([["Consumator", "Armonici dominante", "THD curent tipic"],
     ["Redresor / convertizor 6 pulsuri, fara bobina", "5, 7, 11, 13 (h = 6k ± 1)", "70 ... 80 %"],
     ["Acelasi, cu bobina de retea 3-4 % sau bobina in c.c.", "5, 7 mult reduse", "30 ... 40 %"],
     ["Redresor 12 pulsuri", "11, 13, 23, 25 (h = 12k ± 1)", "10 ... 15 %"],
     ["Redresor activ (AFE)", "doar armonici mari, foarte mici", "sub 5 %"],
     ["Calculatoare, LED, surse monofazate", "3, 5, 7, 9 (3 foarte mare)", "80 ... 130 %"],
     ["Pornitor soft (in timpul pornirii)", "3, 5, 7", "temporar"],
     ["Transformator saturat, cuptor cu arc, sudura", "3, 5 si spectru continuu", "variabil"]], [6.5, 5.5, 4.4])
IMGF("fig2_spectre.png", 16, "Figura 2. Spectrele tipice folosite de program pentru consumatorii neliniari (in % din curentul fundamental).")
P("Regula redresoarelor: un redresor cu p pulsuri produce armonicile <b>h = k·p ± 1</b>, cu amplitudinea teoretica I<sub>h</sub> ≈ I<sub>1</sub>/h. "
  "De aceea un redresor cu 12 pulsuri (doua redresoare alimentate prin transformator Y si Δ, decalate cu 30°) elimina armonicile 5 si 7.")

H2("6.3 Marimile masurate")
P("<b>Valoarea efectiva reala (True RMS)</b>: toate componentele contribuie la incalzire.")
FORM("I<sub>rms</sub> = √( I<sub>1</sub>² + I<sub>2</sub>² + I<sub>3</sub>² + ... + I<sub>25</sub>² )")
P("<b>Distorsiunea armonica totala THD</b>: cat de mare este partea armonica fata de fundamentala. Pentru tensiune se noteaza THDu, pentru curent THDi.")
FORM("THD = √( Σ<sub>h≥2</sub> X<sub>h</sub>² ) / X<sub>1</sub> × 100 %")
P("Legatura utila: I<sub>rms</sub> = I<sub>1</sub>·√(1 + THDi²). La THDi = 58 %, curentul efectiv este cu 16 % mai mare decat cel fundamental.")
P("<b>Factorul de varf (crest factor)</b> = valoarea maxima instantanee / valoarea efectiva. Pentru o sinusoida pura este √2 = 1,41. "
  "Sursele monofazate ajung la 2,5 ... 3; un factor mare inseamna impulsuri inguste si inalte, care pot declansa fals protectiile.")
P("<b>Factorul K</b> (pentru transformatoare) arata cat cresc pierderile prin curenti turbionari din cauza armonicilor:")
FORM("K = Σ (I<sub>h</sub>/I)² · h²       (sinusoida: K = 1; consumatori electronici: K = 4 ... 20)")
P("<b>Factorul de putere real</b> nu mai este egal cu cos φ. La armonici, puterea aparenta creste fara ca puterea activa sa creasca:")
FORM("λ = P / S = cos φ<sub>1</sub> × 1/√(1 + THDi²)")
P("Exemplu: cos φ<sub>1</sub> = 0,95 si THDi = 80 % dau λ = 0,95 × 0,78 = 0,74. Bateria de condensatoare corecteaza doar cos φ<sub>1</sub>, nu si partea "
  "datorata distorsiunii.")

H2("6.4 Secventa armonicilor")
P("Intr-un sistem trifazat simetric fazele sunt decalate cu 120°. Armonica h a fazei L2 este decalata cu h × 120°, de aceea armonicile se "
  "comporta diferit:")
TAB([["Secventa", "Armonici", "Efect"],
     ["pozitiva (+)", "1, 4, 7, 10, 13, 16, 19, 22, 25", "campul invarte in sensul motorului; incalzire suplimentara"],
     ["negativa (-)", "2, 5, 8, 11, 14, 17, 20, 23", "campul invarte invers: cuplu de franare, vibratii, incalzirea rotorului"],
     ["zero (0)", "3, 6, 9, 12, 15, 18, 21, 24", "in faza pe toate cele trei faze: se ADUNA in nul; in triunghi circula si incalzesc infasurarea"]], [2.6, 5.6, 8.6])
H2("6.5 Armonicile de ordin 3 si nulul")
P("Curentii fundamentali ai celor trei faze, egali si decalati cu 120°, au suma zero: nulul unei sarcini echilibrate nu duce curent. "
  "Armonicile 3, 9, 15 ... sunt insa in faza pe toate fazele si se aduna aritmetic in nul. Cu multe calculatoare si LED-uri, curentul in nul "
  "poate fi de 1,5 ... 1,7 ori curentul de faza, desi sarcina este perfect echilibrata.")
IMGF("fig3_nul.png", 16, "Figura 3. Trei consumatori monofazati egali, cate unul pe fiecare faza: curentul din nul (albastru) are frecventa 150 Hz si este mai mare decat curentul unei faze.")
NOTA("Consecinta practica: in tablourile cu multi consumatori electronici, conductorul de nul se dimensioneaza cel putin cat faza, "
     "iar daca armonica 3 depaseste 33 % din curentul de faza, sectiunea se alege dupa curentul din nul (SR HD 60364-5-52, anexa E). "
     "Nulul nu se protejeaza prin siguranta, dar se poate supraveghea.")

H2("6.6 Efectele armonicilor")
B("<b>Cabluri</b>: curentul efectiv mai mare si efectul pelicular la frecvente mari maresc incalzirea; nulul se poate supraincalzi.",
  "<b>Transformatoare</b>: pierderi prin curenti turbionari proportionale cu h²; se aleg transformatoare cu factor K sau se declaseaza.",
  "<b>Motoare</b>: armonicile de secventa negativa produc cupluri parazite, vibratii, zgomot si incalzire.",
  "<b>Condensatoare</b>: reactanta lor scade cu frecventa, deci atrag curentii armonici; se incalzesc, se umfla si se pot distruge; "
  "pot intra in rezonanta cu reteaua (6.8).",
  "<b>Protectii</b>: declansari intempestive ale intrerupatoarelor si diferentialelor; sigurantele se incalzesc mai mult.",
  "<b>Masura</b>: aparatele care nu sunt True RMS arata gresit (pana la 40 % mai putin la curenti in impulsuri).",
  "<b>Electronica</b>: tensiunea deformata (THDu mare) produce erori in automate, trecerea prin zero multipla, functionare defectuoasa a altor convertizoare.")

H2("6.7 De la curent armonic la tensiune armonica")
P("Consumatorul neliniar se comporta ca o <b>sursa de curent armonic</b>: el impune curentul I<sub>h</sub>, iar acesta trece prin impedanta retelei "
  "(transformator, cabluri) si produce o cadere de tensiune armonica:")
FORM("U<sub>h</sub> = Z<sub>h</sub> · I<sub>h</sub>      cu      Z<sub>h</sub> ≈ R + j·h·X<sub>retea</sub>")
P("Impedanta retelei creste cu frecventa, deci armonicile mari deformeaza tensiunea mai mult decat ar parea dupa curentul lor. O retea "
  "\"tare\" (putere de scurtcircuit Scc mare, transformator mare, cabluri scurte) are THDu mic; o retea \"slaba\" (grup electrogen, "
  "transformator mic, cablu lung) are THDu mare pentru acelasi consumator. Un indicator simplu este raportul Scc / S<sub>consumator</sub>: "
  "peste 100 tensiunea ramane buna, sub 20 apar probleme.")

H2("6.8 Rezonanta cu condensatoarele")
P("Condensatoarele de compensare, legate in paralel cu inductanta retelei, formeaza un circuit oscilant paralel. La frecventa de "
  "rezonanta impedanta vazuta de armonici devine foarte mare, iar un curent armonic mic produce o tensiune armonica mare si un curent "
  "mare care oscileaza intre retea si condensatoare. Ordinul de rezonanta se estimeaza cu:")
FORM("h<sub>r</sub> = √( Scc / Q<sub>c</sub> )        f<sub>r</sub> = 50 Hz · h<sub>r</sub>")
P("Exemplu din schema generata: Scc ≈ 7,9 MVA, Q<sub>c</sub> = 40 kvar, deci h<sub>r</sub> = √(7900/40) = 14: rezonanta este langa armonica 13 "
  "si o amplifica. Pe masura ce regulatorul unei baterii conecteaza trepte, Q<sub>c</sub> creste si rezonanta coboara spre armonicile 11, 7, 5 "
  "- cea mai periculoasa situatie.")
IMGF("fig4_rezonanta.png", 16, "Figura 4. Impedanta vazuta de armonici. Rosu: rezonanta paralel langa h = 14 (impedanta de zeci de ori mai mare). "
     "Verde: aceleasi condensatoare cu bobine de dezacord p = 7 % - rezonanta serie la h = 3,8 (189 Hz), iar peste ea bateria este inductiva si nu mai amplifica nimic.")
P("<b>Bateria cu bobine de dezacord (detuned)</b>: fiecare treapta are o bobina in serie, aleasa astfel incat X<sub>L</sub> = p · X<sub>C</sub>. "
  "Rezonanta serie este la h = 1/√p: p = 7 % → 189 Hz, p = 14 % → 134 Hz (cand exista armonica 3 mare). Sub frecventa aceasta treapta "
  "compenseaza normal; deasupra ei este inductiva, deci nu poate intra in rezonanta cu reteaua la armonicile 5, 7, 11. Programul simuleaza "
  "acest comportament pentru treptele cu p > 0 (parametrul de dezacord al treptei BCAP3).")

H2("6.9 Limite admise")
TAB([["Document", "Ce limiteaza", "Valori"],
     ["SR EN 50160", "tensiunea la punctul de livrare (JT)", "THDu ≤ 8 %; armonici individuale: 3 → 5 %, 5 → 6 %, 7 → 5 %, 9 → 1,5 %, 11 → 3,5 %, 13 → 3 %, 15 → 0,5 %, 17 → 2 %, 19/23/25 → 1,5 %"],
     ["SR EN 61000-2-2 / 2-4", "nivelul de compatibilitate in retele publice / industriale", "THDu 8 % (clasa 2), 10 % (clasa 3)"],
     ["IEEE 519", "recomandare pentru instalatii", "THDu ≤ 5 % (sub 1 kV: 8 %), THDi in functie de Isc/IL: 5 ... 20 %"],
     ["SR EN 61000-3-2 / 3-12", "emisia aparatelor (≤ 16 A / ≤ 75 A pe faza)", "limite pe fiecare armonica pentru produse"]], [3.8, 5.2, 7.8])
P("Programul compara fiecare armonica de tensiune cu limitele SR EN 50160 si marcheaza cu rosu in grafic si cu \"!\" in raport valorile depasite.")

H2("6.10 Masuri de reducere")
TAB([["Masura", "Efect", "Cand se foloseste"],
     ["Bobina de retea 3-4 % (sau bobina in circuitul de c.c.)", "THDi de la ~80 % la ~35 %", "la orice convertizor; ieftin, recomandat intotdeauna"],
     ["Redresor 12 / 18 pulsuri", "elimina 5 si 7 (si 11, 13 la 18 pulsuri)", "convertizoare mari, cu transformator propriu"],
     ["Filtru pasiv acordat (LC pe 5, 7, 11)", "absoarbe armonica pe care e acordat; da si putere reactiva", "consumatori mari, constanti"],
     ["Filtru activ", "injecteaza curenti in opozitie; THDi sub 5 %", "multi consumatori, variabili"],
     ["Redresor activ (AFE)", "THDi sub 5 %, poate recupera energie", "convertizoare noi, mari"],
     ["Baterie de compensare cu dezacord p = 7 %", "evita rezonanta; nu filtreaza", "orice baterie intr-o instalatie cu convertizoare"],
     ["Separarea consumatorilor sensibili", "tensiune curata pentru automate, masura", "transformator / plecare separata"],
     ["Nul supradimensionat, transformator cu factor K", "suporta armonicile fara supraincalzire", "cladiri cu multe calculatoare si LED"]], [5.2, 5.6, 6])

H1("7. Analizorul de armonici din program")
H2("7.1 Punerea in schema")
P("Analizorul (categoria <b>Masura</b>, \"Analizor de armonici (3F+N)\") are 4 borne sus (1, 3, 5, N) si 4 jos (2, 4, 6, N): "
  "conductoarele L1, L2, L3 si N <b>trec prin el</b>, ca printr-un analizor de calitate a energiei cu clesti. Masoara curentii care trec si "
  "tensiunile fata de N. Se pune acolo unde vreti sa vedeti armonicile: pe alimentarea tabloului (toate consumatorii), sau pe o singura plecare. "
  "Parametrul <i>Tensiune nominala fata de N</i> (230 V) este referinta pentru % din Un.")
IMGF("c_aparat.png", 6.5, "Figura 5. Analizorul pe plansa, in simulare: THD de curent si de tensiune si spectrul curentului din L1 (rosu = armonici peste 15 %).")
H2("7.2 Schema exemplu")
P("Meniul <b>Generator, Analiza armonicilor</b> face schema de mai jos; puterea scrisa este puterea convertizorului (implicit 30 kW). Contine: "
  "reteaua 3F+N+PE, analizorul P1 pe alimentare, convertizorul U1 (redresor 6 pulsuri fara bobina) pe Q1, condensatoare C1 fara dezacord pe Q2, "
  "o sarcina liniara E1 pe Q3 si trei grupuri de calculatoare/LED (E2, E3, E4), cate unul pe fiecare faza.")
IMGF("c_schema.png", 16, "Figura 6. Schema generata, in simulare, cu modul didactic pornit.")
H2("7.3 Fereastra analizorului")
P("In simulare, <b>clic pe analizor</b> deschide fereastra cu trei parti, actualizate de doua ori pe secunda cat timp simularea ruleaza:")
IMGF("c_dialog.png", 15.5, "Figura 7. Fereastra analizorului: spectrul curentului, forma de unda si raportul text.")
B("<b>Marime</b>: Curent sau Tensiune. <b>Faza</b>: L1, L2, L3 sau N (nulul doar pentru curent).",
  "<b>Spectrul</b> (sus): bare pentru armonicile 2 ... 25, in % din fundamentala (curent) sau din Un (tensiune). Pentru tensiune, linia verde "
  "punctata este limita SR EN 50160 a fiecarei armonici, iar barele care o depasesc sunt rosii. In titlu apare THD-ul fazei alese.",
  "<b>Forma de unda</b> (mijloc): o perioada de 20 ms reconstruita din toate componentele (linie plina) si fundamentala singura (punctat). "
  "In titlu: valoarea efectiva reala si factorul de varf.",
  "<b>Raportul text</b> (jos): tabelul pe faze, spectrul complet si evaluarea (7.4).",
  "<b>Copiaza raportul</b> il pune in clipboard (pentru Word, e-mail); <b>Pune raportul pe plansa</b> il adauga ca text langa analizor, "
  "ca sa apara si in PDF.")
IMGF("c_tensiune.png", 15.5, "Figura 8. Spectrul tensiunii: toate armonicile sunt sub limitele SR EN 50160 (liniile verzi); armonica 13 este marita de rezonanta.")
H2("7.4 Cum se citeste raportul")
MONO("""Faza   U1[V]  THDu[%]   I1[A]  Irms[A]  THDi[%]  Fvarf   K
L1    229.4      2.9   80.93    93.37     57.5   2.24  13.99
N         -        -       0    18.16        -   1.72  11.56

  h   f[Hz]   U L1[V]  %Un   lim%    I L1[A]  I L2[A]  I L3[A]   I N[A]
  3     150     0.87  0.38      5      5.97     5.97     5.97    17.91
  5     250     3.36  1.46      6     34.59    34.59    34.59        0
 13     650     3.85  1.67      3     15.26    15.26    15.26        0""")
TAB([["Coloana", "Semnificatie"],
     ["U1, I1", "valoarea efectiva a fundamentalei (50 Hz)"],
     ["THDu, THDi", "distorsiunea totala a tensiunii, respectiv a curentului (6.3)"],
     ["Irms", "valoarea efectiva reala a curentului, cu toate armonicile - aceasta incalzeste cablul"],
     ["Fvarf", "factorul de varf (sinusoida = 1,41)"],
     ["K", "factorul K al transformatorului (sinusoida = 1)"],
     ["h, f", "ordinul armonicii si frecventa ei"],
     ["U L1, %Un, lim%", "tensiunea armonica a fazei L1, in volti si in % din Un, si limita SR EN 50160 (\"!\" = depasita)"],
     ["I L1 ... I N", "curentul armonic pe fiecare conductor, in amperi"]], [3.6, 13.2])
P("Ce se vede in exemplu: armonica 3 are 5,97 A pe fiecare faza, dar <b>17,91 A in nul</b> (de trei ori mai mult, 6.5). Armonica 5 are 0 A in nul, "
  "pentru ca este de secventa negativa. Armonica 13 este neobisnuit de mare fata de spectrul convertizorului: condensatoarele o amplifica (6.8).")
P("<b>Evaluarea</b> de la sfarsitul raportului verifica automat: THDu fata de 8 % (SR EN 50160) si 5 % (IEEE 519), fiecare armonica de tensiune fata de limita ei, "
  "THDi (peste 15 % moderat, peste 40 % puternic, cu masurile recomandate), curentul din nul fata de curentul de faza, iar daca in schema sunt "
  "condensatoare fara dezacord calculeaza Scc, Q<sub>c</sub>, ordinul de rezonanta h<sub>r</sub> si avertizeaza daca acesta cade langa o armonica prezenta.")
H2("7.5 Experimente cu schema exemplu")
TAB([["Actiune in simulare", "Ce se observa", "Explicatia"],
     ["Pornire (toate intrerupatoarele inchise)", "THDi ≈ 58 %, THDu ≈ 2,9 %, armonica 13 marita, 18 A in nul", "convertizor + consumatori monofazati; rezonanta la h ≈ 14"],
     ["Deschideti Q2 (condensatoarele)", "THDu scade (≈ 1,9 %), armonica 13 revine la valoarea convertizorului", "fara condensatoare nu mai exista rezonanta"],
     ["Deschideti Q1 (convertizorul)", "THDu scade sub 0,5 %; raman armonicile 3, 5, 7, 9 mici pe faze si 18 A in nul", "raman doar consumatorii monofazati (armonica 3 dominanta)"],
     ["Deschideti si Q3 (sarcina liniara)", "THDi creste de la ~20 % la ~95 %", "fundamentala scade, iar armonicile raman aceleasi: THD este relativ la fundamentala"],
     ["Schimbati tipul lui U1 in \"6 pulsuri cu bobina de retea\"", "armonica 5 scade cam la jumatate, armonica 7 la o treime", "efectul bobinei de retea"],
     ["Schimbati U1 in \"12 pulsuri\"", "5 si 7 raman doar de la consumatorii monofazati (cateva amperi)", "redresorul de 12 pulsuri produce doar h = 12k ± 1"],
     ["Marire C1 (de exemplu de 4 ori)", "rezonanta coboara la h ≈ 7: armonica 7 este amplificata", "h<sub>r</sub> = √(Scc/Q<sub>c</sub>) scade de 2 ori"]], [4.8, 6, 6])
H2("7.6 Cum calculeaza programul")
B("Mai intai se rezolva circuitul la 50 Hz, ca in orice simulare.",
  "Fiecare consumator neliniar devine o sursa de curent pentru fiecare armonica h = 2 ... 25: amplitudinea = procentul din spectrul lui × "
  "curentul lui fundamental, iar faza = h × faza fundamentalei (de aici rezulta automat secventa pozitiva, negativa sau zero).",
  "Reteaua se rezolva apoi separat pentru fiecare h, cu impedantele la frecventa h × 50 Hz: partea inductiva × h, partea capacitiva / h, "
  "rezistentele neschimbate; treptele de condensatoare cu dezacord p au admitanta B·h / (1 - p·h²). Sursa (reteaua de alimentare) are "
  "X/R = 4 si puterea de scurtcircuit dupa motoarele din proiect (minim ≈ 7,9 MVA la 400 V).",
  "Analizorul aduna rezultatele: componentele pe fiecare conductor, THD, Irms, forma de unda, factorul de varf si factorul K.")
NOTA("Limitele modelului: spectrele sunt valori tipice (consumatorul real poate diferi), consumatorii neliniari sunt modelati ca surse de curent "
     "independente de tensiunea deformata, iar interarmonicile si armonicile peste 25 nu sunt calculate. Pentru dimensionari finale se masoara "
     "cu un analizor real de calitate a energiei (clasa A, SR EN 61000-4-30).")
H2("7.7 Intrebari de verificare")
B("De ce un analizor care nu este True RMS arata un curent mai mic la un redresor?  <i>(nu masoara armonicile; Irms = I1·√(1+THD²))</i>",
  "De ce nulul poate duce mai mult curent decat fazele?  <i>(armonicile de ordin 3 sunt in faza si se aduna)</i>",
  "Ce armonici produce un redresor cu 6 pulsuri? Dar unul cu 12?  <i>(6k ± 1: 5, 7, 11, 13 ...; 12k ± 1: 11, 13, 23, 25)</i>",
  "O baterie de 200 kvar pe o retea cu Scc = 10 MVA: la ce armonica rezoneaza?  <i>(h = √(10000/200) ≈ 7: periculos)</i>",
  "Ce face o bobina de dezacord p = 7 %?  <i>(muta rezonanta la 189 Hz, sub armonica 5; peste ea bateria e inductiva)</i>")

# ---------------- pagini ----------------
class Doc(BaseDocTemplate):
    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
            self.notify("TOCEntry", (0 if f.style.name == "h1" else 1, f.getPlainText(), self.page))
def subsol(c, d):
    if d.page == 1: return
    c.saveState(); c.setFont("A", 8); c.setFillColor(colors.HexColor("#64748b"))
    c.drawString(2 * cm, 1.2 * cm, "Schema Relee - manual de utilizare"); c.drawRightString(19 * cm, 1.2 * cm, str(d.page))
    c.setStrokeColor(AC); c.setLineWidth(.6); c.line(2 * cm, 1.55 * cm, 19 * cm, 1.55 * cm); c.restoreState()
doc = Doc(OUT, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=2 * cm, title="Schema Relee - manual", author="Schema Relee")
doc.addPageTemplates([PageTemplate("p", [Frame(2 * cm, 2 * cm, 17 * cm, 25.7 * cm, id="f")], onPage=subsol)])
doc.multiBuild(S)
print("Manual:", OUT, os.path.getsize(OUT) // 1024, "KB")
