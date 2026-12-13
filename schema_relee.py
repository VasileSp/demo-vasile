"""Schema Relee - lansatorul: serveste pagina local (doar pe acest calculator) si o deschide in fereastra proprie.

    SchemaRelee.exe [proiect.schr]
    SchemaRelee.exe --autotest raport.txt      verificare automata, fara fereastra
"""
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

INGHETAT = getattr(sys, "frozen", False)
RES = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
BAZA = os.path.dirname(sys.executable) if INGHETAT else RES
DATE = os.path.join(BAZA, "date")
AUTO = os.path.join(DATE, "ultima_lucrare.schr")
CHEIE = secrets.token_hex(16)
fisier = None
ultimul = [time.time()]
raport = []


class Server(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _trimite(self, b, tip="application/json", cod=200):
        self.send_response(cod)
        self.send_header("Content-Type", tip + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _permis(self, cheie=True):
        ultimul[0] = time.time()
        ok = self.headers.get("Host") == "127.0.0.1:%d" % self.server.server_port and (not cheie or self.headers.get("X-Cheie") == CHEIE)
        if not ok:
            self._trimite(b"{}", cod=403)
        return ok

    def do_GET(self):
        cale = self.path.split("?")[0]
        if cale == "/":
            if self._permis(False):
                t = open(os.path.join(RES, "SchemaRelee.html"), encoding="utf8").read()
                self._trimite(t.replace("<!--API-->", "<script>window.SR_API={cheie:'%s'}</script>" % CHEIE).encode("utf8"), "text/html")
        elif cale == "/api/start":
            if self._permis():
                r = {}
                try:
                    if fisier:
                        r = {"fisier": open(fisier, encoding="utf-8-sig").read(), "nume": os.path.basename(fisier)}
                    elif os.path.isfile(AUTO):
                        r = {"auto": open(AUTO, encoding="utf8").read()}
                except OSError:
                    pass
                self._trimite(json.dumps(r).encode("utf8"))
        else:
            self._trimite(b"", cod=404)

    def do_POST(self):
        if not self._permis():
            return
        n = int(self.headers.get("Content-Length") or 0)
        if self.path == "/api/raport" and n < 1_000_000:
            raport.append(self.rfile.read(n).decode("utf8"))
            return self._trimite(b"{}")
        if self.path != "/api/auto" or n > 50_000_000:
            return self._trimite(b"{}", cod=400)
        b = self.rfile.read(n)
        try:
            json.loads(b)
            os.makedirs(DATE, exist_ok=True)
            with open(AUTO + ".tmp", "wb") as f:
                f.write(b)
            os.replace(AUTO + ".tmp", AUTO)
            self._trimite(b"{}")
        except (OSError, ValueError):
            self._trimite(b"{}", cod=500)


def browser():
    for r in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData"):
        for p in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            c = os.path.join(os.environ.get(r, ""), p)
            if os.path.isfile(c):
                return c
    return None


def main():
    global fisier
    s = None
    for port in (47811, 47812, 47813, 0):      # port fix, ca setarile ferestrei sa se pastreze
        try:
            s = ThreadingHTTPServer(("127.0.0.1", port), Server)
            break
        except OSError:
            continue
    threading.Thread(target=s.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/" % s.server_port
    b = browser()
    if "--autotest" in sys.argv:
        i = sys.argv.index("--autotest")
        rap = os.path.abspath(sys.argv[i + 1]) if len(sys.argv) > i + 1 else os.path.join(BAZA, "raport.txt")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            p = subprocess.Popen([b, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + t, url + "?autotest"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
            t0 = time.time()
            while not raport and time.time() - t0 < 120:
                time.sleep(.2)
            p.terminate()
            p.wait()
        txt = raport[0] if raport else "ERR  pagina nu a raspuns"
        with open(rap, "w", encoding="utf8") as f:
            f.write(txt)
        sys.exit(1 if "\nERR" in "\n" + txt else 0)
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if a and os.path.isfile(a[0]):
        fisier = os.path.abspath(a[0])
    if b:
        # profil separat: fereastra are procesul ei, iar programul se inchide odata cu ea
        prof = os.path.join(tempfile.gettempdir(), "SchemaRelee_%d" % s.server_port)
        p = subprocess.Popen([b, "--app=" + url, "--user-data-dir=" + prof, "--no-first-run", "--no-default-browser-check", "--disable-sync", "--start-maximized"])
        p.wait()
    else:
        webbrowser.open(url)
        while time.time() - ultimul[0] < 4 * 3600:
            time.sleep(30)


if __name__ == "__main__":
    main()
