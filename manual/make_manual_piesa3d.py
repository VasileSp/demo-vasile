"""Manualul PDF al modulului Piesa 3D (piesa3d.py) - separat de manualul DXF Manager.
   python make_manual_piesa3d.py            -> doar PDF (imaginile existente din img/)
   python make_manual_piesa3d.py --imagini  -> intai verificari_piesa3d.py --imagini (face imaginile p3d_*.png), apoi PDF
Rezultat: Manual_Piesa3D.pdf aici si in Desktop\\DXF_Manager (daca exista). Istoricul: Istoric_Piesa3D.txt.
Foloseste stilurile si unealtele din make_manual.py (aceeasi infatisare)."""
import os, sys, shutil, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_manual as MM                                       # noqa: E402
from make_manual import (K, B, P, STEPS, BOX, TABLE, IMG_, S, story, PageBreak, Paragraph, Spacer,
                         TableOfContents, cm, A4, colors)      # noqa: E402

OUT = os.path.join(HERE, "Manual_Piesa3D.pdf")
DESKTOP_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "DXF_Manager")
VERSIUNE = "1.1"
DATA = "11.12.2026"
ISTORIC = [
    ("1.1", "11.12.2026", "Alegerea contururilor la fiecare operatie: click pe contur in schita (sau in lista), Toate / "
                          "Niciunul / Doar exteriorul; distanta proprie pe contur - contururile cu aceeasi distanta se "
                          "imbina (contur in contur = gol), cele cu distanta diferita devin corpuri separate (ex. placa "
                          "plina + cilindri de inaltimi diferite de la un plan ales). Alegerea se pastreaza la editare."),
    ("1.0", "10.12.2026", "Prima editie (nivelul 1): extrudare, decupare (distanta / prin tot), revolutie si decupare "
                          "prin revolutie (axa X / Y a schitei sau o linie AXE), planuri de lucru XY / XZ / YZ cu "
                          "decalaj, sens normal / invers / simetric; schita din DXF Manager (desenul sau selectia), din "
                          "fisier sau editata in DXF Manager; arborele operatiilor (editare, stergere, ordine, "
                          "suprimare); vizualizare 3D cu vederi standard; volum si masa; proiect .p3d; export STEP / STL."),
]


def H1(t):
    """Capitol fara pagina noua (manualul e scurt); doar primul capitol incepe pe pagina noua."""
    MM._h1[0] += 1
    MM._h2[0] = 0
    if MM._h1[0] == 1:
        story.append(PageBreak())
    p = Paragraph(f"{MM._h1[0]}. {t}", S["h1"])
    p.toc_level = 0
    story.append(p)


