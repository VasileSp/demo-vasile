# -*- coding: utf-8 -*-
"""Prezentarea PowerPoint a modulului Stanta (stanta.py) - separata de prezentarea DXF Manager.

    python make_prezentare_stanta.py

Iesire: Prezentare_Stanta.pptx (aici, in repo) + copie in Desktop\\DXF_Manager.
Stilul, animatiile si unealtele de desen sunt cele din make_prezentare.py (se incarca partea lui de dinainte
de primul slide, fara slide-urile DXF Manager). Versiunea / data: din manual/make_manual_stanta.py.
Imaginile: manual/img/stanta_banda.png si stanta_placa.png (refacute de manual/verificari_stanta.py).
Nu editati .pptx de mana - se rescrie la fiecare rulare.
"""
import ast
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, "make_prezentare.py"), encoding="utf-8").read()
_cut = _src.index("# ================================================================ 1. titlu")
exec(compile(_src[:_cut], os.path.join(HERE, "make_prezentare.py"), "exec"))   # culori, prs, A, txt, rect, pic...

OUT = os.path.join(HERE, "Prezentare_Stanta.pptx")


def _ver():
    src = open(os.path.join(REPO, "manual", "make_manual_stanta.py"), encoding="utf-8").read()
    val = {}
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            if n.targets[0].id in ("VERSIUNE", "DATA"):
                val[n.targets[0].id] = ast.literal_eval(n.value)
    return val["VERSIUNE"], val["DATA"]


VER, DATA = _ver()


def footer(s, dark=False):            # inlocuieste footer-ul DXF Manager (header() il cauta in globals)
    c = "8FA3B8" if dark else GRAY
    txt(s, 0.6, 7.02, 6, 0.3, f"Stanta  v{VER}  (modul DXF Manager)", size=10, color=c)
    txt(s, 11.2, 7.02, 1.55, 0.3, str(NR[0]), size=10, color=c, align=PP_ALIGN.RIGHT)


# ================================================================ 1. titlu
s = new_slide(dark=True, trans="fade", dur=1000)
k = txt(s, 0.7, 1.55, 5.8, 0.4, "SCULE DE PRESARE", size=15, color=ORANGE, bold=True)
t = txt(s, 0.7, 1.95, 6.0, 1.2, "Stanta", size=60, color=WHITE, bold=True, font=HEAD)
sub = txt(s, 0.7, 3.2, 5.6, 1.6, "Stante de decupare plana - progresive sau cu un singur post: din conturul piesei pana la "
          "placi, poansoane, simulare si fisa de calcul.", size=21, color=ICE)
chip = rect(s, 0.7, 5.0, 3.9, 0.55, fill=ORANGE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5,
            text=f"Versiunea {VER}   |   {DATA}", size=16, color=NAVY)
p, _ = pic(s, img("stanta_banda"), 6.75, 2.2, 6.0, 2.16, border=False)
footer(s, dark=True)
A.add(s, k, "fade", trig="with", dur=500)
A.add(s, t, "fly", trig="with", dur=800, dir="l")
A.add(s, p, "fly", trig="with", dur=900, dir="r")
A.add(s, sub, "fade", trig="after", dur=700)
A.add(s, chip, "zoom", trig="after", dur=500)
note(s, "Stanta: modul al DXF Manager pentru stante progresive plane (perforare + decupare, max 6 pasi).")

