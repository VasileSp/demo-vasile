"""Varianta PORTABILA a DXF Manager: un folder care merge pe orice calculator cu Windows, fara Python.

Rulare (din folderul proiectului):
    python portabil\\build_portabil.py              varianta DOAR DXF (implicit; la fel ca --doar-dxf)
    python portabil\\build_portabil.py --complet    varianta COMPLETA: DXF Manager + Stanta (stanta.py)
    python portabil\\build_portabil.py --3d         DXF Manager 2D + Piesa 3D (piesa3d.py, OpenCASCADE + VTK)
    python portabil\\build_portabil.py --complet --3d   toate modulele
    (--destinatie CALE = alt folder de iesire, de ex. pentru o proba; --fara-zip = fara arhiva)

Rezultat:  Desktop\\DXF_Manager_Portabil\\           (doar DXF; + DXF_Manager_Portabil.zip langa el)
           Desktop\\DXF_Manager_Portabil_Complet\\   (complet; + .zip): in plus butonul Stanta,
               manual\\Manual_Stanta.pdf, manual\\Prezentare_Stanta.pptx, exemple\\exemplu_stanta.dxf
           Desktop\\DXF_Manager_Portabil_3D\\        (cu --3d; + .zip): in plus butonul Piesa 3D,
               manual\\Manual_Piesa3D.pdf, exemple\\flansa.p3d (~200-300 MB in plus: nucleul 3D)
           Desktop\\DXF_Manager_Portabil_Complet_3D\\ (--complet --3d)
Fara --3d se compileaza cu --exclude-module piesa3d (si nucleul 3D): butonul Piesa 3D nu apare (load_piesa3d()).
Varianta doar DXF se compileaza cu --exclude-module stanta: programul vede ca modulul lipseste si nu arata
butonul Stanta, nici tutorialul lui (load_stanta() in dxf_manager.py). Ambele variante din acelasi cod.
    DXF_Manager.exe          programul (dublu-click)
    biblioteci\\              Python + toate bibliotecile (nu se umbla in el)
    date\\desene.db           baza de desene
    date\\desene\\            DXF-urile din baza
    export\\                  PDF-urile si notele de comanda exportate
    manual\\                  Manual_DXF_Manager.pdf + Istoric_modificari.txt
    exemple\\                 exemplu_flansa.dxf
    CITESTE.txt              ce este fiecare lucru

La o reconstruire, baza si desenele din folderul portabil NU se suprascriu (se inlocuiesc doar programul,
bibliotecile, manualul si exemplele). Prima data, baza si desenele se copiaza din Desktop\\DXF_Manager
(copia de lucru), daca exista, altfel din proiect.
"""
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DESKTOP = os.path.join(os.path.expanduser("~"), "Desktop")
LIVE = os.path.join(DESKTOP, "DXF_Manager")                # copia de lucru (programul + desenele utilizatorului)
COMPLET = "--complet" in sys.argv                        # altfel: doar DXF (implicit / --doar-dxf)
CU3D = "--3d" in sys.argv                                # modulul Piesa 3D (piesa3d.py + build123d + vtk)
SUF = ("_Complet" if COMPLET else "") + ("_3D" if CU3D else "")
DEST = os.path.join(DESKTOP, "DXF_Manager_Portabil" + SUF)
if "--destinatie" in sys.argv:
    DEST = os.path.abspath(sys.argv[sys.argv.index("--destinatie") + 1])
WORK = os.path.join(os.path.dirname(REPO), "_build_portabil" + SUF.lower())   # intermediare (in afara git)
# nucleul 3D si ce trage dupa el (excluse fara --3d, ca exe-ul 2D sa ramana mic)
MOD_3D = ["piesa3d", "build123d", "OCP", "vtk", "vtkmodules", "pyvista", "IPython", "lib3mf", "ocpsvg",
          "ocp_gordon", "bd_materials", "threejs_materials", "trianglesolver"]

CITESTE = """DXF Manager - varianta portabila
================================

Pornire: dublu-click pe DXF_Manager.exe. Nu trebuie instalat nimic (nici Python).
Tot folderul se poate copia pe stick sau pe alt calculator cu Windows 10 / 11 si merge la fel.

Ce este in folder:
  DXF_Manager.exe      programul
  biblioteci\\          bibliotecile programului - NU stergeti si nu mutati nimic din el
  date\\desene.db       baza de desene (coduri, denumiri, destinatii)
  date\\desene\\        desenele DXF din baza
  export\\              PDF-urile si notele de comanda exportate (cate un subfolder cu data si ora)
  manual\\              Manual_DXF_Manager.pdf (si butonul Manual din program) + Istoric_modificari.txt
  exemple\\             un desen de proba (exemplu_flansa.dxf)

Copie de siguranta: copiati periodic tot folderul (sau macar folderul date\\) in alt loc.
Varianta portabila NU se sincronizeaza singura cu GitHub: desenele de aici sunt separate de
cele din Desktop\\DXF_Manager.
"""