def continut():
    story.append(Spacer(1, 3.5 * cm))
    story.append(Paragraph("Piesa 3D", S["title"]))
    story.append(Paragraph("Modelare solida din schitele DXF Manager - manual de utilizare", S["sub"]))
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph("Extrudare  -  Decupare  -  Revolutie  -  Planuri de lucru  -  STEP / STL", S["sub"]))
    story.append(Spacer(1, 1.2 * cm))
    IMG_("p3d_iso.png", 13)
    story.append(Spacer(1, 1 * cm))
    story.append(Paragraph(f"Versiunea manualului {VERSIUNE}  -  {DATA}", S["sub"]))
    story.append(PageBreak())
    story.append(Paragraph("Cuprins", S["h1"]))
    toc = TableOfContents()
    toc.levelStyles = [S["toc1"], S["toc2"]]
    story.append(toc)
    H1("Despre program")
    P("Piesa 3D este un modul al programului DXF Manager care face piese solide din schite 2D. Schita fiecarei "
      "operatii este un desen DXF facut in DXF Manager (cu toate uneltele lui de desenare si cotare); Piesa 3D o "
      "aseaza pe un plan de lucru si o transforma in volum prin extrudare sau revolutie, adaugand sau scazand "
      "material. Nucleul geometric este OpenCASCADE (acelasi ca in FreeCAD), deci volumele, arcele si gaurile sunt "
      "exacte, iar fisierele STEP se deschid in orice program CAD.")
    P("Piesa se pastreaza ca un <b>arbore de operatii</b>: lista operatiilor in ordine. La orice modificare (o "
      "distanta, o schita, ordinea, o operatie suprimata) piesa se reface de la prima operatie.")
    H1("Pornire")
    IMG_("p3d_buton.png", 16)
    STEPS(["Din DXF Manager: butonul " + K("Piesa 3D") + " de deasupra desenului (dreapta). Butonul apare doar "
           "daca langa program exista " + B("piesa3d.py") + " si sunt instalate bibliotecile " + B("build123d") +
           " si " + B("vtk") + " (" + K("pip install build123d pyvista") + ").",
           "Separat, fara DXF Manager: " + K("python piesa3d.py") + " (sau " + K("python piesa3d.py piesa.p3d") +
           "; " + K("python piesa3d.py --exemplu") + " deschide flansa exemplu).",
           "La prima pornire nucleul 3D se incarca in cateva secunde (bara de jos: Se incarca nucleul 3D)."],
          bullet=True)
    H1("Fereastra")
    IMG_("p3d_fereastra.png", 16.4)
    TABLE([["Zona", "Ce face"],
           ["Bara de sus", K("Nou") + ", " + K("Deschide...") + ", " + K("Salveaza") + ", " + K("Salveaza ca...") +
            " (proiect .p3d); operatiile noi " + K("+ Extrudare") + ", " + K("+ Decupare") + ", " + K("+ Revolutie") +
            ", " + K("+ Decupare revolutie") + "; " + K("Export STEP") + ", " + K("Export STL") + "."],
           ["Vedere", "Izometric, Fata, Sus, Dreapta, Stanga, Spate, Jos; " + K("Incadreaza") + " = toata piesa in "
            "fereastra. Material = densitatea pentru masa."],
           ["Arborele piesei", "Operatiile in ordine. Click = schita operatiei apare portocaliu pe planul ei; dublu-click "
            "sau " + K("Editeaza") + " = dialogul operatiei; " + K("Sterge") + ", " + K("Sus") + " / " + K("Jos") +
            " (ordinea), " + K("Suprima") + " (operatia ramane in lista, dar nu se aplica). O operatie care nu se poate "
            "face apare cu rosu si cu motivul sub lista."],
           ["Vederea 3D", "Mouse: butonul stang = rotire, butonul din mijloc sau dreapta = deplasare, rotita = zoom "
            "spre punctul de sub mouse. Triedrul X / Y / Z din colt arata orientarea."],
           ["Bara de jos", "Volum, masa (dupa material), gabarit si numarul de operatii."]], [3.4, 13])
    H1("Operatiile")
    TABLE([["Operatia", "Ce face", "Parametri"],
           ["Extrudare", "Adauga material: schita trasa perpendicular pe plan.", "Distanta; sens normal / invers / "
            "simetric (jumatate de fiecare parte)."],
           ["Decupare", "Scade material cu forma schitei.", "Distanta sau <b>Prin tot</b>; sens."],
           ["Revolutie", "Adauga material: schita rotita in jurul unei axe.", "Axa (axa X / Y a schitei sau o linie "
            "AXE), unghi 0 - 360 grade, sens (simetric = jumatate de unghi de fiecare parte)."],
           ["Decupare revolutie", "Scade material prin revolutie (canale, degajari, tesituri pe arbori).",
            "Ca la Revolutie."]], [3.2, 6.6, 6.6])
    P("Prima operatie trebuie sa adauge material (Extrudare sau Revolutie). Fiecare operatie foloseste numai "
      "<b>contururile alese</b> din schita (implicit toate) - vezi capitolul Alegerea contururilor.")
    H1("Planul de lucru")
    TABLE([["Plan", "Orizontala schitei", "Verticala schitei", "Normala (sensul normal)"],
           ["XY", "X", "Y", "+Z (in sus)"],
           ["XZ", "X", "Z", "-Y (spre privitor in vederea din fata)"],
           ["YZ", "Y", "Z", "+X (spre dreapta)"]], [2.2, 4, 4, 6.2])
    P("<b>Decalaj plan</b> muta planul pe normala lui (de exemplu XY cu decalaj 12 = planul de la Z = 12, fata de sus "
      "a unei placi groase de 12). Originea schitei (0, 0 din DXF Manager) cade in originea planului.")
    IMG_("p3d_schita.png", 11, "Schita operatiei selectate (portocaliu) pe planul ei; la revolutie si axa.")
    H1("Dialogul operatiei")
    IMG_("p3d_dialog.png", 15)
    TABLE([["Buton", "Ce face"],
           [K("Din DXF Manager"), "Schita = desenul deschis in DXF Manager; daca sunt elemente selectate, doar ele "
            "(plus axele). Cotele, textele, axele si elementele de constructie nu intra in profil."],
           [K("Editeaza in DXF Manager"), "Deschide schita operatiei in DXF Manager (fisier in export\\schite3d). "
            "Modificati-o acolo (cote, forme), apoi reveniti si apasati " + K("Din DXF Manager") + "."],
           [K("Fisier DXF..."), "Schita dintr-un fisier DXF sau PLD."],
           [K("Previzualizare"), "Reface piesa cu valorile din dialog, fara sa inchida dialogul."]], [4.4, 12])
    P("In dreapta dialogului se vede schita in planul ei: albastru = material adaugat, rosu = material scazut, "
      "alb = gol, mai inchis = contururi cu distanta proprie; la revolutie axa este linie-punct rosie. "
      "<b>Plan de pornire: decalaj</b> = de unde porneste extrudarea, masurat pe normala planului.")
    BOX("Pentru revolutie in jurul altei axe decat X / Y ale schitei: desenati in DXF Manager o linie pe stratul "
        "AXE (aceeasi ca la butonul Axe) si alegeti <b>linie AXE din schita</b>. Axele X / Y prin origine nu se iau "
        "in considerare la aceasta optiune.", "tip")
    H1("Alegerea contururilor")
    P("In dialogul operatiei, sub schita, lista <b>Contururi</b> arata toate contururile inchise ale schitei, numerotate "
      "ca pe desen. Operatia foloseste numai contururile bifate.")
    TABLE([["Cum", "Ce face"],
           ["Click pe un contur in schita", "Il alege / il scoate (click in interiorul lui sau langa marginea lui; "
            "la contururi unul in altul se ia cel mai mic). Ales = linie plina, umplut; scos = linie intrerupta gri."],
           ["Dublu-click in lista", "La fel, pe randul din lista."],
           [K("Toate") + " / " + K("Niciunul"), "Alege toate contururile / niciunul."],
           [K("Doar exteriorul"), "Numai contururile care nu sunt in alt contur (de exemplu placa fara gaurile ei)."],
           ["Distanta proprie", "Alegeti randul conturului in lista, scrieti distanta si " + K("Aplica") + " (sau "
            "Enter). Gol = distanta implicita a operatiei. Valoarea apare si pe schita (2: 5 = conturul 2, 5 mm)."]],
          [4.6, 11.8])
    P("Regula: contururile alese care au <b>aceeasi distanta</b> se imbina - un contur aflat in alt contur este gol, "
      "iar unul aflat intr-un gol este din nou material. Un contur cu <b>distanta diferita</b> devine corp separat: "
      "nu mai face gol in conturul din jur, ci se extrudeaza pe distanta lui.")
    P("Exemplu - placa 100 x 60 x 10 cu trei bolturi de inaltimi diferite, desenate ca o singura schita (dreptunghi + "
      "3 cercuri):")
    STEPS([K("+ Extrudare") + ", " + K("Din DXF Manager") + ", " + K("Doar exteriorul") + ", distanta 10, OK: placa "
           "plina (cercurile nu fac gauri).",
           K("+ Extrudare") + ", " + K("Din DXF Manager") + ", " + K("Niciunul") + ", apoi click pe fiecare cerc si "
           "distanta proprie 5, 12, 20. <b>Plan de pornire: decalaj</b> = 10 (fata de sus a placii), OK: trei cilindri "
           "care pornesc de pe placa."])
    IMG_("p3d_contururi.png", 15, "Contururile alese: cercurile 2, 3, 4 cu distantele 5, 12, 20; placa (1) nealeasa.")
    IMG_("p3d_cilindri.png", 15, "Rezultatul: placa plina si cei trei cilindri de pe ea.")
    BOX("Daca o schita se reia din DXF Manager si un contur ales s-a mutat sau si-a schimbat marimea, alegerea "
        "contururilor se reface (toate alese) si apare un mesaj; o operatie salvata al carei contur nu mai exista apare "
        "cu rosu in arbore - editati-o si alegeti din nou contururile.", "warn")
    H1("Exemplu: flansa")
    IMG_("p3d_fata.png", 9, "Flansa exemplu - vederea din fata.")
    STEPS(["In DXF Manager desenati profilul flansei (jumatate din sectiune, la dreapta axei Y): de la X = 10 "
           "(raza alezajului) la X = 60, cu treapta butucului la X = 25. Apasati " + K("Piesa 3D") + ", " +
           K("+ Revolutie") + ", " + K("Din DXF Manager") + ", planul <b>XZ</b>, axa <b>axa Y a schitei</b>, 360 grade, OK.",
           "Desenati 4 cercuri Ø11 pe cercul de diametru 90 (desen nou), apoi " + K("+ Decupare") + ", " +
           K("Din DXF Manager") + ", planul <b>XY</b>, <b>Prin tot</b>, OK.",
           "Desenati dreptunghiul canalului de pana (8 x 13,3 de la centru), " + K("+ Decupare") + ", Prin tot.",
           K("Salveaza ca...") + " (flansa.p3d), apoi " + K("Export STEP") + " pentru programul CAM sau pentru "
           "client. Bara de jos arata volumul 172,423 cm3 si masa 1,354 kg (otel).",
           "Schimbati raza alezajului: dublu-click pe operatia 1, " + K("Editeaza in DXF Manager") + ", modificati "
           "cota, " + K("Din DXF Manager") + ", OK - piesa se reface cu gaurile si canalul."])
    BOX("Exemplul complet se deschide cu " + K("python piesa3d.py --exemplu") + ".", "info")
    H1("Fisiere")
    TABLE([["Fisier", "Continut"],
           [".p3d", "Proiectul piesei (text JSON): operatiile cu parametrii si schitele DXF incluse - un singur fisier, "
            "nu depinde de desenele din care s-au luat schitele. Implicit in folderul piese3d."],
           [".step", "Solidul exact (B-rep) pentru alte programe CAD / CAM."],
           [".stl", "Suprafata in triunghiuri (imprimare 3D, vizualizare)."]], [2.4, 14])


