"""Modelul proiectului de cablaj: piese, legaturi, placa, reguli, rezultat rutare."""
import copy
import json
import re

import numpy as np
import shapely
from shapely.geometry import LineString, Point, box

from . import capsule

REGULI = dict(straturi=2, izolatie=0.3, traseu_min=0.4, traseu_max=3.0, margine=0.5,
              via_d=1.6, via_gaura=0.8, spatiu=2.0, cupru_um=35.0, delta_t=20.0, plan='')


class Eroare(Exception):
    pass


class Proiect:
    def __init__(self):
        self.titlu = 'Cablaj nou'
        self.piese = {}      # ref -> dict(ref, capsula, val, x, y, rot, spate, fix)
        self.capsule = {}    # nume -> capsula
        self.nets = {}       # nume -> [(ref, pad), ...]
        self.curent = {}     # nume -> A cerut
        self.placa = dict(x0=0.0, y0=0.0, w=80.0, h=60.0, auto=True)
        self.reguli = dict(REGULI)
        self.trasee = []     # dict(net, strat 'F'|'B', p=[[x,y,raza],...])
        self.vias = []       # dict(net, x, y)
        self.nerutate = []   # [(net, (x1,y1), (x2,y2))]

    # ---- salvare
    def dict(self):
        return dict(format='cablaj-1', titlu=self.titlu, piese=list(self.piese.values()), capsule=self.capsule,
                    nets={k: [list(a) for a in v] for k, v in self.nets.items()}, curent=self.curent, placa=self.placa,
                    reguli=self.reguli, trasee=self.trasee, vias=self.vias, nerutate=self.nerutate)

    def json(self):
        return json.dumps(self.dict(), ensure_ascii=False)

    @classmethod
    def din_json(cls, txt):
        d = json.loads(txt)
        if d.get('format') != 'cablaj-1':
            raise Eroare('Fisierul nu este un proiect de cablaj.')
        p = cls()
        p.titlu = d['titlu']
        p.piese = {c['ref']: c for c in d['piese']}
        p.capsule = d['capsule']
        p.nets = {k: [tuple(a) for a in v] for k, v in d['nets'].items()}
        p.curent, p.placa = d['curent'], d['placa']
        p.reguli = {**REGULI, **d['reguli']}
        p.trasee, p.vias = d['trasee'], d['vias']
        p.nerutate = [(n, tuple(a), tuple(b)) for n, a, b in d['nerutate']]
        return p

    def copie(self):
        return copy.deepcopy(self)

    # ---- piese
    def ref_nou(self, prefix):
        i = 1
        while f'{prefix}{i}' in self.piese:
            i += 1
        return f'{prefix}{i}'

    def adauga(self, cap, ref=None, val='', x=0.0, y=0.0, rot=0):
        if isinstance(cap, str):
            cap = self.capsule.get(cap) or capsule.CATALOG.get(cap)
            if cap is None:
                raise Eroare('Capsula necunoscuta.')
        self.capsule[cap['nume']] = cap
        ref = ref or self.ref_nou(cap['prefix'])
        if ref in self.piese:
            raise Eroare(f'Exista deja piesa {ref}.')
        self.piese[ref] = dict(ref=ref, capsula=cap['nume'], val=val, x=float(x), y=float(y), rot=rot, spate=False, fix=False)
        return ref

    def sterge(self, ref):
        self.piese.pop(ref, None)
        for n in list(self.nets):
            self.nets[n] = [a for a in self.nets[n] if a[0] != ref]
            if len(self.nets[n]) < 2:
                del self.nets[n]
        self.fara_rute()

    def redenumeste(self, vechi, nou):
        nou = nou.strip()
        if not re.fullmatch(r'[A-Za-z][\w-]*', nou):
            raise Eroare('Numele piesei: litera la inceput, apoi litere, cifre, _ sau -.')
        if nou == vechi:
            return
        if nou in self.piese:
            raise Eroare(f'Exista deja piesa {nou}.')
        self.piese = {(nou if k == vechi else k): v for k, v in self.piese.items()}
        self.piese[nou]['ref'] = nou
        for n in self.nets:
            self.nets[n] = [(nou, a[1]) if a[0] == vechi else a for a in self.nets[n]]

    def fara_rute(self):
        self.trasee, self.vias, self.nerutate = [], [], []

    # ---- legaturi
    def net_al(self, ref, pad):
        for n, v in self.nets.items():
            if (ref, pad) in v:
                return n
        return None

    def leaga(self, a, b):
        """Uneste padurile a si b (ref, pad). Intoarce numele legaturii."""
        a, b = tuple(a), tuple(b)
        if a == b:
            return self.net_al(*a)
        na, nb = self.net_al(*a), self.net_al(*b)
        if na and na == nb:
            return na
        if na and nb:
            auto_a = re.fullmatch(r'N\d+', na)
            pastrat, dus = (nb, na) if auto_a else (na, nb)
            self.nets[pastrat] += self.nets.pop(dus)
            if dus in self.curent:
                self.curent[pastrat] = max(self.curent.pop(dus), self.curent.get(pastrat, 0))
        elif na or nb:
            pastrat = na or nb
            self.nets[pastrat].append(b if na else a)
        else:
            i = 1
            while f'N{i}' in self.nets:
                i += 1
            pastrat = f'N{i}'
            self.nets[pastrat] = [a, b]
        self.fara_rute()
        return pastrat

    def dezleaga(self, ref, pad):
        n = self.net_al(ref, pad)
        if n:
            self.nets[n].remove((ref, pad))
            if len(self.nets[n]) < 2:
                del self.nets[n]
                self.curent.pop(n, None)
            self.fara_rute()

    def text_legaturi(self):
        return '\n'.join(f'{n}: ' + ' '.join(f'{r}.{p}' for r, p in v) for n, v in self.nets.items())

    def din_text(self, txt):
        """GND: U1.1 C1.2 ...   (o legatura pe rand; # = comentariu)"""
        nets, vazut = {}, {}
        for i, l in enumerate(txt.splitlines(), 1):
            l = l.split('#')[0].strip()
            if not l:
                continue
            if ':' not in l:
                raise Eroare(f'Randul {i}: lipseste ":" dupa numele legaturii.')
            n, rest = l.split(':', 1)
            n = n.strip()
            if not n:
                raise Eroare(f'Randul {i}: lipseste numele legaturii.')
            if n in nets:
                raise Eroare(f'Randul {i}: legatura {n} apare de doua ori.')
            lst = []
            for t in re.split(r'[\s,;]+', rest.strip()):
                if not t:
                    continue
                if '.' not in t:
                    raise Eroare(f'Randul {i}: "{t}" trebuie scris piesa.pad, de ex. R1.2')
                r, p = t.rsplit('.', 1)
                if r not in self.piese:
                    raise Eroare(f'Randul {i}: piesa {r} nu exista pe placa.')
                pads = [q for q in self.capsule[self.piese[r]['capsula']]['pads'] if q['n']]
                if p not in {q['n'] for q in pads}:       # pinii placilor se pot scrie si pe nume: A1.D9, A1.GND
                    p = next((q['n'] for q in pads if p.upper() in q.get('e', '').upper().split('/')), p)
                if p not in {q['n'] for q in pads}:
                    raise Eroare(f'Randul {i}: {r} nu are padul {p}.')
                if (r, p) in vazut and vazut[(r, p)] != n:
                    raise Eroare(f'Randul {i}: {t} este deja in legatura {vazut[(r, p)]}.')
                if (r, p) not in vazut:
                    lst.append((r, p))
                vazut[(r, p)] = n
            if len(lst) < 2:
                raise Eroare(f'Randul {i}: legatura {n} are nevoie de cel putin 2 paduri.')
            nets[n] = lst
        self.nets = nets
        self.curent = {k: v for k, v in self.curent.items() if k in nets}
        self.fara_rute()

    # ---- geometrie
    def pe_spate(self, c):
        """La un singur strat, piesele SMD stau pe partea cu cupru."""
        cap = self.capsule[c['capsula']]
        smd = all(p['d'] == 0 for p in cap['pads'])
        return bool(smd and (self.reguli['straturi'] == 1 or c['spate']))

    def paduri(self, refs=None):
        """Lista de paduri in coordonate absolute."""
        idx = {a: n for n, v in self.nets.items() for a in v}
        out = []
        for c in self.piese.values():
            if refs is not None and c['ref'] not in refs:
                continue
            cap = self.capsule[c['capsula']]
            sp = self.pe_spate(c)
            for k, p in enumerate(cap['pads']):
                x, y = transforma(p['x'], p['y'], c, sp)
                w, h = (p['h'], p['w']) if c['rot'] % 180 else (p['w'], p['h'])
                net = idx.get((c['ref'], p['n'])) if p['n'] else None
                out.append(dict(ref=c['ref'], n=p['n'], e=p.get('e', ''), k=k, x=x, y=y, w=w, h=h, f=p['f'], d=p['d'], net=net,
                                straturi='FB' if p['d'] else ('B' if sp else 'F'), poly=forma(x, y, w, h, p['f'])))
        return out

    def contur(self, c, extra=0.0):
        x0, y0, x1, y1 = self.capsule[c['capsula']]['contur']
        sp = self.pe_spate(c)
        a, b = transforma(x0, y0, c, sp), transforma(x1, y1, c, sp)
        return (min(a[0], b[0]) - extra, min(a[1], b[1]) - extra, max(a[0], b[0]) + extra, max(a[1], b[1]) + extra)

    def poli_placa(self):
        b = self.placa
        return box(b['x0'], b['y0'], b['x0'] + b['w'], b['y0'] + b['h'])