# ================================================================ 2. ce face
s = new_slide(trans="push")
header(s, "Pe scurt", "Ce face modulul")
CARDS = [
    ("Piesa", "Din desenul deschis (selectia sau tot), dintr-un DXF / PLD sau din baza de desene."),
    ("Joc la taiere", "z = 0,01 c s sqrt(tau_f); placa / poanson micsorate sau marite dupa operatie."),
    ("Forte", "Taiere L s tau_f, extragere ke F, presa recomandata 1,3 (F + Fe)."),
    ("Centrul de presiune", "Centrul muchiilor taietoare = axa cepului = originea placilor."),
    ("Banda", "Unghiul cel mai bun, punti, pas exact, latime, folosirea materialului."),
    ("Posturi", "Auto, 2 - 6 (progresiva) sau 1 = stanta combinata; mutare manuala; simulare pe curse."),
]
for i, (tt, dd) in enumerate(CARDS):
    x = 0.6 + (i % 3) * 4.1
    y = 1.65 + (i // 3) * 2.65
    c = rect(s, x, y, 3.85, 2.4, fill=WHITE, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06)
    h = txt(s, x + 0.25, y + 0.25, 3.4, 0.5, tt, size=20, color=NAVY, bold=True, font=HEAD)
    d = txt(s, x + 0.25, y + 0.85, 3.4, 1.4, dd, size=15, color=DARK)
    A.add(s, c, "zoom", trig="after", dur=350)
    A.add(s, h, "fade", trig="with", dur=350)
    A.add(s, d, "fade", trig="with", dur=350)
note(s, "Pornire: butonul Stanta deasupra desenului in DXF Manager, sau python stanta.py piesa.dxf.")

# ================================================================ 3. banda si pasi
s = new_slide(trans="push")
header(s, "Banda", "Asezarea piesei si impartirea pe pasi")
p1, _ = pic(s, img("stanta_banda"), 0.6, 1.6, 8.0, 2.88)
A.add(s, p1, "wipe", trig="after", dur=800, dir="l")
items(s, 0.7, 4.8, 12.0, [
    ("Pas 1", "perforari + cutitul de pas (treapta opreste banda)"),
    ("Pas 2", "decupare; pilotii din poanson intra in gaurile perforate"),
    ("Peretele minim", "deschiderile prea apropiate trec automat in pasul urmator"),
], size=15, gap=0.6)
items(s, 8.9, 1.7, 4.0, [
    ("Unghi", "0 - 175°, cel mai mic p x B"),
    ("Pas p", "puntea a verificata exact"),
    ("Latime B", "H + 2 b + cutit"),
    ("Folosire", "arie piesa / (p x B)"),
], size=14, gap=0.66)
note(s, "Exemplul: placuta 65 x 30 cu capat R15 si 3 gauri, OL37, s = 1,5: pas 31,2, banda 69,5, folosire 77,8%.")

# ================================================================ 4. iesiri
s = new_slide(trans="push")
header(s, "Rezultat", "Placi, poansoane, plan banda si fisa PDF")
p2, _ = pic(s, img("stanta_placa"), 0.6, 1.6, 5.0, 5.0)
A.add(s, p2, "zoom", trig="after", dur=700)
items(s, 6.0, 1.8, 6.8, [
    ("placa_taietoare.dxf", "deschideri cu jocul, margine >= 1,5 H"),
    ("placa_ghidare.dxf", "deschideri la cota poansoanelor, canalul benzii"),
    ("poansoane.dxf", "fiecare poanson cu pasul si pozitia fata de cep"),
    ("banda.dxf", "planul benzii cu cotele p si B"),
    ("fisa_calcul.pdf", "joc, forte, banda, pasi, placi, avertismente"),
], size=15, gap=0.8)
note(s, "Export DXF + PDF scrie totul intr-un subfolder stanta_<piesa>. Originea placilor = axa cepului.")

# ================================================================ 5. un singur post
s = new_slide(trans="push")
header(s, "Un singur post", "Stanta combinata - doua moduri de lucru")
p3, _ = pic(s, img("stanta_combinata"), 0.6, 1.6, 6.1, 3.2)
p4, _ = pic(s, img("stanta_semifabricat"), 7.0, 1.6, 5.7, 3.2)
A.add(s, p3, "wipe", trig="after", dur=700, dir="l")
items(s, 0.7, 5.0, 6.0, [
    ("Presa automata (Mossini 300 / 500)", "banda; piesa ramane in matrita, tijele de ejectie lovesc "
     "aruncatorul -> piesa pe banda transportoare"),
], size=14, gap=0.6)
A.add(s, p4, "wipe", trig="after", dur=700, dir="r")
items(s, 7.1, 5.0, 5.7, [
    ("Presa manuala", "semifabricat pe 3 stifturi, o piesa pe cursa, scoasa manual; aruncator elastic "
     "-> Fa se aduna la forta"),
], size=14, gap=0.6)
note(s, "Numar de posturi = 1. Jos poansonul-matrita, sus matrita cu aruncatorul. Fisiere: matrita, "
        "poanson_matrita, aruncator, poansoane, banda / semifabricat.")

# ================================================================ 6. simulare
s = new_slide(trans="push")
header(s, "Simulare", "Stanta lucreaza cursa cu cursa")
p5, _ = pic(s, img("stanta_simulare"), 0.6, 1.6, 8.0, 5.0)
A.add(s, p5, "zoom", trig="after", dur=700)
items(s, 8.9, 1.8, 4.0, [
    ("Banda", "avanseaza cu pasul la fiecare cursa"),
    ("Poansoane", "cele care taie sunt rosii"),
    ("Forta", "pe fiecare cursa + linia presei"),
    ("Excentricitate", "centrul cursei fata de cep"),
    ("Piese", "cate piese sunt gata"),
], size=14, gap=0.85)
note(s, "Butoane: De la inceput, Cursa urmatoare, Porneste / Opreste; viteza lenta / normala / rapida.")

# ================================================================ 7. final
s = new_slide(dark=True, trans="fade", dur=1000)
t = txt(s, 0.7, 2.2, 11.9, 1.2, "Stanta", size=54, color=WHITE, bold=True, font=HEAD, align=PP_ALIGN.CENTER)
sub = txt(s, 0.7, 3.4, 11.9, 0.8, "Tutorial: Tutoriale (F1) -> Masina -> Stanta progresiva de decupare",
          size=20, color=ICE, align=PP_ALIGN.CENTER)
hint = txt(s, 0.7, 5.4, 11.9, 0.5, "Manual complet: butonul Manual din fereastra Stanta (Manual_Stanta.pdf)",
           size=15, color="8FA3B8", align=PP_ALIGN.CENTER)
footer(s, dark=True)
A.add(s, t, "zoom", trig="with", dur=900)
A.add(s, sub, "fade", trig="after", dur=600)
A.add(s, hint, "fade", trig="after", dur=500)

# ---------------------------------------------------------------- salvare
A.apply()
prs.core_properties.title = f"Stanta v{VER}"
prs.core_properties.subject = "Prezentarea modulului Stanta (DXF Manager)"
prs.save(OUT)
print(f"Scris: {OUT}  ({len(prs.slides)} slide-uri, v{VER})")
if os.path.isdir(DESKTOP):
    shutil.copy2(OUT, os.path.join(DESKTOP, os.path.basename(OUT)))
    print(f"Copiat in {DESKTOP}")