class Doc(MM.Doc):
    def __init__(self, fn):
        super().__init__(fn)
        self.title = "Piesa 3D - Manual de utilizare"

    def deco(self, c, doc):
        if doc.page == 1:
            return
        c.saveState()
        c.setFont("Arial", 8)
        c.setFillColor(colors.HexColor("#666666"))
        c.drawString(2.2 * cm, A4[1] - 1.2 * cm, "Piesa 3D - Manual de utilizare")
        c.drawRightString(A4[0] - 2.2 * cm, A4[1] - 1.2 * cm, f"versiunea {VERSIUNE} - {DATA}")
        c.setStrokeColor(colors.HexColor("#c8d0da"))
        c.line(2.2 * cm, A4[1] - 1.35 * cm, A4[0] - 2.2 * cm, A4[1] - 1.35 * cm)
        c.drawCentredString(A4[0] / 2, 1 * cm, str(doc.page))
        c.restoreState()


def write_log():
    import textwrap
    lines = ["Piesa 3D - istoricul modificarilor", "=" * 34,
             f"Versiunea curenta: {VERSIUNE} ({DATA}). Cele mai noi modificari sunt primele.", ""]
    for ver, dt, txt in ISTORIC:
        lines.append(f"v{ver}  -  {dt}")
        lines += textwrap.wrap(txt, 100, initial_indent="    ", subsequent_indent="    ")
        lines.append("")
    path = os.path.join(HERE, "Istoric_Piesa3D.txt")
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(lines))
    print("Istoric:", path)


def main():
    write_log()
    if "--imagini" in sys.argv:
        r = subprocess.run([sys.executable, os.path.join(HERE, "verificari_piesa3d.py"), "--imagini"])
        if r.returncode:
            print("ATENTIE: unele verificari Piesa 3D au esuat - vezi mesajele de mai sus")
    continut()
    Doc(OUT).multiBuild(story)
    print("Manual:", OUT)
    if os.path.isdir(DESKTOP_DIR):
        shutil.copy(OUT, os.path.join(DESKTOP_DIR, os.path.basename(OUT)))
        print("Copiat:", os.path.join(DESKTOP_DIR, os.path.basename(OUT)))


if __name__ == "__main__":
    main()