_ROT = {0: (1, 0, 0, 1), 90: (0, 1, -1, 0), 180: (-1, 0, 0, -1), 270: (0, -1, 1, 0)}


def roteste(x, y, rot, spate=False):
    if spate:
        x = -x
    a, b, c, d = _ROT[rot % 360]
    return a * x + b * y, c * x + d * y


def transforma(x, y, c, spate=False):
    u, v = roteste(x, y, c['rot'], spate)
    return c['x'] + u, c['y'] + v


def forma(x, y, w, h, f):
    if f == 'drept':
        return box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    if abs(w - h) < 1e-6:
        return Point(x, y).buffer(w / 2, quad_segs=12)
    if w > h:
        return LineString([(x - (w - h) / 2, y), (x + (w - h) / 2, y)]).buffer(h / 2, quad_segs=12)
    return LineString([(x, y - (h - w) / 2), (x, y + (h - w) / 2)]).buffer(w / 2, quad_segs=12)


def arbore(pct):
    """Arbore minim (Prim) intre puncte -> [(i, j)]."""
    n = len(pct)
    if n < 2:
        return []
    P = np.asarray(pct, float)
    d = np.hypot(*(P - P[0]).T)
    din = np.zeros(n, int)
    gata = np.zeros(n, bool)
    gata[0] = True
    out = []
    for _ in range(n - 1):
        k = int(np.argmin(np.where(gata, np.inf, d)))
        out.append((int(din[k]), k))
        gata[k] = True
        e = np.hypot(*(P - P[k]).T)
        m = e < d
        d[m], din[m] = e[m], k
    return out


def fire(pr, paduri=None):
    """Firele elastice (toate legaturile, nerutate)."""
    g = {}
    for p in (paduri or pr.paduri()):
        if p['net']:
            g.setdefault(p['net'], []).append((p['x'], p['y']))
    return [(n, v[i], v[j]) for n, v in g.items() for i, j in arbore(v)]


def curent_admis(lat_mm, um=35.0, dt=20.0):
    """IPC-2221, strat exterior: A."""
    mil2 = (lat_mm / 0.0254) * (um / 25.4)
    return 0.048 * dt ** 0.44 * max(mil2, 0) ** 0.725


def latime_pentru(amp, um=35.0, dt=20.0):
    return (amp / (0.048 * dt ** 0.44)) ** (1 / 0.725) * 0.0254 / (um / 25.4)
