"""Schema electrica: piese, fire, noduri, netlist SPICE, trecerea in cablaj."""
import collections
import copy
import json
import math
import re

from . import biblioteci as B
from . import modele as M
from . import placi
from .simboluri import simbol


class Eroare(Exception):
    pass


_PREF = {'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'µ': 1e-6, 'm': 1e-3, 'k': 1e3, 'K': 1e3, 'M': 1e6, 'G': 1e9, 'R': 1, 'r': 1, 'F': 1, 'H': 1, 'V': 1, 'A': 1, 'W': 1, 'Ω': 1}


def numar(t):
    """4k7, 100n, 2.2uF, 10 kHz, 0R33, 1M, 1Meg -> numar"""
    s = str(t).strip().replace(',', '.').replace(' ', '')
    m = re.fullmatch(r'([+-]?)(\d*\.?\d*)(?:(Meg|MEG|meg)|([pnuµmkKMGRrFHVAWΩ])(\d*))?(?:Hz|hz|F|H|V|A|W|ohm|Ohm|Ω|s)?', s)
    if not m or not (m.group(2) or m.group(5)) or m.group(2) == '.':
        raise Eroare(f'Valoare neinteleasa: "{t}"')
    b, z = m.group(2) or '0', m.group(5) or ''
    if z and '.' in b:
        raise Eroare(f'Valoare neinteleasa: "{t}"')
    v = float(b + ('.' + z if z else ''))
    v *= 1e6 if m.group(3) else _PREF.get(m.group(4), 1) if m.group(4) else 1
    return -v if m.group(1) == '-' else v


def frumos(v, um='', cifre=4):
    if v is None or v != v:
        return '--'
    if v == 0 or abs(v) < 1e-13:
        return f'0 {um}'.strip()
    for k, p in ((1e9, 'G'), (1e6, 'M'), (1e3, 'k'), (1, ''), (1e-3, 'm'), (1e-6, 'u'), (1e-9, 'n'), (1e-12, 'p')):
        if abs(v) >= k * 0.99995 or k == 1e-12:
            return f'{v / k:.{cifre}g} {p}{um}'.strip()


# piese generale: tip -> (simbol lib, nume, prefix, parametri impliciti, capsula, descriere)
GEN = {
    'R': ('Device', 'R', 'R', dict(val='10k', putere='0.25'), 'R-1/4W-P10.16', 'Rezistor'),
    'C': ('Device', 'C', 'C', dict(val='100n'), 'C-CERAMIC-P5', 'Condensator'),
    'CE': ('Device', 'C_Polarized', 'C', dict(val='100u', tensiune='25'), 'ELCO-D8', 'Condensator electrolitic'),
    'L': ('Device', 'L', 'L', dict(val='1m', rs='0.1'), 'BOBINA-D10', 'Bobina'),
    'POT': ('Device', 'R_Potentiometer', 'RV', dict(val='10k', pozitie=50), 'POT-16mm', 'Potentiometru (reglabil in timpul simularii)'),
    'LED': ('Device', 'LED', 'D', dict(val='rosu', imax='0.03'), 'LED-5mm', 'LED: rosu, verde, galben, albastru, alb'),
    'TRAFO': ('Device', 'Transformer_1P_1S', 'T', dict(val='230:12', lp='20', rp='50', rs='0.5'), '', 'Transformator (raport U1:U2)'),
    'GND': ('*', 'GND', '#G', {}, '', 'Masa (0 V)'),
    'ALIM': ('*', 'ALIM', '#P', dict(val='+5V'), '', 'Alimentare ideala fata de masa; acelasi nume = acelasi nod'),
    'ETICHETA': ('*', 'ETICHETA', '#E', dict(val='NOD'), '', 'Eticheta de nod; acelasi nume = acelasi nod'),
    'VDC': ('*', 'VDC', 'V', dict(val='12'), 'CLEMA-2-P5.08', 'Sursa de tensiune continua'),
    'VAC': ('*', 'VAC', 'V', dict(val='12', frecventa='50', faza='0'), 'CLEMA-2-P5.08', 'Sursa alternativa (valoare eficace)'),
    'GEN': ('*', 'GEN', 'G', dict(forma='sinus', val='1', frecventa='1k', offset='0', umplere=50), 'CLEMA-2-P5.08', 'Generator de functii (amplitudine de varf)'),
    'IDC': ('*', 'IDC', 'I', dict(val='10m'), 'CLEMA-2-P5.08', 'Sursa de curent'),
    'COMUTATOR': ('*', 'COMUTATOR', 'S', dict(inchis=False), 'CLEMA-2-P5.08', 'Comutator (dublu clic in simulare)'),
    'BUTON': ('*', 'BUTON', 'S', dict(inchis=False), 'BUTON-6x6', 'Buton cu revenire'),
    'BEC': ('*', 'BEC', 'H', dict(val='12', putere='5'), 'CLEMA-2-P5.08', 'Bec (tensiune / putere nominala)'),
    'SIGURANTA': ('*', 'SIGURANTA', 'F', dict(val='1'), 'SIGURANTA-5x20', 'Siguranta fuzibila'),
    'RELEU': ('*', 'RELEU', 'K', dict(val='12', rezistenta='400'), 'RELEU-SRD', 'Releu cu un contact comutator'),
    'VOLTMETRU': ('*', 'VOLTMETRU', 'PV', dict(mod='CC'), '', 'Voltmetru (10 Mohm)'),
    'AMPERMETRU': ('*', 'AMPERMETRU', 'PA', dict(mod='CC'), '', 'Ampermetru'),
    'WATTMETRU': ('*', 'WATTMETRU', 'PW', {}, '', 'Wattmetru'),
    'OSCILOSCOP': ('*', 'OSCILOSCOP', 'OSC', {}, '', 'Osciloscop cu 4 canale fata de masa'),
}
for _t, _p in placi.PLACI.items():
    GEN[_t] = ('PLACA', _t, 'A', dict(val=_p[0], usb=True, cod=placi.EXEMPLU['avr']), _p[4], _p[0] + ' (cu program)')
FARA_CABLAJ = {'GND', 'ALIM', 'ETICHETA', 'VOLTMETRU', 'AMPERMETRU', 'WATTMETRU', 'OSCILOSCOP'}
LEDURI = {'rosu': (1e-18, 1.92), 'verde': (1e-19, 2.1), 'galben': (5e-19, 2.0), 'albastru': (1e-25, 2.25), 'alb': (1e-25, 2.3)}


def info(lib, nume):
    return B.db().execute('select * from simb where lib=? and nume=?', (lib, nume)).fetchone()


def model_piesa(lib, nume):
    return B.db().execute('select * from piesa where lib=? and nume=?', (lib, nume)).fetchone()


class Schema:
    def __init__(self):
        self.titlu = 'Schema noua'
        self.piese = {}      # ref -> dict(ref, tip, lib, nume, x, y, rot, og, p={...}, capsula)
        self.fire = []       # [[(x,y), ...], ...]
        self.pas = ''        # pas de simulare impus ('' = automat)

    def dict(self):
        return dict(format='schema-1', titlu=self.titlu, piese=list(self.piese.values()), fire=self.fire, pas=self.pas)

    def json(self):
        return json.dumps(self.dict(), ensure_ascii=False)

    @classmethod
    def din_dict(cls, d):
        if d.get('format') != 'schema-1':
            raise Eroare('Fisierul nu contine o schema.')
        s = cls()
        s.titlu, s.pas = d['titlu'], d.get('pas', '')
        s.piese = {c['ref']: c for c in d['piese']}
        s.fire = [[tuple(a) for a in f] for f in d['fire']]
        return s

    # ---- editare
    def ref_nou(self, pre):
        i = 1
        while f'{pre}{i}' in self.piese:
            i += 1
        return f'{pre}{i}'

    def adauga(self, tip, x, y, rot=0, ref=None, lib=None, nume=None, og=False, capsula=None, **p):
        if tip == 'IC':
            r = info(lib, nume)
            if r is None:
                raise Eroare(f'Piesa {nume} nu exista in biblioteca.')
            pre, par = re.sub(r'[^A-Za-z#]', '', r['prefix']) or 'U', dict(val=nume)
            caps = capsula_implicita(r) if capsula is None else capsula
        else:
            lib, nume, pre, par, caps, _ = GEN[tip]
            caps = caps if capsula is None else capsula
        ref = ref or self.ref_nou(pre)
        if ref in self.piese:
            raise Eroare(f'Exista deja piesa {ref}.')
        self.piese[ref] = dict(ref=ref, tip=tip, lib=lib, nume=nume, x=x, y=y, rot=rot, og=og, p={**par, **p}, capsula=caps)
        return ref

    def redenumeste(self, vechi, nou):
        nou = nou.strip()
        if nou == vechi:
            return
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', nou):
            raise Eroare('Numele piesei: o litera, apoi litere, cifre sau _.')
        if nou in self.piese:
            raise Eroare(f'Exista deja piesa {nou}.')
        self.piese = {(nou if k == vechi else k): v for k, v in self.piese.items()}
        self.piese[nou]['ref'] = nou

    # ---- geometrie
    def punct(self, c, x, y):
        if c['og']:
            x = -x
        a, b, d, e = {0: (1, 0, 0, 1), 90: (0, 1, -1, 0), 180: (-1, 0, 0, -1), 270: (0, -1, 1, 0)}[c['rot'] % 360]
        return round(c['x'] + a * x + b * y, 3), round(c['y'] + d * x + e * y, 3)

    def pini(self, c):
        return [(p, self.punct(c, p['x'], p['y'])) for p in simbol(c['lib'], c['nume'])['pini']]

    def noduri(self):
        """-> (nod al fiecarui pin {(ref, idx): nume}, nod al fiecarui fir [nume], puncte de jonctiune)"""
        t = []

        def nou():
            t.append(len(t))
            return len(t) - 1

        def f(i):
            while t[i] != i:
                t[i] = t[t[i]]
                i = t[i]
            return i

        def leaga(a, b):
            t[f(a)] = f(b)
        fir = [nou() for _ in self.fire]
        pct, cap = {}, {}
        pin = {}
        for c in self.piese.values():
            for k, (p, xy) in enumerate(self.pini(c)):
                i = pin[(c['ref'], k)] = nou()
                if xy in pct:
                    leaga(i, pct[xy])
                pct.setdefault(xy, i)
                cap[xy] = cap.get(xy, 0) + 1
        seg = [(a, b, k) for k, l in enumerate(self.fire) for a, b in zip(l, l[1:])]
        for k, l in enumerate(self.fire):
            for xy in (l[0], l[-1]):
                cap[xy] = cap.get(xy, 0) + 1
                if xy in pct:
                    leaga(fir[k], pct[xy])
                pct.setdefault(xy, fir[k])
        jon = set()
        for xy, i in pct.items():
            for a, b, k in seg:
                if min(a[0], b[0]) - 1e-3 <= xy[0] <= max(a[0], b[0]) + 1e-3 and min(a[1], b[1]) - 1e-3 <= xy[1] <= max(a[1], b[1]) + 1e-3 and \
                        abs((b[0] - a[0]) * (xy[1] - a[1]) - (b[1] - a[1]) * (xy[0] - a[0])) < 1e-3:
                    leaga(fir[k], i)
                    if xy not in (self.fire[k][0], self.fire[k][-1]) and not (len(self.fire[k]) > 2 and xy in self.fire[k] and cap[xy] < 1):
                        jon.add(xy)
        jon |= {xy for xy, n in cap.items() if n > 2}
        # nume: masa, etichete
        nume, dupa = {}, {}
        for c in self.piese.values():
            if c['tip'] in ('ALIM', 'ETICHETA'):
                v = c['p']['val'].strip()
                g = pin[(c['ref'], 0)]
                if v.upper() in ('GND', '0'):
                    v = '0'
                if v in dupa:
                    leaga(g, dupa[v])
                dupa.setdefault(v, g)
        masa = [pin[(c['ref'], 0)] for c in self.piese.values() if c['tip'] == 'GND']
        if '0' in dupa:
            masa.append(dupa['0'])
        for a in masa[1:]:
            leaga(a, masa[0])
        if masa:
            nume[f(masa[0])] = '0'
        for v, i in dupa.items():
            nume.setdefault(f(i), v)
        k = 1
        folosite = set(nume.values())
        for i in list(pin.values()) + fir:
            if f(i) not in nume:
                while f'N{k}' in folosite:
                    k += 1
                nume[f(i)] = f'N{k}'
                k += 1
        return {a: nume[f(i)] for a, i in pin.items()}, [nume[f(i)] for i in fir], sorted(jon)

    # ---- netlist
    def netlist(self, viu=False):
        """-> dict(linii, ext, nod{(ref,k)}, nespice[], avert[], salveaza)"""
        pin, _, _ = self.noduri()
        if '0' not in pin.values():
            raise Eroare('Schema are nevoie de simbolul GND (masa, 0 V).')
        gr = {}
        for n in pin.values():
            gr[n] = gr.get(n, 0) + 1
        nn = {}

        def s(n):
            """nume de nod acceptat de SPICE"""
            if n == '0':
                return '0'
            if n not in nn:
                q = re.sub(r'[^a-z0-9_]', lambda m: {'+': 'p', '-': 'm'}.get(m.group(), '_'), n.lower())
                while 'n_' + q in nn.values():
                    q += 'x'
                nn[n] = 'n_' + q
            return nn[n]
        L, mod, ext, av, fara, alim, sal, prog = [], {}, {}, [], [], {}, [], []
        for c in self.piese.values():
            sim, t, r, p = simbol(c['lib'], c['nume']), c['tip'], c['ref'], c['p']
            n = [s(pin[(r, k)]) for k in range(len(sim['pini']))]
            if t in ('GND', 'ETICHETA', 'OSCILOSCOP'):
                continue
            if t not in ('ALIM',) and all(gr[pin[(r, k)]] == 1 for k in range(len(n))):
                av.append(f'{r} nu este legat la nimic')
                continue
            try:
                if t == 'IC':
                    if not self._ic(c, sim, n, L, mod, av, gr, pin):
                        fara.append(r)
                elif t in placi.PLACI:
                    fol = [gr[pin[(r, k)]] > 1 for k in range(len(n))]
                    a, b, e, i = placi.circuit(r, t, n, fol, p['usb'], viu, 'INPUT_PULL' in p['cod'] or 'OUTPUT' not in p['cod'])
                    L += a
                    mod['placa_' + r] = b
                    ext.update(e)
                    if not i['are_gnd']:
                        av.append(f'{r}: niciun pin GND nu este legat la masa')
                    if viu:
                        from .arduino import EroareCod, traduce
                        try:
                            prog.append({**i, 'cod': traduce(p['cod'], i['fam'])})
                        except EroareCod as x:
                            raise Eroare(f'programul are o greseala. {x}') from None
                    else:
                        av.append(f'{r}: programul ruleaza doar in simularea interactiva; aici pinii sunt intrari')
                else:
                    self._gen(t, r, p, n, L, mod, ext, alim, sal, viu)
            except Eroare as e:
                raise Eroare(f'{r}: {e}') from None
        nod = {k: s(v) for k, v in pin.items()}
        lin = ['schema'] + [l for x in mod.values() for l in x.split('\n')] + L
        lin += ['.options rshunt=1e11 method=gear reltol=2e-3' + (' chgtol=5e-10' if viu and prog else ''), '.end']      # placi: sub ~1 pC nu se fac pasi in plus
        # fara surse variabile sau circuite digitale, pasul poate creste liber intre evenimentele programului
        salt = not any(c['tip'] in ('GEN', 'VAC') or (c['tip'] == 'IC' and (model_piesa(c['lib'], c['nume']) or {'clasa': ''})['clasa'] in ('t555', 'secv', 'logic', 'opto')) for c in self.piese.values())
        return dict(linii=lin, ext=ext, nod=nod, fara=fara, avert=av, curenti=sal, placi=prog, salt=salt, nume={b: a for a, b in nn.items()} | {'0': 'GND'})

    def _gen(self, t, r, p, n, L, mod, ext, alim, sal, viu):
        def v(k):
            return numar(p[k])

        def control(val):
            nume = f'v{r}_ctl'.lower()
            ext[nume] = val
            L.append(f'V{r}_ctl c_{r} 0 ' + ('DC 0 external' if viu else f'DC {val:g}'))
            return f'c_{r}'

        def poz(k):
            x = v(k)
            if x <= 0:
                raise Eroare('valoarea trebuie sa fie pozitiva')
            return x
        if t == 'R':
            L.append(f'R{r} {n[0]} {n[1]} {poz("val"):g}')
        elif t in ('C', 'CE'):
            L.append(f'C{r} {n[0]} {n[1]} {poz("val"):g}')
        elif t == 'L':
            L += [f'L{r} {n[0]} x_{r} {poz("val"):g}', f'R{r} x_{r} {n[1]} {max(v("rs"), 1e-3):g}']
        elif t == 'POT':
            c, R = control(float(p['pozitie']) / 100), poz('val')          # pini 1, 2 = cursor, 3
            i = {q['n']: a for q, a in zip(simbol(*GEN['POT'][:2])['pini'], n)}
            L += [f"R{r}a {i['1']} {i['2']} R='{R:g}*(0.0005+0.999*V({c}))'", f"R{r}b {i['2']} {i['3']} R='{R:g}*(0.9995-0.999*V({c}))'"]
        elif t == 'LED':
            if p['val'] not in LEDURI:
                raise Eroare('culoarea trebuie sa fie una din: ' + ', '.join(LEDURI))
            a, b = LEDURI[p['val']]
            mod['led_' + p['val']] = f'.model LED_{p["val"]} D(IS={a:g} N={b:g} RS=3 CJO=30p BV=6 IBV=10u)'
            i = {q['nume']: a for q, a in zip(simbol(*GEN['LED'][:2])['pini'], n)}
            L += [f'V{r}_i {i["A"]} x_{r} 0', f'D{r} x_{r} {i["K"]} LED_{p["val"]}']
            sal.append(r)
        elif t == 'TRAFO':
            m = re.fullmatch(r'\s*([\d.,]+)\s*:\s*([\d.,]+)\s*', p['val'])
            if not m or numar(m.group(1)) <= 0 or numar(m.group(2)) <= 0:
                raise Eroare('raportul se scrie U1:U2, de ex. 230:12')
            k, lp = numar(m.group(2)) / numar(m.group(1)), poz('lp')
            i = {q['nume']: a for q, a in zip(simbol(*GEN['TRAFO'][:2])['pini'], n)}
            q = [i.get(a) for a in ('AA', 'AB', 'SA', 'SB')]
            if None in q:
                q = n[:4]
            L += [f'R{r}p {q[0]} p_{r} {max(v("rp"), 1e-3):g}', f'L{r}p p_{r} {q[1]} {lp:g}', f'R{r}s {q[2]} s_{r} {max(v("rs"), 1e-3):g}',
                  f'L{r}s s_{r} {q[3]} {lp * k * k:g}', f'K{r} L{r}p L{r}s 0.9995']
        elif t == 'ALIM':
            m = re.search(r'[+-]?\d+(?:[.,]\d+)?(?:V\d+)?', p['val'])
            u = p['val'].strip()
            if u in alim or u.upper() in ('GND', '0'):
                return
            if not m:
                raise Eroare(f'din numele "{u}" nu reiese tensiunea; scrie de ex. +5V, +3.3V, -12V')
            alim[u] = 1
            L.append(f'V{re.sub("[^A-Za-z0-9]", "_", r)} {n[0]} 0 DC {float(m.group().replace(",", ".").replace("V", ".")):g}')
        elif t == 'VDC':
            L.append(f'V{r} {n[0]} {n[1]} DC {v("val"):g}')
        elif t == 'VAC':
            f = poz('frecventa')
            L.append(f'V{r} {n[0]} {n[1]} DC 0 AC {v("val") * 2 ** .5:g} SIN(0 {v("val") * 2 ** .5:g} {f:g} 0 0 {v("faza"):g})')
        elif t == 'GEN':
            f, a, o, d = poz('frecventa'), v('val'), v('offset'), min(max(float(p['umplere']), 1), 99) / 100
            T = 1 / f
            w = {'sinus': f'SIN({o:g} {a:g} {f:g})',
                 'dreptunghi': f'PULSE({o - a:g} {o + a:g} 0 {T / 500:g} {T / 500:g} {T * d - T / 500:g} {T:g})',
                 'triunghi': f'PULSE({o - a:g} {o + a:g} 0 {T * d:g} {T * (1 - d):g} {T * 1e-6:g} {T * 1.000001:g})'}.get(p['forma'])
            if not w:
                raise Eroare('forma: sinus, dreptunghi sau triunghi')
            L.append(f'V{r} {n[0]} {n[1]} DC {o:g} AC 1 {w}')
        elif t == 'IDC':
            L.append(f'I{r} {n[1]} {n[0]} DC {v("val"):g}')
        elif t in ('COMUTATOR', 'BUTON'):
            c = control(1.0 if p['inchis'] else 0.0)
            mod['sw'] = '.model SWM SW(VT=0.5 VH=0.1 RON=0.02 ROFF=1e9)'
            L.append(f'S{r} {n[0]} {n[1]} {c} 0 SWM')
        elif t == 'BEC':
            L += [f'V{r}_i {n[0]} x_{r} 0', f'R{r} x_{r} {n[1]} {poz("val") ** 2 / poz("putere"):g}']
            sal.append(r)
        elif t == 'SIGURANTA':
            c = control(1.0)                                 # se arde: interfata comanda 0
            mod['sf'] = '.model SWF SW(VT=0.5 VH=0.1 RON=0.001 ROFF=1e9)'
            L += [f'V{r}_i {n[0]} x_{r} 0', f'R{r} x_{r} y_{r} {0.1 / poz("val"):g}', f'S{r} y_{r} {n[1]} {c} 0 SWF']
            sal.append(r)
        elif t == 'RELEU':
            u, R = poz('val'), poz('rezistenta')
            i = {q['nume']: a for q, a in zip(simbol('*', 'RELEU')['pini'], n)}
            mod[f'rel{r}'] = f'.model RNO{r} SW(VT=0.45 VH=0.25 RON=0.05 ROFF=1e9)\n.model RNC{r} SW(VT=-0.3 VH=0.2 RON=0.05 ROFF=1e9)'
            # actioneaza la 70 % din tensiunea nominala, elibereaza la 20 %, inertie 4 ms
            L += [f'R{r} {i["B1"]} x_{r} {R:g}', f'L{r} x_{r} {i["B2"]} {R * 1e-3:g}',
                  f'B{r} e_{r} 0 V = abs(V({i["B1"]},x_{r}))/{u:g}', f'R{r}m e_{r} m_{r} 1k', f'C{r}m m_{r} 0 4u',
                  f'S{r}o {i["COM"]} {i["NO"]} m_{r} 0 RNO{r}', f'S{r}c {i["COM"]} {i["NC"]} 0 m_{r} RNC{r}']
        elif t == 'VOLTMETRU':
            L.append(f'R{r} {n[0]} {n[1]} 10Meg')
        elif t == 'AMPERMETRU':
            L.append(f'V{r}_i {n[0]} {n[1]} 0')
            sal.append(r)
        elif t == 'WATTMETRU':
            L += [f'V{r}_i {n[0]} {n[1]} 0', f'R{r} {n[2]} {n[3]} 10Meg']
            sal.append(r)

    def _ic(self, c, sim, n, L, mod, av, gr, pin):
        q = model_piesa(c['lib'], c['nume'])
        if q is None:
            return False
        r, cl = c['ref'], q['clasa']
        P = sim['pini']
        nr = {}
        for k, a in enumerate(P):
            if a['n'] not in nr or gr[pin[(r, k)]] > gr[pin[(r, nr[a['n']])]]:
                nr[a['n']] = k

        def rol(*nume):
            i = [k for k, a in enumerate(P) if re.sub(r'[~{}]', '', a['nume']).upper() in nume]
            if not i:
                raise Eroare(f'simbolul nu are pinul {nume[0]}')
            return n[max(i, key=lambda k: gr[pin[(r, k)]])]
        ord_ = q['ordine'].split(',')
        if cl in ('logic', 'secv', 'punte', 't555', 'opto') and not q['model'].isdigit():
            def pune(m):
                mod[m] = M.text_propriu(m)
                return m
            if cl == 'punte':
                alt = [n[k] for k, a in enumerate(P) if a['nume'] not in ('+', '-')]
                L.append(f'X{r} {rol("+")} {rol("-")} {alt[0]} {alt[1]} {pune("PUNTE")}')
            elif cl == 't555':
                L.append(f'X{r} {" ".join(n[nr[str(k)]] for k in range(1, 9))} {pune("T555")}')
            elif cl == 'opto':
                i = dict(A='1', K='2', C='4', E='3') if len(nr) == 4 else dict(A='1', K='2', C='5', E='4', B='6')
                L.append(f'X{r} {" ".join(n[nr[i[k]]] if k in i else f"b_{r}" for k in "AKCEB")} {pune(q["model"])}')
            elif cl == 'secv':
                for u, g in enumerate(q['ordine'].split('|')):
                    k = g.split()
                    if any(gr[pin[(r, nr[a])]] > 1 for a in k[:-2]):
                        L.append(f'X{r}_{u} {" ".join(n[nr[a]] for a in k)} {pune(q["model"])}')
                self._alim(r, [nr[a] for a in q['ordine'].split('|')[0].split()[-2:]], P, gr, pin, av)
            else:
                f, h = q['model'].split('|')
                vcc = [k for k, a in enumerate(P) if a['nume'].upper() in ('VCC', 'VDD')]
                gnd = [k for k, a in enumerate(P) if a['nume'].upper() in ('GND', 'VSS')]
                if not vcc or not gnd:
                    return False
                self._alim(r, [vcc[0], gnd[0]], P, gr, pin, av)
                for u in sorted({a['u'] for a in P}):
                    inn = [k for k, a in enumerate(P) if a['u'] == u and a['tip'] == 'input']
                    out = [k for k, a in enumerate(P) if a['u'] == u and a['tip'] in ('output', 'open_collector', 'tri_state')]
                    if not inn or len(out) != 1 or (f in ('NOT', 'BUF') and len(inn) != 1):
                        if inn or out:
                            return False
                        continue
                    if any(gr[pin[(r, k)]] > 1 for k in inn + out):
                        for k in inn:
                            if gr[pin[(r, k)]] == 1:
                                av.append(f'{r}: intrarea {P[k]["n"]} este in aer')
                        L.append(f'X{r}_{u} {" ".join(n[k] for k in inn)} {n[out[0]]} {n[vcc[0]]} {n[gnd[0]]} {pune(f"G{f}{len(inn)}{h}")}')
            return True
        m = B.db().execute('select id,tip from model where id=?', (int(q['model']),)).fetchone()
        mod[f'M{m["id"]}'] = M.text_model(m['id'])
        if cl in ('ao', 'comp'):
            pu = [k for k, a in enumerate(P) if a['nume'] in ('V+', 'VCC', 'VDD', 'VS+', 'VCC+', 'Vs+')]
            nu = [k for k, a in enumerate(P) if a['nume'] in ('V-', 'VEE', 'VSS', 'VS-', 'VCC-', 'Vs-')] or [k for k, a in enumerate(P) if a['nume'] == 'GND']
            if not pu or not nu:
                raise Eroare('simbolul nu are pinii de alimentare')
            self._alim(r, [pu[0], nu[0]], P, gr, pin, av)
            em = [k for k, a in enumerate(P) if a['nume'] == 'GND']
            for u in sorted({a['u'] for a in P}):
                a = {q_['nume']: k for k, q_ in enumerate(P) if q_['u'] == u and q_['nume'] in ('+', '-')}
                o = [k for k, q_ in enumerate(P) if q_['u'] == u and q_['tip'] in ('output', 'open_collector', 'open_emitter')]
                if len(a) < 2 or not o:
                    continue
                if gr[pin[(r, a['+'])]] == 1 and gr[pin[(r, a['-'])]] == 1 and gr[pin[(r, o[0])]] == 1:
                    continue
                h = {'+': n[a['+']], '-': n[a['-']], 'P': n[pu[0]], 'N': n[nu[0]], 'O': n[o[0]], 'E': n[(em or nu)[0]]}
                L.append(M.instanta(f'{r}_{u}', m, [h[k] for k in ord_]))
            return True
        if cl == 't555':
            h = {str(k): n[nr[str(k)]] for k in range(1, 9)}
        elif cl == 'opto':
            i = dict(A='1', K='2', C='4', E='3') if len(nr) == 4 else dict(A='1', K='2', C='5', E='4', B='6')
            h = {k: n[nr[i[k]]] if k in i else f'b_{r}' for k in ord_}
        else:
            alias = {'stab': dict(I=('VI', 'IN', 'VIN', 'INPUT', 'I'), G=('GND', 'ADJ', 'ADJ/GND', 'GND/ADJ', 'COM'), O=('VO', 'OUT', 'VOUT', 'OUTPUT', 'O')),
                     'ref': dict(R=('REF',), A=('A',), K=('K',)), 'tir': dict(A=('A', 'A2'), G=('G',), K=('K', 'A1'))}.get(cl, {})
            if cl == 'igbt':
                alias = dict(D=('C',), G=('G',), S=('E',))
            h = {k: rol(*alias.get(k, (k,))) for k in ord_}
        for k, a in enumerate(P):
            if cl == 't555' and a['n'] in ('1', '8') and gr[pin[(r, k)]] == 1:
                av.append(f'{r}: pinul de alimentare {a["n"]} nu este legat')
        L.append(M.instanta(r, m, [h[k] for k in ord_]))
        return True

    @staticmethod
    def _alim(r, idx, P, gr, pin, av):
        for k in idx:
            if gr[pin[(r, k)]] == 1:
                av.append(f'{r}: pinul de alimentare {P[k]["n"]} ({P[k]["nume"]}) nu este legat')

    def pas_auto(self):
        """pasul de calcul dupa cea mai mare frecventa din schema"""
        if str(self.pas).strip():
            return numar(self.pas)
        f = 50.0
        for c in self.piese.values():
            if c['tip'] in ('GEN', 'VAC'):
                f = max(f, numar(c['p']['frecventa']))
        cl = {(model_piesa(c['lib'], c['nume']) or {'clasa': ''})['clasa'] for c in self.piese.values() if c['tip'] == 'IC'}
        t555 = cl & {'t555', 'secv', 'logic', 'ao', 'comp'}
        if any(c['tip'] in placi.PLACI for c in self.piese.values()):       # muchiile programului au pasii lor
            return min(1 / f / 200 if f > 50 or any(c['tip'] == 'VAC' for c in self.piese.values()) else 1e-3, 2e-5 if cl & {'t555', 'ao', 'comp'} else 1e-4 if t555 else 1e-3)
        return min(1 / f / 200, 2e-5 if t555 else 5e-5)

    # ---- cablaj
    def spre_cablaj(self, vechi=None):
        """-> Proiect de cablaj; pastreaza asezarea pieselor care existau deja in `vechi`"""
        from cablaj.model import Proiect
        from cablaj.capsule import CATALOG
        pr = Proiect()
        pr.titlu = self.titlu
        if vechi:
            pr.reguli, pr.placa = dict(vechi.reguli), dict(vechi.placa)
        pin, _, _ = self.noduri()
        nets, av = {}, []
        alim = []
        nr = collections.Counter(list(pin.values()) + self.noduri()[1])
        legat = {a for a, n in pin.items() if nr[n] > 1}
        for c in self.piese.values():
            P = simbol(c['lib'], c['nume'])['pini']
            if c['tip'] == 'ALIM' and c['p']['val'] not in alim:
                alim.append(c['p']['val'])
            if c['tip'] in FARA_CABLAJ:
                continue
            if not c['capsula']:
                av.append(f'{c["ref"]} nu are capsula aleasa')
                continue
            cap = CATALOG.get(c['capsula']) or capsula_kicad(c['capsula'])
            if cap is None:
                av.append(f'{c["ref"]}: capsula {c["capsula"]} nu exista')
                continue
            if c['tip'] in placi.PLACI:
                cap = placi.numeste(copy.deepcopy(cap), c['tip'])
            v = vechi.piese.get(c['ref']) if vechi else None
            pr.adauga(cap, c['ref'], str(c['p'].get('val', '')))
            if v and v['capsula'] == cap['nume']:
                pr.piese[c['ref']].update({k: v[k] for k in ('x', 'y', 'rot', 'spate', 'fix')})
            pads = {q['n'] for q in cap['pads']}
            for k, p in enumerate(P):
                for num in _numere(p['n']):
                    if num[0] == 'P' and c['tip'] in placi.IN_PLUS:
                        if (c['ref'], k) in legat:
                            av.append(f'{c["ref"]}: {p["nume"]} nu este pe randurile de margine; leaga-l cu un fir')
                    elif num in pads:
                        nets.setdefault(pin[(c['ref'], k)], set()).add((c['ref'], num))
                    else:
                        av.append(f'{c["ref"]}: capsula {cap["nume"]} nu are padul {num}')
        if alim:                                         # alimentarile ideale intra pe placa printr-o clema
            ref = pr.ref_nou('J')
            pr.adauga(CATALOG[f'CLEMA-{min(len(alim) + 1, 8)}-P5.08'], ref, 'alimentare')
            nets.setdefault('0', set()).add((ref, '1'))
            for k, v in enumerate(alim[:7]):
                nets.setdefault(v, set()).add((ref, str(k + 2)))
            av.append(f'am adaugat clema {ref} pentru: GND, ' + ', '.join(alim[:7]))
        pr.nets = {('GND' if k == '0' else k): sorted(v) for k, v in nets.items() if len(v) > 1}
        # piesele noi: in randuri, langa placa
        noi = [c for c in pr.piese.values() if not (vechi and c['ref'] in vechi.piese)]
        x, y, h = 0.0, 0.0, 0.0
        for c in noi:
            a = pr.capsule[c['capsula']]['contur']
            if x + a[2] - a[0] > 110:
                x, y, h = 0.0, y + h + 2, 0.0
            c['x'], c['y'] = round((x - a[0]) / 1.27) * 1.27, round((y - a[1]) / 1.27) * 1.27
            x, h = x + a[2] - a[0] + 2, max(h, a[3] - a[1])
        return pr, av


def _numere(n):
    """pini suprapusi in KiCad 10: [1,2,5-7]"""
    if not n.startswith('['):
        return [n]
    out = []
    for a in n.strip('[]').split(','):
        m = re.fullmatch(r'\s*(\D*)(\d+)-\D*(\d+)\s*', a)
        out += [f'{m.group(1)}{i}' for i in range(int(m.group(2)), int(m.group(3)) + 1)] if m else [a.strip()]
    return out


# ------------------------------------------------------------------ capsule
_PREFERATE = [(r'TO-92', 'TO-92'), (r'TO-220-3_Vertical', 'TO-220-3'), (r'TO-247-3_Vertical', 'TO-247-3'), (r'TO-126', 'TO-126'), (r'TO-3P?B?-3_Vertical', 'TO-3P-3'),
              (r'D_DO-35', 'DO-35'), (r'D_DO-41', 'DO-41'), (r'D_DO-201', 'DO-201'), (r'DIP-(8|14|16|18|20)_W7', r'DIP-\1'), (r'DIP-(24|28)_W7', r'DIP-\1-ingust'),
              (r'DIP-(24|28|40)_W15', r'DIP-\1-lat'), (r'DIP-(4|6)_W7', r'DIP-\1'), (r'SOT-23(?:-3)?$', 'SOT-23'), (r'SOT-223', 'SOT-223'),
              (r'SOIC-(8|14|16)_3\.9', r'SOIC-\1'), (r'SOIC-(16|18|20|24|28)W?_7\.5', r'SOIC-\1-lat'), (r'TO-252', 'DPAK'), (r'TO-263', 'D2PAK'), (r'Diode_Bridge_Round_D9', 'PUNTE-WOM')]


def _preferata(nume):
    for a, b in _PREFERATE:
        m = re.search(a, nume)
        if m:
            return m.expand(b)
    return None


def capsula_implicita(r):
    """capsula de la autorii simbolului; pentru cablaj cu trasee groase se prefera varianta cu pas mare din catalogul propriu"""
    if r['capsula']:
        return _preferata(r['capsula'].split(':')[-1]) or r['capsula']
    f = r['filtre'] or ''
    np_ = len({a.split('=')[0] for a in r['pini'].split('|')})
    if 'DIP' in f and np_ in (4, 6, 8, 14, 16, 18, 20):
        return f'DIP-{np_}'
    for a in f.split():
        p = _preferata(a.replace('*', '-'))
        if p:
            return p
    v = capsule_potrivite(r, 1)
    return v[0] if v else ''


def capsule_potrivite(r, maxim=300):
    """capsulele KiCad care corespund filtrelor simbolului"""
    out = []
    for f in (r['filtre'] or '').split():
        a = f
        lib, _, n = a.rpartition(':')
        q = B.db().execute('select lib,nume from caps where nume glob ? ' + ('and lib glob ? ' if lib else '') + 'order by length(nume), nume limit ?',
                           (n, lib, maxim) if lib else (n, maxim))
        out += [f'{x["lib"]}:{x["nume"]}' for x in q]
    return list(dict.fromkeys(out))[:maxim]


def capsula_kicad(nume):
    import zipfile
    from cablaj.capsule import din_kicad
    lib, _, n = nume.rpartition(':')
    q = B.db().execute('select cale from caps where nume=?' + (' and lib=?' if lib else ''), (n, lib) if lib else (n,)).fetchone()
    if q is None:
        return None
    return din_kicad(zipfile.ZipFile(B.Z_CAPS).read(q['cale']).decode('utf-8', 'replace'))
