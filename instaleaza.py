"""Descarca bibliotecile de la sursele oficiale, le verifica si reface indexul pieselor.
Se ruleaza din Instaleaza.bat. Ce exista deja si este bun nu se mai descarca."""
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import urllib.request
import zipfile
import zlib

AICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AICI)
from schema import biblioteci as B  # noqa: E402

PIESE = os.path.join(AICI, 'schema', 'piese_verificate.json')
SPICE = 'https://downloads.sourceforge.net/project/ngspice/ng-spice-rework/47/'
KICAD = 'https://gitlab.com/kicad/libraries/{0}/-/archive/10.0.9/{0}-10.0.9.zip'
# la .7z se verifica fisierul; la .zip continutul, fiindca serverele pot impacheta altfel aceleasi fisiere
SURSE = [
    ('kicad-symbols-10.0.9.zip', KICAD.format('kicad-symbols'), 'SIMB'),
    ('kicad-footprints-10.0.9.zip', KICAD.format('kicad-footprints'), 'CAPS'),
    ('KiCad-Spice-Library.zip', 'https://codeload.github.com/kicad-spice-library/KiCad-Spice-Library/zip/3d7c89f4979de2548f8503e711e3eea31c55da46', 'MODE'),
    ('ngspice-47_dll_64.7z', SPICE + 'ngspice-47_dll_64.7z', '5bf5eec7db989f74849cdb32f7df62693f4f149cceeebcbd222eb35c2bb821eb'),
    ('ngspice-47_64.7z', SPICE + 'ngspice-47_64.7z', '59225971bd68cdd1199443649aa4615a9e6d684933f205ab49006a3942518f5a'),
]


def amprenta(f):
    h = hashlib.sha256()
    if f.endswith('.zip'):
        for a in sorted((i.filename.split('/', 1)[-1], i.CRC, i.file_size) for i in zipfile.ZipFile(f).infolist() if not i.is_dir()):
            h.update(repr(a).encode())
    else:
        with open(f, 'rb') as g:
            for b in iter(lambda: g.read(1 << 20), b''):
                h.update(b)
    return h.hexdigest()


def bun(f, semn):
    try:
        return os.path.exists(f) and amprenta(f) == semn
    except (zipfile.BadZipFile, OSError):
        return False


def descarca(url, f):
    q = urllib.request.Request(url, headers={'User-Agent': 'curl/8'})
    with urllib.request.urlopen(q, timeout=60) as r, open(f + '.part', 'wb') as g:
        tot, n = int(r.headers.get('Content-Length') or 0), 0
        while b := r.read(1 << 18):
            g.write(b)
            n += len(b)
            print(f'\r   {n / 1e6:6.1f} MB' + (f' din {tot / 1e6:.1f}' if tot else ''), end='', flush=True)
    print()
    os.replace(f + '.part', f)


def motor():
    import py7zr
    dest = os.path.join(B.BAZA, 'ngspice')
    os.makedirs(dest, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=B.BAZA) as t:
        py7zr.SevenZipFile(os.path.join(B.ARH, 'ngspice-47_dll_64.7z')).extractall(t)
        with py7zr.SevenZipFile(os.path.join(B.ARH, 'ngspice-47_64.7z')) as z:
            dll = [n for n in z.getnames() if n.rsplit('/', 1)[-1] in ('samplerate.dll', 'sndfile.dll')]
        py7zr.SevenZipFile(os.path.join(B.ARH, 'ngspice-47_64.7z')).extract(t, dll)
        for n in dll:
            shutil.copy(os.path.join(t, n), os.path.join(t, 'Spice64_dll', 'dll-vs'))
        os.makedirs(os.path.join(t, 'Spice64_dll', 'gol'))
        with open(os.path.join(t, 'Spice64_dll', 'gol', 'spinit'), 'w') as g:
            g.write('* gol: modulele se incarca din program\n')
        shutil.rmtree(os.path.join(dest, 'Spice64_dll'), ignore_errors=True)
        shutil.move(os.path.join(t, 'Spice64_dll'), dest)


def _semn(txt):
    return hashlib.md5(zlib.decompress(txt)).hexdigest()


def scrie_piese():
    """index -> schema/piese_verificate.json (rezultatul testelor, ca sa nu fie refacute pe fiecare calculator)"""
    c = B.db()
    out = []
    for r in c.execute('select * from piesa order by lib,nume').fetchall():
        m = c.execute('select text from model where id=?', (r['model'],)).fetchone() if str(r['model']).isdigit() else None
        out.append([r['lib'], r['nume'], r['clasa'], 'md5:' + _semn(m[0]) if m else r['model'], r['ordine'], r['test']])
    with open(PIESE, 'w', encoding='utf-8', newline='\n') as g:
        g.write('[\n' + ',\n'.join(json.dumps(a, ensure_ascii=False) for a in out) + '\n]\n')
    print(len(out), 'piese')


def pune_piese():
    c = sqlite3.connect(B.INDEX)
    m = {}
    for i, t in c.execute('select id,text from model order by id desc'):
        m['md5:' + _semn(t)] = i
    L = json.load(open(PIESE, encoding='utf-8'))
    c.execute('delete from piesa')
    n = [(a, b, d, m.get(e, e), f, g) for a, b, d, e, f, g in L if not str(e).startswith('md5:') or e in m]
    c.executemany('insert into piesa values(?,?,?,?,?,?)', n)
    c.commit()
    c.close()
    return len(n), len(L)


def main():
    os.makedirs(B.ARH, exist_ok=True)
    semne = json.load(open(os.path.join(AICI, 'schema', 'semne.json')))
    nou = False
    for nume, url, s in SURSE:
        f, s = os.path.join(B.ARH, nume), semne.get(s, s)
        if bun(f, s):
            print('Exista:', nume)
            continue
        print('Descarc:', url)
        descarca(url, f)
        nou = True
        if not bun(f, s):
            os.remove(f)
            sys.exit(f'{nume} nu este fisierul asteptat (descarcare intrerupta sau schimbat pe server). Porneste din nou Instaleaza.bat.')
    if nou or not os.path.exists(os.path.join(B.BAZA, 'ngspice', 'Spice64_dll', 'gol', 'spinit')):
        print('Pregatesc motorul de simulare...')
        motor()
    if nou or not os.path.exists(B.INDEX):
        print('Fac indexul pieselor...')
        B.construieste_index()
    a, b = pune_piese()
    print(f'Gata: {a} din {b} piese verificate.')


if __name__ == '__main__':
    if '--scrie-piese' in sys.argv:
        scrie_piese()
    else:
        main()
