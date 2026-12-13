"""Schema Relee: asambleaza sursele din src\\ intr-o singura pagina si face varianta portabila.

    python construieste.py              doar SchemaRelee.html (un singur fisier, merge in orice browser)
    python construieste.py --portabil   + Desktop\\Schema_Relee_Portabil\\ (SchemaRelee.exe) si .zip
"""
import base64
import glob
import io
import json
import os
import shutil
import subprocess
import sys
import zipfile

import matplotlib
from fontTools import subset
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(HERE, "SchemaRelee.html")
WORK = os.path.join(os.path.dirname(HERE), "_build_schema_relee")
DEST = os.path.join(os.path.expanduser("~"), "Desktop", "Schema_Relee_Portabil")

CITESTE = """Schema Relee - varianta portabila
=================================

Pornire: dublu-click pe SchemaRelee.exe. Nu trebuie instalat nimic.
Folderul se poate copia pe stick sau pe alt calculator cu Windows 10 / 11.
Programul se deschide in fereastra proprie prin Microsoft Edge (inclus in Windows); nu foloseste internetul.

  SchemaRelee.exe      programul
  SchemaRelee.html     acelasi program intr-un singur fisier, pentru orice calculator sau tableta cu browser
  biblioteci\\          fisierele programului - nu le mutati
  date\\                ultima lucrare, salvata automat
  exemple\\             proiecte de proba (.schr): se deschid din program cu butonul Deschide
  Manual_Schema_Relee.pdf  manualul (cu capitol extins despre analiza armonicilor)

Proiectele se salveaza in fisiere .schr, unde doriti. F1 in program = comenzi si taste.
"""


def font(nume):
    f = TTFont(os.path.join(matplotlib.get_data_path(), "fonts", "ttf", nume))
    o = subset.Options()
    o.hinting = False
    o.layout_features = []
    s = subset.Subsetter(o)
    cod = list(range(0x20, 0x7F)) + list(range(0xA0, 0x180)) + [ord(c) for c in "ȘșȚțΔΩηθµμπρφΣ√≤≥→←~–—„”“•…·²³°±×"]
    s.populate(unicodes=cod)
    s.subset(f)
    b = io.BytesIO()
    f.save(b)
    upm = f["head"].unitsPerEm
    harta = {u: [f.getGlyphID(g), round(f["hmtx"][g][0] * 1000 / upm)] for u, g in f.getBestCmap().items()}
    return {"b64": base64.b64encode(b.getvalue()).decode(), "map": harta}


def html():
    js = "const FONTURI=" + json.dumps({"n": font("DejaVuSans.ttf"), "b": font("DejaVuSans-Bold.ttf")}, separators=(",", ":")) + ";\n"
    for p in sorted(glob.glob(os.path.join(HERE, "src", "*.js"))):
        js += open(p, encoding="utf8").read() + "\n"
    assert "</script" not in js
    t = open(os.path.join(HERE, "src", "pagina.html"), encoding="utf8").read().replace("/*COD*/", js)
    open(HTML, "w", encoding="utf8", newline="\n").write(t)
    print("SchemaRelee.html", len(t) // 1024, "KB")


def portabil():
    os.makedirs(WORK, exist_ok=True)
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 255, 255), 48, fill="#172536")
    for a in ((128, 24, 128, 96), (128, 160, 128, 232), (128, 160, 72, 80)):
        d.line(a, fill="#f59e0b", width=24)
    ic = os.path.join(WORK, "icon.ico")
    im.save(ic, sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
    r = subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir", "--name", "SchemaRelee",
                        "--contents-directory", "biblioteci", "--icon", ic, "--add-data", HTML + os.pathsep + ".",
                        "--exclude-module", "tkinter", "--distpath", os.path.join(WORK, "dist"), "--workpath", os.path.join(WORK, "build"),
                        "--specpath", WORK, os.path.join(HERE, "schema_relee.py")], cwd=WORK)
    if r.returncode:
        sys.exit("EROARE: PyInstaller a esuat")
    b = os.path.join(WORK, "dist", "SchemaRelee")
    os.makedirs(os.path.join(DEST, "date"), exist_ok=True)      # datele existente raman neatinse
    lib = os.path.join(DEST, "biblioteci")
    if os.path.isdir(lib):
        shutil.rmtree(lib)
    shutil.copytree(os.path.join(b, "biblioteci"), lib)
    shutil.copy2(os.path.join(b, "SchemaRelee.exe"), DEST)
    shutil.copy2(HTML, DEST)
    ex = os.path.join(HERE, "exemple")
    if os.path.isdir(ex):
        shutil.copytree(ex, os.path.join(DEST, "exemple"), dirs_exist_ok=True)
    open(os.path.join(DEST, "CITESTE.txt"), "w", encoding="utf8").write(CITESTE)
    man = os.path.join(HERE, "manual", "Manual_Schema_Relee.pdf")
    if os.path.exists(man):
        shutil.copy2(man, DEST)
    with zipfile.ZipFile(DEST + ".zip", "w", zipfile.ZIP_DEFLATED) as z:
        for rad, _, fis in os.walk(DEST):
            if os.path.basename(rad) == "date":
                continue
            for f in fis:
                p = os.path.join(rad, f)
                z.write(p, os.path.relpath(p, os.path.dirname(DEST)))
    print("Gata:", DEST, round(os.path.getsize(DEST + ".zip") / 1e6, 1), "MB zip")


if __name__ == "__main__":
    html()
    if "--portabil" in sys.argv:
        portabil()
