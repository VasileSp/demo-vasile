"""Tutorial: importul desenelor DXF in FreeCAD 1.1 -> Tutorial_DXF_FreeCAD.pdf langa program.

    python manual/make_tutorial_dxf.py

Capturile (manual/img/dxf_*.png) sunt facute in FreeCAD 1.1 cu desenul manual/exemple/placa_exemplu.dxf.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sys.path.insert(0, BASE)

import geom                                     # noqa: E402
import stanta_studio as app                     # noqa: E402
from reportlab.lib import colors                # noqa: E402
from reportlab.lib.pagesizes import A4          # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import cm              # noqa: E402
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle,  # noqa: E402
                                PageBreak, KeepTogether, Preformatted)

IMG = os.path.join(HERE, "img")
OUT = os.path.join(BASE, "Tutorial_DXF_FreeCAD.pdf")
ACC = colors.HexColor("#1f4e79")
F, FB = geom.register_fonts()
S = {
    "t": ParagraphStyle("t", fontName=FB, fontSize=24, leading=30, textColor=ACC, spaceAfter=10),
    "sub": ParagraphStyle("sub", fontName=F, fontSize=12, leading=16, textColor=colors.HexColor("#444444")),
    "h1": ParagraphStyle("h1", fontName=FB, fontSize=16, leading=20, textColor=ACC, spaceBefore=10, spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName=FB, fontSize=12, leading=15, textColor=ACC, spaceBefore=8, spaceAfter=4),
    "p": ParagraphStyle("p", fontName=F, fontSize=10, leading=14, spaceAfter=5),
    "li": ParagraphStyle("li", fontName=F, fontSize=10, leading=14, leftIndent=18, bulletIndent=4, spaceAfter=2),
    "cap": ParagraphStyle("cap", fontName=F, fontSize=8.5, leading=11, textColor=colors.HexColor("#555555"),
                          alignment=1, spaceAfter=8),
    "cell": ParagraphStyle("cell", fontName=F, fontSize=9, leading=12),
    "cellb": ParagraphStyle("cellb", fontName=FB, fontSize=9, leading=12),
    "code": ParagraphStyle("code", fontName="Courier", fontSize=8.3, leading=10.5, backColor=colors.HexColor("#f2f4f7"),
                           borderPadding=5, leftIndent=6, spaceBefore=4, spaceAfter=8),
    "box": ParagraphStyle("box", fontName=F, fontSize=9.5, leading=13, backColor=colors.HexColor("#fff6dd"),
                          borderColor=colors.HexColor("#e0b84c"), borderWidth=0.6, borderPadding=6,
                          spaceBefore=4, spaceAfter=10),
}
story = []
W = A4[0] - 4 * cm


def H1(t):
    story.append(Paragraph(t, S["h1"]))


def H2(t):
    story.append(Paragraph(t, S["h2"]))


def P(t):
    story.append(Paragraph(t, S["p"]))


def L(*items):
    for t in items:
        story.append(Paragraph(t, S["li"], bulletText="•"))


def N(*items):
    for i, t in enumerate(items, 1):
        story.append(Paragraph(t, S["li"], bulletText=f"{i}."))


def BOX(t):
    story.append(Paragraph(t, S["box"]))


def CODE(t):
    story.append(Preformatted(t.strip("\n"), S["code"]))


def B(t):
    return f"<font name='{FB}'>{t}</font>"


def IM(name, cap, w=W, hmax=12):
    f = os.path.join(IMG, name + ".png")
    from PIL import Image as PI
    with PI.open(f) as im:
        iw, ih = im.size
    h = w * ih / iw
    if h > hmax * cm:
        w, h = w * hmax * cm / h, hmax * cm
    story.append(KeepTogether([Image(f, width=w, height=h), Paragraph(cap, S["cap"])]))


def T(rows, widths):
    data = [[Paragraph(str(c), S["cellb"] if i == 0 or j == 0 else S["cell"]) for j, c in enumerate(r)]
            for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * cm for w in widths])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b8c4d0")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e3ebf5")),
                           ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))
    story.append(t)
    story.append(Spacer(1, 6))


# ------------------------------------------------------------------ coperta
story += [Spacer(1, 5 * cm), Paragraph("Importul desenelor DXF in FreeCAD", S["t"]),
          Paragraph("Manual - tutorial pas cu pas: de la desenul 2D la schita parametrica si piesa 3D", S["sub"]),
          Spacer(1, 6), Paragraph("FreeCAD 1.1 (importatorul DXF nou, C++)", S["sub"]),
          Spacer(1, 2 * cm),
          Paragraph(f"Stanta Studio {app.VERSIUNE} - {app.DATA_VERSIUNE}", S["sub"]),
          Paragraph(app.AUTOR, S["sub"]), PageBreak()]

# ------------------------------------------------------------------ 1
H1("1. Ce veti invata")
P("Un desen DXF (din AutoCAD, DXF Manager, Stanta Studio sau alt program CAD) este un desen 2D: linii, arce, "
  "cercuri, polilinii, texte si cote, asezate pe straturi (layere). FreeCAD il poate deschide, dar geometria "
  "importata este doar un contur: ca sa obtineti o piesa trebuie transformata in " + B("schita (Sketch)") +
  " si apoi " + B("extrudata") + ". Tutorialul parcurge tot drumul:")
N("pregatirea desenului DXF;",
  "setarile de import din FreeCAD (o singura data);",
  "deschiderea sau inserarea fisierului DXF;",
  "ce apare in document: straturile si formele;",
  "transformarea contururilor in schita parametrica;",
  "piesa 3D prin extrudare (Pad);",
  "problemele frecvente si rezolvarea lor;",
  "DXF-ul in workbench-ul Stante si exportul DXF din FreeCAD.")
BOX(B("Exemplu de lucru: ") + "manual\\exemple\\placa_exemplu.dxf (in folderul Stanta Studio) - o placa 120 x 80 "
    "cu colturi R10, 4 gauri &Oslash;8,5, o gaura &Oslash;30 si un canal 48 x 8, pe straturile CONTUR, GAURI, AXE "
    "si COTE. Toate capturile din manual sunt facute cu acest fisier in FreeCAD 1.1.")

# ------------------------------------------------------------------ 2
H1("2. Pregatirea desenului DXF")
P("Cu cat desenul este mai curat, cu atat importul si schita ies mai bine. Inainte de export, in programul "
  "in care a fost desenat:")
L(B("Unitatea: milimetri.") + " FreeCAD citeste unitatea din antetul DXF ($INSUNITS). Daca desenul nu o are "
  "sau e gresita, piesa iese de 25,4 ori mai mare / mai mica - se corecteaza cu factorul de scara (cap. 3).",
  B("Desenul la scara 1:1") + ", in spatiul model (Model), nu in Layout.",
  B("Contururile inchise:") + " capetele liniilor si arcelor trebuie sa se intalneasca exact. Golurile, "
  "liniile dublate si suprapuse sunt cauza cea mai frecventa a schitelor care nu se pot extruda.",
  B("Straturi separate") + " pentru conturul piesei, pentru gauri si pentru ce nu face parte din piesa "
  "(axe, cote, cartus, texte). In FreeCAD fiecare strat devine un grup si se poate ascunde sau alege separat.",
  B("Fara cartus si chenar") + " in acelasi fisier cu piesa, daca se poate (altfel le lasati pe un strat "
  "separat si nu le alegeti la schita).",
  B("Splinele") + " se importa, dar in schita se lucreaza mai greu cu ele; daca programul de origine poate, "
  "exportati contururile ca linii si arce.")

# ------------------------------------------------------------------ 3
H1("3. Setarile de import (o singura data)")
P("Meniul " + B("Edit &gt; Preferences") + ", in stanga " + B("Import-Export &gt; DXF") + ". Setarile raman "
  "salvate pentru toate importurile urmatoare.")
IM("dxf_pref_dxf", "Edit &gt; Preferences &gt; Import-Export &gt; DXF in FreeCAD 1.1.", hmax=13)
T([["Optiune", "Ce face", "Recomandare"],
   ["Show the importer dialog when importing a file", "La fiecare import intreaba cum sa fie importat desenul "
    "(fereastra din cap. 4).", "Bifat"],
   ["Use legacy importer / exporter", "Importatorul vechi (Python). Are nevoie de bibliotecile DXF descarcate "
    "din internet (Allow FreeCAD to automatically download...).", "Nebifat - cel nou e mai rapid si nu cere "
    "descarcari"],
   ["Import As", "Cum devine geometria in FreeCAD (vezi tabelul din cap. 4).", "Individual Part shapes"],
   ["Global scaling factor", "Inmulteste tot desenul. 25,4 = desen in toli adus la mm; 1 = fara scalare.",
    "1 (desen in mm)"],
   ["Texts and dimensions", "Importa textele si cotele.", "Nebifat pentru piese (nu folosesc la 3D); bifat "
    "daca vreti sa vedeti cotele"],
   ["Points", "Importa punctele.", "Dupa nevoie"],
   ["Paper space objects", "Importa si ce e in Layout (cartus, chenar).", "Nebifat"],
   ["Anonymous blocks (*-blocks)", "Blocurile anonime (de ex. desenul intern al cotelor si hasurilor).",
    "Nebifat"],
   ["Use colors from the DXF file", "Pastreaza culorile straturilor.", "Bifat (se recunosc straturile)"],
   ["Hatch boundaries, Join geometry, Create sketches, Render polylines with width",
    "Optiuni ale importatorului vechi; cu importatorul nou sunt gri (inactive).", "-"],
   ["Export Options", "Pentru exportul DXF din FreeCAD (cap. 9).", "Implicit"]],
  [4.6, 7.4, 5.0])

# ------------------------------------------------------------------ 4
H1("4. Deschiderea fisierului DXF")
H2("Doua feluri")
L(B("File &gt; Open") + " (Ctrl+O), alegeti fisierul .dxf: desenul se deschide intr-un " + B("document nou") +
  " cu numele fisierului.",
  B("File &gt; Import") + ": desenul se adauga in " + B("documentul activ") + " (de exemplu peste un model "
  "existent). Pentru o piesa noua folositi Open.")
P("Daca in preferinte este bifat \"Show the importer dialog\", apare fereastra de mai jos, cu numarul "
  "aproximativ de entitati din desen:")
IM("dxf_dlg_import", "Fereastra de import DXF: cum devine geometria in FreeCAD.", w=9 * cm)
T([["Import As", "Rezultat", "Cand"],
   ["Editable Draft objects", "Obiecte Draft editabile (linii, arce, cercuri, polilinii Draft): se pot "
    "muta, edita, cota cu uneltele Draft.", "Desene mici pe care vreti sa le modificati in FreeCAD. Lent peste "
    "~5000 entitati."],
   ["Editable Part primitives", "Primitive Part (Part Line, Part Circle...) cu parametri editabili.",
    "Desene mici; alternativa la Draft."],
   ["Individual Part shapes (recommended)", "Fiecare entitate devine o forma Part simpla (Shape, Shape001...), "
    "pusa in grupul stratului ei.", B("Recomandat") + " pentru piese: rapid, iar formele se pot transforma in "
    "schita."],
   ["Fused Part shapes (fastest)", "Tot stratul devine o singura forma (compus).", "Desene foarte mari, doar "
    "pentru vizualizare / referinta."]],
  [4.4, 7.2, 5.4])
P("Alegeti " + B("Individual Part shapes") + " si apasati OK. Bifa \"Do not show this dialog again\" pastreaza "
  "alegerea si nu mai intreaba (se poate repune din preferinte).")

# ------------------------------------------------------------------ 5
H1("5. Ce apare in document")
IM("dxf_dupa_import", "Desenul importat (vedere de sus, tasta 2): fiecare strat cu culoarea lui.")
L("In arborele modelului apare grupul " + B("Layers") + " cu cate un strat din DXF (0, CONTUR, GAURI, AXE, "
  "COTE...). Deschideti-l cu sageata: fiecare strat contine formele lui (Shape, Shape001..., Polyline).",
  "Un strat se ascunde / arata cu " + B("bara de spatiu") + " (sau ochiul din arbore) - de exemplu ascundeti "
  "AXE si COTE ca sa ramana doar conturul piesei.",
  B("_UnreferencedBlocks") + " contine blocurile definite in DXF dar nefolosite (de ex. sagetile cotelor); "
  "se poate sterge.",
  "Desenul este pus in planul XY (sus), la coordonatele din DXF. Vederea de sus: tasta " + B("2") + " (sau "
  "View &gt; Standard views &gt; Top); toata piesa pe ecran: " + B("V, F") + " (View fit).",
  "Raportul importului (cate entitati, cat timp) apare in " + B("View &gt; Panels &gt; Report view") + ".")
BOX(B("Verificare rapida a dimensiunilor: ") + "unealta Measure (bara de sus, rigla) sau selectati o muchie si "
    "cititi lungimea in bara de jos. Daca placa de 120 mm apare de 3048 mm, desenul era in toli: reimportati "
    "cu Global scaling factor 1/25,4 = 0,03937 - sau invers, 25,4 daca a iesit prea mica.")

# ------------------------------------------------------------------ 6
H1("6. Din contur in schita parametrica")
P("Formele importate nu se pot extruda direct ca piesa cu gauri. Le transformam in " + B("schita") +
  " (Sketcher), din care Part Design face corpul 3D. Varianta cea mai simpla:")
N("Ascundeti straturile care nu fac parte din piesa (AXE, COTE).",
  "Treceti in workbench-ul " + B("Draft") + " (lista de workbench-uri din bara de sus).",
  "In arbore, deschideti Layers si selectati " + B("toate formele") + " din straturile CONTUR si GAURI "
  "(clic pe prima, Shift + clic pe ultima; Ctrl + clic pentru al doilea strat). Sau selectati-le cu "
  "dreptunghiul in vederea de sus.",
  "Meniul " + B("Modification &gt; Draft to Sketch") + ". Apare un obiect nou " + B("Sketch") + " cu toate "
  "liniile, arcele si cercurile, legate intre ele prin constrangeri de coincidenta.",
  "Ascundeti grupul Layers (spatiu) - ramane doar schita.")
IM("dxf_schita", "Schita rezultata, deschisa in Sketcher (dublu-clic pe Sketch): 7 contururi inchise.")
H2("Verificarea schitei")
L("Dublu-clic pe Sketch deschide Sketcher-ul. In panoul din stanga, " + B("Sketch Edit") + " si " +
  B("Solver messages") + " spun daca schita are geometrie suprapusa sau capete libere.",
  "Meniul " + B("Sketch &gt; Validate Sketch") + " gaseste si repara capetele care aproape se ating "
  "(\"Missing coincidences\" cu o toleranta) si muchiile dublate.",
  "Schita e buna de extrudat cand toate contururile sunt inchise si nu se intersecteaza. Conturul exterior "
  "si gaurile pot fi in aceeasi schita: gaurile devin automat goluri.",
  "Optional, adaugati cote (constrangeri de lungime / raza) ca piesa sa devina parametrica - de exemplu "
  "schimbati diametrul gaurii centrale si piesa se reface.",
  "Inchideti cu " + B("Close") + ".")

# ------------------------------------------------------------------ 7
H1("7. Piesa 3D (Pad)")
N("Treceti in workbench-ul " + B("Part Design") + ".",
  "Meniul " + B("Part Design &gt; New Body") + ": apare un Body (corp) nou, activ.",
  "In arbore, trageti Sketch cu mouse-ul peste Body (schita intra in corp).",
  "Selectati schita si " + B("Part Design &gt; Additive Features &gt; Pad") + " (unealta galbena Pad).",
  "In panoul Pad scrieti " + B("Length") + " = grosimea piesei (3 mm in exemplu) si apasati OK.",
  "Vedere izometrica: tasta " + B("0") + ".")
IM("dxf_piesa_3d", "Placa din exemplu extrudata la 3 mm (Part Design &gt; Pad).")
P("Alternativ, fara Part Design: workbench-ul " + B("Part") + ", selectati schita, " + B("Part &gt; Extrude")
  + ", directia Z, lungimea 3, bifati " + B("Create solid") + ". Piesa se poate salva ca .FCStd sau exporta "
  "(File &gt; Export) ca STEP pentru alte programe CAD / CAM.")
H2("Acelasi lucru din consola Python")
P("Pentru multe fisiere, pasii 4 - 7 se pot face dintr-o data in " + B("View &gt; Panels &gt; Python console")
  + " (schimbati calea, straturile si grosimea):")
CODE(r'''
import FreeCAD as App, Draft, importDXF
doc = importDXF.open(r"C:\cale\placa_exemplu.dxf")
forme = []
for o in doc.Objects:
    if o.Label in ("CONTUR", "GAURI"):        # straturile piesei
        forme += o.Group
sk = Draft.make_sketch(forme, autoconstraints=True)
body = doc.addObject("PartDesign::Body", "Body")
body.addObject(sk)
pad = body.newObject("PartDesign::Pad", "Pad")
pad.Profile = sk
pad.Length = 3                                 # grosimea [mm]
doc.recompute()
print(pad.Shape.isValid(), pad.Shape.Volume)   # True, 24630.2 mm3 la exemplu
''')

# ------------------------------------------------------------------ 8
H1("8. Probleme frecvente")
T([["Problema", "Cauza", "Rezolvare"],
   ["Piesa e de 25,4 ori prea mare sau prea mica", "Desen in toli / unitate lipsa in DXF",
    "Global scaling factor 0,03937 (toli -&gt; mm cand iese prea mare) sau 25,4; reimport"],
   ["Pad da eroare (\"Failed to validate broken face\", \"Wire is not closed\")",
    "Contur deschis: capete care nu se ating, linii dublate, suprapuse", "Sketch &gt; Validate Sketch; "
    "in Sketcher refaceti coincidentele; in programul de origine curatati desenul (OVERKILL / JOIN in AutoCAD)"],
   ["Schita are si axele / cotele", "Au fost selectate si formele din AXE / COTE",
    "Selectati doar straturile piesei (ascundeti restul inainte)"],
   ["Nu se vad textele si cotele", "Texts and dimensions nebifat", "Bifati in preferinte si reimportati "
    "(cotele DXF sunt doar de vazut, nu devin constrangeri)"],
   ["Importul e foarte lent", "Desen mare importat ca Draft objects", "Individual Part shapes sau Fused Part "
    "shapes; stergeti din DXF cartusul, hasurile, blocurile nefolosite"],
   ["Nu apare nimic dupa import", "Desenul e in Layout (paper space) sau departe de origine",
    "V, F (View fit); bifati Paper space objects; mutati desenul in Model"],
   ["Cercurile apar ca poligoane", "In DXF au fost exportate ca polilinii segmentate",
    "Exportati din programul de origine ca CIRCLE / ARC"],
   ["Mesaj despre bibliotecile DXF", "E bifat Use legacy importer", "Debifati-l (importatorul nou nu are nevoie "
    "de descarcari)"]],
  [4.6, 5.4, 7.0])

# ------------------------------------------------------------------ 9
H1("9. DXF-ul in workbench-ul Stante si exportul DXF")
H2("Stanta direct din desenul DXF")
P("Pentru o stanta nu e nevoie de pasii 4 - 7: in workbench-ul " + B("Stante") + " (meniul Stante &gt; "
  "Stanta noua) alegeti la " + B("Piesa") + " varianta desen DXF, apoi fisierul. Stanta Studio citeste "
  "conturul piesei direct din DXF (fara importul FreeCAD), recunoaste operatiile si construieste stanta 3D "
  "in document (Manualul Stanta Studio, capitolul 11). Aceleasi reguli de desen curat din capitolul 2 "
  "se aplica si aici.")
H2("Export DXF din FreeCAD")
L(B("Contur 2D al unei piese:") + " selectati fata de sus a piesei (sau schita) si " + B("File &gt; Export") +
  ", tipul \"Autodesk DXF 2D (*.dxf)\".",
  B("Desen de executie:") + " in TechDraw, selectati pagina si " + B("TechDraw &gt; Page &gt; Export Page as DXF") + " (cu "
  "\"Export TechDraw Views as blocks\" din preferinte, fiecare vedere devine un bloc).",
  "Optiunea \"Treat ellipses and splines as polylines\" transforma curbele complicate in polilinii cu "
  "segmente de cel mult \"Maximum spline segment\" - util pentru masini CNC care nu citesc splinele.")

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                        bottomMargin=1.8 * cm, title="Importul desenelor DXF in FreeCAD", author=app.AUTOR)


def foot(c, d):
    if d.page > 1:
        c.saveState()
        c.setFont(F, 8)
        c.setFillColor(colors.HexColor("#777777"))
        c.drawString(2 * cm, 1 * cm, "Importul desenelor DXF in FreeCAD")
        c.drawRightString(A4[0] - 2 * cm, 1 * cm, str(d.page))
        c.restoreState()


doc.build(story, onFirstPage=foot, onLaterPages=foot)
print("Tutorial:", OUT)
