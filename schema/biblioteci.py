"""Acces la bibliotecile descarcate: simboluri si capsule KiCad, modele SPICE.

Arhivele raman impachetate; indexul (index.sqlite) spune unde este fiecare piesa.
Refacere index:  python -m schema.biblioteci
"""
import functools
import hashlib
import os
import re
import sqlite3
import sys
import zipfile
import zlib
from concurrent.futures import ProcessPoolExecutor

from cablaj.capsule import _sexpr, din_kicad

BAZA = os.path.join(getattr(sys, '_MEIPASS', None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'biblioteci')
ARH = os.path.join(BAZA, '_arhive')
INDEX = os.path.join(BAZA, 'index.sqlite')
Z_SIMB = os.path.join(ARH, 'kicad-symbols-10.0.9.zip')
Z_CAPS = os.path.join(ARH, 'kicad-footprints-10.0.9.zip')
Z_MOD = os.path.join(ARH, 'KiCad-Spice-Library.zip')
_PROP = re.compile(r'\(property "([^"]+)" "((?:[^"\\]|\\.)*)"')


def _simboluri(nume):
    z, out = zipfile.ZipFile(Z_SIMB), []
    for n in nume:
        t = z.read(n).decode('utf-8', 'replace')
        lib = n.split('/')[1].rsplit('.', 1)[0]
        m = re.search(r'\(symbol "([^"]+)"', t)
        if not m:
            continue
        p = dict(_PROP.findall(t))
        e = re.search(r'\(extends "([^"]+)"\)', t)
        pini = [] if e else [(a, b) for b, a in re.findall(r'\(pin \w+ \w+.*?\(name "((?:[^"\\]|\\.)*)".*?\(number "([^"]*)"', t, re.S)]
        out.append((lib, m.group(1), p.get('Description', ''), p.get('ki_keywords', ''), p.get('Footprint', ''), p.get('ki_fp_filters', ''),
                    e.group(1) if e else '', p.get('Reference', 'U'), '|'.join(f'{a}={b}' for a, b in pini), p.get('Datasheet', '')))
    return out


_CAP = re.compile(r'^\s*\.(model|subckt)\s+(\S+)\s*(.*)$', re.I)


def _modele(nume):
    """desparte fisierele in .model / .subckt; modelele din interiorul unui .subckt raman in el"""
    z, out = zipfile.ZipFile(Z_MOD), []
    for n in nume:
        brut = z.read(n).decode('latin1').replace('\r\n', '\n').replace('\r', '\n')
        linii = brut.split('\n')
        fis = n.split('/', 2)[2]
        i, N, com = 0, len(linii), []
        while i < N:
            l = linii[i]
            m = _CAP.match(l)
            if not m:
                com = (com + [l])[-16:] if l.startswith('*') else ([] if l.strip() else com)
                i += 1
                continue
            j = i + 1
            if m.group(1).lower() == 'model':
                while j < N and (linii[j].lstrip().startswith('+') or (linii[j].startswith('*') and j + 1 < N and linii[j + 1].lstrip().startswith('+'))):
                    j += 1
                r = m.group(3)
                am = re.match(r'(?i)ako:\S+\s+(\w+)', r) or re.match(r'\(?\s*(\w+)', r)
                tip, pini = (am.group(1).upper() if am else '?'), ''
                if re.match(r'(?i)ako:', r):
                    i = j
                    continue
            else:
                ad = 1
                while j < N and ad:
                    q = linii[j].strip().lower()
                    if q.startswith('.subckt'):
                        ad += 1
                    elif q.startswith('.ends'):
                        ad -= 1
                    j += 1
                if ad:
                    i += 1
                    continue
                cap, k = m.group(3), i + 1
                while k < j and (linii[k].startswith('+') or linii[k].startswith('*')):
                    if linii[k].startswith('+'):
                        cap += ' ' + linii[k][1:]
                    k += 1
                cap = re.split(r'(?i)\bparams\s*:|\boptional\s*:|[;$]', cap)[0]
                pini = ' '.join(a for a in cap.replace('(', ' ').replace(')', ' ').split() if '=' not in a)
                tip = 'SUBCKT'
            txt = '\n'.join(linii[i:j])
            out.append((m.group(2), tip, pini, fis, '\n'.join(com) if tip == 'SUBCKT' else '', txt))
            com = []
            i = j
    return out


def cheie(s):
    return re.sub(r'[^A-Z0-9]', '', s.upper())


def _bucati(l, n=12):
    k = max(1, len(l) // (n * 4))
    return [l[i:i + k] for i in range(0, len(l), k)]


def construieste_index(progres=print):
    tmp = INDEX + '.nou'
    if os.path.exists(tmp):
        os.remove(tmp)
    db = sqlite3.connect(tmp)
    db.executescript('''
      create table simb(lib, nume, descr, chei, capsula, filtre, extinde, prefix, pini, foaie, primary key(lib, nume));
      create table caps(lib, nume, cale, primary key(lib, nume));
      create table model(id integer primary key, nume, cheie, tip, pini, fisier, com, text);
      create table piesa(lib, nume, clasa, model, ordine, test, primary key(lib, nume));''')
    with ProcessPoolExecutor(max(2, (os.cpu_count() or 4) - 2)) as ex:
        n = [a for a in zipfile.ZipFile(Z_SIMB).namelist() if a.endswith('.kicad_sym')]
        for r in ex.map(_simboluri, _bucati(n)):
            db.executemany('insert or ignore into simb values(?,?,?,?,?,?,?,?,?,?)', r)
        progres('simboluri', db.execute('select count(*) from simb').fetchone()[0])
        for a in zipfile.ZipFile(Z_CAPS).namelist():
            if a.endswith('.kicad_mod'):
                p = a.split('/')
                db.execute('insert or ignore into caps values(?,?,?)', (p[1].rsplit('.', 1)[0], p[2][:-10], a))
        progres('capsule', db.execute('select count(*) from caps').fetchone()[0])
        n = [a.filename for a in zipfile.ZipFile(Z_MOD).infolist() if '/Models/' in a.filename and not a.is_dir()]
        vaz = set()
        for r in ex.map(_modele, _bucati(n)):
            for nume, tip, pini, fis, com, txt in r:
                h = hashlib.md5(re.sub(r'\s+', ' ', txt).upper().encode()).digest()
                if h not in vaz:
                    vaz.add(h)
                    db.execute('insert into model(nume,cheie,tip,pini,fisier,com,text) values(?,?,?,?,?,?,?)',
                               (nume, cheie(nume), tip, pini, fis, com, zlib.compress(txt.encode('utf-8'))))
        progres('modele', db.execute('select count(*) from model').fetchone()[0])
    db.execute('create index im on model(cheie)')
    # pinii simbolurilor derivate se iau de la baza
    for _ in range(3):
        db.execute("""update simb set pini=(select b.pini from simb b where b.lib=simb.lib and b.nume=simb.extinde)
                      where extinde<>'' and pini=''""")
    db.commit()
    db.close()
    os.replace(tmp, INDEX)


@functools.lru_cache(1)
def db():
    if not os.path.exists(INDEX):
        raise FileNotFoundError('Lipseste indexul bibliotecilor. Ruleaza: python -m schema.biblioteci')
    c = sqlite3.connect(f'file:{INDEX}?mode=ro', uri=True, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


if __name__ == '__main__':
    construieste_index()