def run_pyinstaller():
    os.makedirs(WORK, exist_ok=True)
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir",
           "--name", "DXF_Manager", "--contents-directory", "biblioteci",
           "--collect-data", "ezdxf", "--collect-submodules", "ezdxf",
           "--collect-submodules", "shapely", "--hidden-import", "PIL._tkinter_finder",
           # matplotlib incarca dinamic backend-urile de salvare (PDF-ul desenelor!) - PyInstaller nu le vede singur
           "--hidden-import", "matplotlib.backends.backend_pdf", "--hidden-import", "matplotlib.backends.backend_svg",
           "--hidden-import", "matplotlib.backends.backend_ps", "--hidden-import", "matplotlib.backends.backend_agg",
           "--distpath", os.path.join(WORK, "dist"), "--workpath", os.path.join(WORK, "build"),
           "--specpath", WORK]
    cmd += ["--hidden-import", "stanta"] if COMPLET else ["--exclude-module", "stanta"]
    if CU3D:
        cmd += ["--hidden-import", "piesa3d", "--collect-all", "build123d", "--collect-all", "OCP",
                "--collect-all", "lib3mf", "--collect-all", "ocpsvg", "--collect-all", "bd_materials",
                "--collect-submodules", "vtkmodules", "--hidden-import", "vtk"]
    else:
        for m in MOD_3D:
            cmd += ["--exclude-module", m]
    cmd.append(os.path.join(REPO, "dxf_manager.py"))
    print("PyInstaller ...")
    r = subprocess.run(cmd, cwd=WORK)
    if r.returncode:
        sys.exit("EROARE: PyInstaller a esuat")
    return os.path.join(WORK, "dist", "DXF_Manager")


def assemble(built):
    os.makedirs(DEST, exist_ok=True)
    # programul + bibliotecile (se inlocuiesc complet)
    shutil.copy2(os.path.join(built, "DXF_Manager.exe"), os.path.join(DEST, "DXF_Manager.exe"))
    lib = os.path.join(DEST, "biblioteci")
    if os.path.isdir(lib):
        shutil.rmtree(lib)
    shutil.copytree(os.path.join(built, "biblioteci"), lib)
    # datele: numai daca nu exista deja (nu suprascriem desenele utilizatorului)
    date = os.path.join(DEST, "date")
    src_root = LIVE if os.path.isfile(os.path.join(LIVE, "desene.db")) else REPO
    if not os.path.isfile(os.path.join(date, "desene.db")):
        os.makedirs(date, exist_ok=True)
        if os.path.isfile(os.path.join(src_root, "desene.db")):
            shutil.copy2(os.path.join(src_root, "desene.db"), os.path.join(date, "desene.db"))
        if os.path.isdir(os.path.join(src_root, "desene")):
            shutil.copytree(os.path.join(src_root, "desene"), os.path.join(date, "desene"), dirs_exist_ok=True)
        print(f"Date copiate din {src_root}")
    else:
        print("Datele existente din folderul portabil au fost pastrate.")
    os.makedirs(os.path.join(date, "desene"), exist_ok=True)
    os.makedirs(os.path.join(DEST, "export"), exist_ok=True)
    # manualul, istoricul, exemplele
    man = os.path.join(DEST, "manual")
    os.makedirs(man, exist_ok=True)
    docs = [("manual", "Manual_DXF_Manager.pdf"), ("manual", "Istoric_modificari.txt")]
    if COMPLET:
        docs += [("manual", "Manual_Stanta.pdf"), ("prezentare", "Prezentare_Stanta.pptx")]
    if CU3D:
        docs += [("manual", "Manual_Piesa3D.pdf")]
    for d, f in docs:
        p = os.path.join(REPO, d, f)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(man, f))
    for f, keep in (("Manual_Stanta.pdf", COMPLET), ("Prezentare_Stanta.pptx", COMPLET),
                    ("Manual_Piesa3D.pdf", CU3D)):              # nu ramane din alta varianta
        if not keep and os.path.isfile(os.path.join(man, f)):
            os.remove(os.path.join(man, f))
    vsrc = os.path.join(REPO, "voce")                              # vocea tutorialelor (mp3, tutoriale_voce.py)
    if os.path.isdir(vsrc):
        shutil.copytree(vsrc, os.path.join(DEST, "voce"), dirs_exist_ok=True)
    ex = os.path.join(DEST, "exemple")
    os.makedirs(ex, exist_ok=True)
    for f in ["exemplu_flansa.dxf"] + (["exemplu_stanta.dxf"] if COMPLET else []):
        p = os.path.join(REPO, f)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(ex, f))
    if CU3D:                                                     # piesa exemplu 3D (flansa)
        sys.path.insert(0, REPO)
        import piesa3d
        piesa3d.save_project(os.path.join(ex, "flansa.p3d"), piesa3d.demo_features())
    if COMPLET:
        extra = ("\nVarianta COMPLETA: butonul Stanta (deasupra desenului, dreapta) proiecteaza stante progresive\n"
                 "de decupare plana. Manualul: manual\\Manual_Stanta.pdf; prezentarea: manual\\Prezentare_Stanta.pptx;\n"
                 "piesa de proba: exemple\\exemplu_stanta.dxf.\n")
    else:
        extra = "\nVarianta fara modulul Stanta.\n"
    if CU3D:
        extra += ("\nCu modulul Piesa 3D: butonul Piesa 3D (deasupra desenului, dreapta) face piese solide din\n"
                  "schitele DXF (extrudare, decupare, revolutie), export STEP / STL. Manualul: manual\\Manual_Piesa3D.pdf;\n"
                  "piesa de proba: exemple\\flansa.p3d (Deschide... in fereastra Piesa 3D).\n")
    else:
        extra += "Varianta 2D (fara modulul Piesa 3D).\n"
    with open(os.path.join(DEST, "CITESTE.txt"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write(CITESTE + extra)


def make_zip():
    z = DEST + ".zip"
    if os.path.exists(z):
        os.remove(z)
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for dp, _, files in os.walk(DEST):
            for f in files:
                full = os.path.join(dp, f)
                zf.write(full, os.path.join(os.path.basename(DEST), os.path.relpath(full, DEST)))
    print("Arhiva:", z, f"({os.path.getsize(z) / 1e6:.0f} MB)")


if __name__ == "__main__":
    built = run_pyinstaller()
    assemble(built)
    if "--fara-zip" not in sys.argv:
        make_zip()
    print("Gata:", DEST)
