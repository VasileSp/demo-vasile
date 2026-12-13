"""NOVA Studio: face varianta portabila (NovaStudio.exe) cu tot ce trebuie pentru incarcarea pe placi.

    python construieste.py --portabil   ->  Desktop\\NovaStudio_Portabil\\ si .zip

In folder intra si arduino-cli + pachetul placilor AVR (Uno, Nano, Mega), copiate din instalarea
Arduino IDE de pe acest calculator, ca programul sa compileze si sa incarce pe placa fara nimic instalat.
"""
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(os.path.dirname(HERE), "_build_nova_studio")
DEST = os.path.join(os.path.expanduser("~"), "Desktop", "NovaStudio_Portabil")
A15 = os.path.join(os.environ["LOCALAPPDATA"], "Arduino15")

CITESTE = """NOVA Studio - varianta portabila
================================

Pornire: dublu-click pe NovaStudio.exe. Nu trebuie instalat nimic (nici Arduino IDE).
Folderul se poate copia pe stick sau pe alt calculator cu Windows 10 / 11.
Fereastra se deschide prin Microsoft Edge (inclus in Windows); simularea nu foloseste internetul.

  NovaStudio.exe     programul: montaj, programare cu blocuri, simulare electrica, incarcare pe placa
  biblioteci\\        fisierele programului - nu le mutati
  arduino-cli\\       compilatorul, placile Arduino AVR (Uno, Nano, Mega) si bibliotecile - nu le mutati
  date\\              ultima lucrare, salvata automat

Incarcarea pe placa: conectati placa pe USB; programul o detecteaza singur (sus: "placa: ...").
La clonele cu CH340 alegeti tipul placii in tabul PLACA REALA (Nano chinezesc: "bootloader vechi").
Pe un calculator nou, clonele CH340 au nevoie o singura data de driverul CH340 (Windows Update il gaseste de obicei).
UNO R4 (Minima / WiFi): se simuleaza complet; pentru incarcarea pe placa, programul cere o singura data
instalarea pachetului R4 (buton in tabul PLACA REALA, cu internet). ESP32 nu e inclus.

Biblioteci: butonul BIBLIOTECI (sus) - cautare in catalogul Arduino, instalare (cu internet) sau din .zip,
functiile fiecarei biblioteci si exemplele ei. In blocuri: "folosește biblioteca" + "apelează".
Bibliotecile instalate se pastreaza in arduino-cli\\schite\\libraries.

Verificare automata: NovaStudio.exe --autotest raport.txt
"""


def icon():
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 255, 255), 48, fill="#05101e")
    d.polygon([(128, 28), (228, 128), (128, 228), (28, 128)], outline="#00e5ff", width=18)
    d.polygon([(128, 84), (172, 128), (128, 172), (84, 128)], fill="#ff2bd6")
    p = os.path.join(WORK, "icon.ico")
    im.save(p, sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
    return p


def cli_sursa():
    for b in (os.environ.get("ProgramFiles", ""), os.environ.get("LOCALAPPDATA", "") + "\\Programs"):
        c = os.path.join(b, "Arduino IDE", "resources", "app", "lib", "backend", "resources", "arduino-cli.exe")
        if os.path.isfile(c):
            return c
    sys.exit("EROARE: nu gasesc arduino-cli (Arduino IDE 2)")


def portabil():
    os.makedirs(WORK, exist_ok=True)
    r = subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir", "--name", "NovaStudio",
                        "--contents-directory", "biblioteci", "--icon", icon(), "--add-data", os.path.join(HERE, "web") + os.pathsep + "web",
                        "--distpath", os.path.join(WORK, "dist"), "--workpath", os.path.join(WORK, "build"),
                        "--specpath", WORK, os.path.join(HERE, "nova_studio.py")], cwd=WORK)
    if r.returncode:
        sys.exit("EROARE: PyInstaller a esuat")
    b = os.path.join(WORK, "dist", "NovaStudio")
    os.makedirs(os.path.join(DEST, "date"), exist_ok=True)      # datele existente raman neatinse
    lib = os.path.join(DEST, "biblioteci")
    if os.path.isdir(lib):
        shutil.rmtree(lib)
    shutil.copytree(os.path.join(b, "biblioteci"), lib)
    shutil.copy2(os.path.join(b, "NovaStudio.exe"), DEST)
    # compilatorul + pachetul AVR
    cd = os.path.join(DEST, "arduino-cli")
    os.makedirs(os.path.join(cd, "schite"), exist_ok=True)
    shutil.copy2(cli_sursa(), cd)
    dd = os.path.join(cd, "date")
    for sub in (r"packages\arduino", r"packages\builtin"):
        if os.path.isdir(os.path.join(dd, sub)):
            shutil.rmtree(os.path.join(dd, sub))
        shutil.copytree(os.path.join(A15, sub), os.path.join(dd, sub))
    if os.path.isdir(os.path.join(A15, "libraries")):          # bibliotecile incluse in Arduino IDE (Servo, LiquidCrystal, SD...)
        if os.path.isdir(os.path.join(dd, "libraries")):
            shutil.rmtree(os.path.join(dd, "libraries"))
        shutil.copytree(os.path.join(A15, "libraries"), os.path.join(dd, "libraries"))
    for f in ("package_index.json", "package_index.json.sig", "library_index.json", "library_index.json.sig", "inventory.yaml"):
        if os.path.isfile(os.path.join(A15, f)):
            shutil.copy2(os.path.join(A15, f), dd)
    open(os.path.join(DEST, "CITESTE.txt"), "w", encoding="utf8").write(CITESTE)
    with zipfile.ZipFile(DEST + ".zip", "w", zipfile.ZIP_DEFLATED) as z:
        for rad, _, fis in os.walk(DEST):
            rel = os.path.relpath(rad, DEST)
            if rel == "date" or rel.startswith("date" + os.sep):
                continue
            for f in fis:
                p = os.path.join(rad, f)
                z.write(p, os.path.relpath(p, os.path.dirname(DEST)))
    print("Gata:", DEST, round(os.path.getsize(DEST + ".zip") / 1e6, 1), "MB zip")


if __name__ == "__main__":
    if "--portabil" in sys.argv:
        portabil()
    else:
        print(__doc__)
