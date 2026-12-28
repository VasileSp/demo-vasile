"""Alegerea si testarea electrica a modelelor pentru piesele reale.

Pentru fiecare simbol KiCad se cauta modelele cu acelasi nume, se incearca
ordinea terminalelor si se pastreaza numai ce trece testul in ngspice.
Rezultatul: tabelul piesa(lib, nume, clasa, model, ordine, test).
"""
import functools
import itertools
import re
import sqlite3
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor

from . import biblioteci as B
from .biblioteci import cheie


@functools.lru_cache(4096)
def text_model(mid, nume_nou=None):
    """Textul unui model, cu tot ce foloseste din acelasi fisier, sub nume unic M<id>."""
    d = B.db()
    r = d.execute('select * from model where id=?', (mid,)).fetchone()
    t = zlib.decompress(r['text']).decode('utf-8')
    nou = nume_nou or f'M{mid}'
    if r['tip'] != 'SUBCKT':
        return re.sub(r'(?i)^(\s*\.model\s+)\S+', lambda m: m.group(1) + nou, t, count=1)
    dep, vaz, coada = [], {r['nume'].upper()}, [t]
    while coada and len(dep) < 60:
        x = coada.pop()
        definit = {a.upper() for a in re.findall(r'(?im)^\s*\.(?:model|subckt)\s+(\S+)', x)}
        cuv = {a.upper() for a in re.findall(r'[A-Za-z0-9_\-+.$/]+', re.sub(r'(?m)^\s*\*.*$', '', x))} - definit - vaz
        cuv = [a for a in cuv if not re.fullmatch(r'[\d.+\-]+([EMKUNPFGT]\w*)?', a) or re.search(r'[A-Z]', a[1:])]
        for i in range(0, len(cuv), 400):
            g = cuv[i:i + 400]
            for q in d.execute(f"select nume, text from model where fisier=? and upper(nume) in ({','.join('?' * len(g))})", (r['fisier'], *g)):
                if q['nume'].upper() not in vaz:
                    vaz.add(q['nume'].upper())
                    y = zlib.decompress(q['text']).decode('utf-8')
                    dep.append(y)
                    coada.append(y)
    lin = [re.sub(r'\[(\w+)\]', r'\1', l) if l[:1] in 'Qq' else l for l in t.split('\n')]
    lin[0] = re.sub(r'(?i)^(\s*\.subckt\s+)\S+', lambda m: m.group(1) + nou, lin[0], count=1)
    while lin and not lin[-1].strip().lower().startswith('.ends'):
        lin.pop()
    return '\n'.join(lin[:-1] + dep + ['.ends ' + nou])


def instanta(ref, r, noduri):
    """linia SPICE pentru un model gasit in biblioteca; noduri in ordinea modelului"""
    lit = {'D': 'D', 'NPN': 'Q', 'PNP': 'Q', 'NMOS': 'M', 'PMOS': 'M', 'VDMOS': 'M', 'NJF': 'J', 'PJF': 'J', 'SUBCKT': 'X'}[r['tip']]
    n = list(noduri)
    if r['tip'] in ('NMOS', 'PMOS'):
        n.append(n[2])                                  # substratul la sursa
    return f'{lit}{ref} {" ".join(n)} M{r["id"]}'


# ----------------------------------------------------------------- modele proprii
PROPRII = {
    'PUNTE': '''.subckt PUNTE plus minus a b
D1 a plus DP
D2 b plus DP
D3 minus a DP
D4 minus b DP
.model DP D(IS=7e-9 RS=0.04 N=1.8 BV=1000 IBV=5u CJO=20p TT=4u)
.ends''',
    'T555': '''.subckt T555 gnd trig out rst ctrl thr dis vcc
R1 vcc ctrl 5k
R2 ctrl x 5k
R3 x gnd 5k
Rt trig gnd 100Meg
Rh thr gnd 100Meg
Rr rst vcc 200k
Bs s 0 V = V(rst,gnd) < 0.7 ? 0 : (V(trig,gnd) < V(x,gnd) ? 1 : (V(thr,gnd) > V(ctrl,gnd) ? 0 : (V(q) > 0.5 ? 1 : 0)))
Rq s q 1k
Cq q 0 50p IC=0
Bo o gnd V = V(q) > 0.5 ? max(V(vcc,gnd)-1.4, 0) : 0.1
Ro o out 8
Sd dis d2 0 q SD
Rd d2 gnd 1
Iq vcc gnd 3m
.model SD SW(VT=-0.5 VH=0.1 RON=10 ROFF=100Meg)
.ends''',
}


def poarta(fel, n, vt=0.5, hist=0.0):
    """poarta logica CMOS: prag la VCC*vt, iesire 40 ohm, intarziere ~10 ns"""
    nume = f'G{fel}{n}' + ('S' if hist else '')
    inn = [f'i{k}' for k in range(n)]
    L = [f'.subckt {nume} {" ".join(inn)} y vcc gnd']
    for a in inn:
        L += [f'R{a} {a} gnd 100Meg', f'C{a} {a} gnd 5p']
        if hist:
            L += [f'B{a} l{a} 0 V = V({a},gnd) > V(vcc,gnd)*(V(m{a}) > 0.5 ? {vt - hist:g} : {vt + hist:g}) ? 1 : 0',
                  f'R{a}m l{a} m{a} 1k', f'C{a}m m{a} 0 5p IC=0']
        else:
            L += [f'B{a} m{a} 0 V = 1/(1+exp(-40*(V({a},gnd)/max(V(vcc,gnd),0.5) - {vt:g})))']
    m = [f'V(m{a})' for a in inn]
    if fel in ('AND', 'NAND'):
        e = '*'.join(m)
    elif fel in ('OR', 'NOR'):
        e = '1-' + '*'.join(f'(1-{a})' for a in m)
    elif fel in ('XOR', 'XNOR'):
        e = m[0]
        for a in m[1:]:
            e = f'({e}+{a}-2*({e})*{a})'
    else:
        e = m[0]
    if fel in ('NAND', 'NOR', 'XNOR', 'NOT'):
        e = f'1-({e})'
    L += [f'Bx x 0 V = {e}', 'Rx x z 1k', 'Cx z 0 10p IC=0', 'Bo o gnd V = V(vcc,gnd)/(1+exp(-12*(V(z)-0.5)))', 'Ro o y 40', 'Rv vcc gnd 10Meg', '.ends']
    return nume, '\n'.join(L)


def _logic(nume, intrari, iesiri, corp, oe=None):
    """cadru pentru circuite digitale: intrari analogice -> 0/1 -> XSPICE -> iesiri analogice"""
    L = [f'.subckt {nume} {" ".join(intrari + iesiri)} vcc gnd']
    for a in intrari:
        L += [f'R{a} {a} gnd 100Meg', f'C{a} {a} gnd 5p', f'B{a} l{a} 0 V = V({a},gnd) > V(vcc,gnd)*0.5 ? 1 : 0', f'Aa{a} [l{a}] [d{a}] ADCB']
    L += corp
    for a in iesiri:
        L += [f'Ad{a} [q{a}] [w{a}] DACB', f'Bo{a} o{a} gnd V = V(w{a})*V(vcc,gnd)']
        L += [f'Ro{a} o{a} {a} 40'] if not oe else [f'So{a} o{a} {a} l{oe} 0 SOE']
    L += ['Rv vcc gnd 10Meg', '.model ADCB adc_bridge(in_low=0.4 in_high=0.6 rise_delay=5n fall_delay=5n)',
          '.model DACB dac_bridge(out_low=0 out_high=1 out_undef=0 t_rise=5n t_fall=5n)',
          '.model FF1 d_dff(ic=1 clk_delay=8n set_delay=5n reset_delay=5n)', '.model FF0 d_dff(ic=0 clk_delay=8n set_delay=5n reset_delay=5n)',
          '.model INV d_inverter(rise_delay=2n fall_delay=2n)', '.model ORX d_or(rise_delay=2n fall_delay=2n)', '.model ANX d_and(rise_delay=2n fall_delay=2n)',
          '.model PD d_pulldown(load=1p)', '.model SOE SW(VT=0.5 VH=0.1 RON=1G ROFF=40)' if oe else '', '.ends']
    return '\n'.join(x for x in L if x)


def _secvential(nume):
    pd = 'Apd zero PD'
    if nume in ('DFFH', 'DFFL'):                 # set/reset active sus (4013) sau jos (74x74)
        c = [pd, 'Ai1 ds sx INV', 'Ai2 dr rx INV'] if nume == 'DFFL' else [pd]
        a, b = ('sx', 'rx') if nume == 'DFFL' else ('ds', 'dr')
        return _logic(nume, ['d', 'c', 's', 'r'], ['q', 'nq'], c + [f'Aff dd dc {a} {b} qq qnq FF0'])
    if nume == 'C4017':
        q = [f'q{k}' for k in range(10)]
        c = [pd, 'Ai den nen INV', 'Aa [dclk nen] ck ANX', 'Aff0 qq9 ck dr zero qq0 x0 FF1']
        c += [f'Aff{k} qq{k - 1} ck zero dr qq{k} x{k} FF0' for k in range(1, 10)] + ['Aco [qq0 qq1 qq2 qq3 qq4] qco ORX']
        return _logic(nume, ['clk', 'en', 'r'], q + ['co'], c)
    if nume == 'C4040':
        q = [f'q{k}' for k in range(1, 13)]
        c = [pd, 'Ai dclk n0 INV'] + [f'Aff{k} n{k} {"n0" if k == 1 else f"n{k - 1}"} zero dr qq{k} n{k} FF0' for k in range(1, 13)]
        return _logic(nume, ['clk', 'r'], q, c)
    if nume == 'C595':
        q = [f'q{k}' for k in range(8)]
        c = [pd, 'Ai dmr mx INV']
        c += [f'As{k} {"dser" if k == 0 else f"s{k - 1}"} dsck zero mx s{k} xs{k} FF0' for k in range(8)]
        c += [f'Al{k} s{k} drck zero zero qq{k} xl{k} FF0' for k in range(8)]
        t = _logic(nume, ['ser', 'sck', 'mr', 'rck', 'oe'], q, c, 'oe')
        return t.replace('Rv vcc gnd 10Meg', 'Ad7s [s7] [w7s] DACB\nBo7s o7s gnd V = V(w7s)*V(vcc,gnd)\nRo7s o7s q7s 40\nRv vcc gnd 10Meg').replace(' vcc gnd\n', ' q7s vcc gnd\n', 1)
    return None


# simbol (dupa numele de baza) -> model, si pentru fiecare nod: numarul pinului; '|' = unitate noua
SECV = {'7474': ('DFFL', '2 3 4 1 5 6 14 7|12 11 10 13 9 8 14 7'), '4013': ('DFFH', '5 3 6 4 1 2 14 7|9 11 8 10 13 12 14 7'),
        '4017': ('C4017', '14 13 15 3 2 4 7 10 1 5 6 9 11 12 16 8'), '4040': ('C4040', '10 11 9 7 6 5 3 2 4 13 12 14 15 1 16 8'),
        '74595': ('C595', '14 11 10 12 13 15 1 2 3 4 5 6 7 9 16 8')}


def cheie_logic(nume):
    m = re.match(r'(?:SN|CD|HEF|HCF|MC1)?(74|40)(?:LS|HC|HCT|ALS|AHC|AHCT|LVC|F|S|AC|ACT|LV)?(\d{2,3})', nume.split('_')[0].upper())
    return m and m.group(1) + m.group(2)


def text_propriu(nume):
    t = _secvential(nume)
    if t:
        return t
    m = re.fullmatch(r'OPTO(\d+)', nume)
    if m:                                        # OPTO<raport de transfer in %>: a k c e b
        g = int(m.group(1)) / 100
        return f'''.subckt {nume} a k c e b
Vs a a1 0
D1 a1 k DL
F1 c1 b Vs {g / 200:.6g}
Rc c c1 0.01
Q1 c b e QO
.model DL D(IS=1e-15 N=1.9 RS=2 CJO=30p TT=500n)
.model QO NPN(BF=200 VAF=100 IKF=0.1 CJE=10p CJC=15p TF=1n TR=100n)
.ends'''
    if nume in PROPRII:
        return PROPRII[nume]
    m = re.fullmatch(r'G([A-Z]+?)(\d+)(S?)', nume)
    return poarta(m.group(1), int(m.group(2)), 0.5, 0.1 if m.group(3) else 0)[1]


def fel_poarta(descr):
    d = descr.lower()
    if re.search(r'flip|latch|counter|shift|decoder|mux|multiplex|driver.*3-state|tri-?state|3-state|register|switch|open|and-or|bus', d):
        return None
    s = 'S' if 'schmitt' in d else ''
    for k, r in (('XNOR', r'\bxnor\b|exclusive.?nor'), ('XOR', r'\bxor\b|exclusive.?or'), ('NAND', r'\bnand\b'), ('NOR', r'\bnor\b'),
                 ('NOT', r'inverter|\bnot\b|\binv\b|hex inv'), ('AND', r'\band\d?\b|\band gate'), ('OR', r'\bor\d?\b'), ('BUF', r'buffer')):
        if re.search(r, d):
            return k, s
    return None


# ----------------------------------------------------------------- teste
_CLASE = {'Transistor_BJT': 'bjt', 'Transistor_FET': 'mos', 'Diode': 'dioda', 'Amplifier_Operational': 'ao', 'Comparator': 'comp',
          'Regulator_Linear': 'stab', 'Timer': 't555', 'Isolator': 'opto', 'Triac_Thyristor': 'tir', 'Reference_Voltage': 'ref',
          'Diode_Bridge': 'punte', 'Transistor_IGBT': 'igbt', '74xx': 'logic', '4xxx': 'logic', '74xGxx': 'logic', 'Transistor_FET_Other': 'mos',
          'Transistor_BJT_Other': 'bjt'}


def candidati(nume, clasa):
    """modele cu acelasi nume, apoi variante de capsula / sufix"""
    d = B.db()
    baza = nume.split('_')[0]
    k = [cheie(baza)]
    if clasa in ('ao', 'comp', 'stab', 't555', 'opto', 'ref'):
        q = k[0]
        for _ in range(2):
            m = re.fullmatch(r'(.*\d)([A-Z]{1,3})', q)
            if m:
                k += [m.group(1) + m.group(2)[:i] for i in range(len(m.group(2)) - 1, -1, -1)]
                break
        for a, b in (('L78', 'LM78'), ('L79', 'LM79'), ('LM78M', 'LM78'), ('L78M', 'LM78'), ('L78L', 'LM78L'), ('UA741', 'LM741'), ('LM741', 'UA741')):
            k += [b + x[len(a):] for x in list(k) if x.startswith(a)]
    if clasa in ('bjt', 'mos', 'dioda'):
        k += [k[0] + s for s in ('B', 'A', 'C', '16', '25') if clasa == 'bjt' and k[0].startswith('BC')]
        m = re.fullmatch(r'(IRF\w*?\d+)(N|PBF|NPBF)?', k[0])
        if m and clasa == 'mos':
            k += [m.group(1), m.group(1) + 'N']
    tip = {'bjt': "('NPN','PNP','SUBCKT')", 'mos': "('VDMOS','NMOS','PMOS','NJF','PJF','SUBCKT')", 'dioda': "('D','SUBCKT')"}.get(clasa, "('SUBCKT')")
    out, vaz = [], set()
    for a in dict.fromkeys(k):
        if len(a) < 3:
            continue
        for r in d.execute(f'select id,nume,tip,pini,fisier from model where cheie=? and tip in {tip}', (a,)):
            if r['id'] not in vaz:
                vaz.add(r['id'])
                out.append(r)
    out.sort(key=lambda r: (r['tip'] == 'SUBCKT' and clasa in ('bjt', 'mos', 'dioda'), 'other_models' in r['fisier']))
    return out[:7]


def _v(d, k):
    x = d.get(k)
    return float(x[-1].real) if x is not None and len(x) else float('nan')


def _op(ng, r, corp):
    return ng.ruleaza(['test', text_model(r['id'])] + corp + ['.end'], 'op')


def _circ(txt):
    return [l for x in txt for l in x.split('\n')]


def probeaza(ng, clasa, r, simb):
    """-> (ordine, descriere test) sau None. ordine = rolurile in ordinea nodurilor modelului"""
    T = text_model(r['id']).split('\n')
    np_ = len(r['pini'].split()) if r['tip'] == 'SUBCKT' else {'D': 2}.get(r['tip'], 3)

    def op(corp):
        return ng.ruleaza(['test'] + T + corp + ['.end'], 'op')
    descr = (simb['descr'] + ' ' + simb['chei'] + ' ' + simb['extinde']).upper()
    if clasa == 'dioda':
        if np_ != 2:
            return None
        for o in ('AK', 'KA') if r['tip'] == 'SUBCKT' else ('AK',):
            n = [{'A': 'a', 'K': 'k'}[c] for c in o]
            d = op(['I1 0 a DC 10m', 'Vk k 0 0', instanta('1', r, n), 'R1 a 0 1G'])
            e = op(['V1 k 0 1', 'V2 a 0 0', instanta('1', r, n)])
            vf, ir = _v(d, 'a'), abs(_v(e, 'v2#branch'))
            if 0.08 < vf < 4.5 and ir < 2e-3:
                return ','.join(o), f'Vf(10 mA) = {vf:.2f} V'
        return None
    if clasa == 'bjt':
        if np_ != 3:
            return None
        pnp = 'PNP' in descr
        if r['tip'] != 'SUBCKT' and (r['tip'] == 'PNP') != pnp:
            return None
        s = -1 if pnp else 1
        best = None
        for o in itertools.permutations('CBE') if r['tip'] == 'SUBCKT' else [tuple('CBE')]:
            ib = 5e-4 if r['tip'] == 'SUBCKT' else 2e-5      # la Darlington rezistentele interne consuma curentul mic
            d = op([f'V1 c 0 {5 * s}', f'I1 0 b DC {ib * s}', 'Ve e 0 0', 'R9 b 0 1G', instanta('1', r, [c.lower() for c in o])])
            b, vb = -_v(d, 'v1#branch') / (ib * s), _v(d, 'b') * s
            vmin = 0.1 if r['tip'] != 'SUBCKT' else 0.95 if 'DARL' in descr else 0.5
            if 5 < b < 2e5 and vmin < vb < 4:
                if o == tuple('CBE') and b > 15 and vb > 0.45:       # ordinea obisnuita, daca se comporta corect
                    best = (b, o, vb)
                    break
                if best is None or b > best[0]:
                    best = (b, o, vb)
        return (','.join(best[1]), f'hFE = {best[0]:.0f}, Vbe = {best[2]:.2f} V') if best else None
    if clasa in ('mos', 'igbt'):
        if np_ != 3:
            return None
        jf = 'JFET' in descr
        if jf != (r['tip'] in ('NJF', 'PJF')) and r['tip'] != 'SUBCKT':
            return None
        p = bool(re.search(r'P-?CH|PMOS|Q_P|P-JFET|PJFET', descr))
        if (r['tip'] in ('PMOS', 'PJF')) != p and r['tip'] in ('PMOS', 'PJF', 'NMOS', 'NJF'):
            return None
        s = -1 if p else 1
        for o in ('DGS', 'DSG', 'GDS', 'GSD', 'SGD', 'SDG') if r['tip'] == 'SUBCKT' else ('DGS',):
            n = [c.lower() for c in o]

            def i(vd, vg):
                d = op([f'V1 x 0 {vd * s}', 'R1 x d 100', f'V2 y 0 {vg * s}', 'R2 y g 1k', 'Vs s 0 0', instanta('1', r, n)])
                return -_v(d, 'v1#branch') * s, abs(_v(d, 'v2#branch'))
            if jf:
                a, b = i(10, 0), i(10, -12)
                if a[0] > 1e-4 and abs(b[0]) < a[0] * 0.05:
                    return ','.join(o), f'Id(Vgs=0) = {a[0] * 1000:.1f} mA (cu 100 ohm)'
                continue
            a, b = i(5, 0), i(5, 10)
            if not (abs(a[0]) < 1e-3 and b[0] > 5e-3 and b[1] < 1e-4):
                continue
            c = i(-5, 0)
            if clasa == 'mos' and c[0] > -5e-3:           # dioda parazita arata care e drena
                continue
            return ','.join(o), f'deschis: {b[0] * 1000:.0f} mA din 50, blocat: {abs(a[0]) * 1e6:.2g} uA'
        return None
    if clasa in ('ao', 'comp'):
        if np_ not in ((5, 6) if clasa == 'comp' else (5,)):
            return None
        for o in ('+-PNOE', '+-OENP') if np_ == 6 else ('+-PNO', '-+PNO', '+-OPN', 'O-+NP', 'O+-PN', '+-NPO', '-+OPN', 'PN+-O', 'O+-NP', '+-ONP') :
            n = [{'+': 'a', '-': 'b', 'P': 'p', 'N': 'n', 'O': 'o', 'E': 'n'}[c] for c in o]
            baza = ['Vp p 0 6', 'Vn n 0 -6', 'RL o ' + ('p 10k' if clasa == 'comp' else '0 10k'), instanta('1', r, n)]
            u = _v(op(baza + ['Va a 0 0.03', 'Vb b 0 0']), 'o')
            v = _v(op(baza + ['Va a 0 -0.03', 'Vb b 0 0']), 'o')
            if not (u > 1.2 and v < -1.2 and u < 7 and v > -7):
                continue
            if clasa == 'comp':
                return ','.join(o), f'comuta {v:.1f} / {u:.1f} V'
            d = ng.ruleaza(['test'] + T + baza + ['Va a 0 PWL(0 0 10u 0 11u 1)', 'Rf o b 1'] + ['.end'], 'tran 1u 3m')
            f = _v(d, 'o')
            if abs(f - 1) < 0.05:
                return ','.join(o), f'repetor: 1 V -> {f:.3f} V, saturare {v:.1f} / {u:.1f} V'
        return None
    if clasa == 'stab':
        if np_ != 3:
            return None
        reg = 'ADJ' in simb['pini'].upper()
        neg = 'NEGATIVE' in descr or bool(re.match(r'(LM|L|UA|MC)79|LM337', simb['nume'].upper()))
        s = -1 if neg else 1
        if reg:
            v0 = 5.0
        else:
            m = re.search(r'(?:78|79)[LM]?(\d\d)', simb['nume']) or re.search(r'-(\d+(?:\.\d+)?)', simb['nume'])
            if not m:
                return None
            v0 = float(m.group(1))
            if v0 < 1 or v0 > 30:
                return None
        for o in itertools.permutations('IGO'):
            n = [{'I': 'i', 'G': 'g', 'O': 'o'}[c] for c in o]
            c = [f'V1 i 0 {s * (v0 + 5)}', 'RL o 0 200', 'C1 o 0 1u', instanta('1', r, n)]
            c += ['R1 o g 240', 'R2 g 0 720'] if reg else ['Vg g 0 0']
            v = _v(op(c), 'o') * s
            if abs(v - v0) < 0.05 * v0:
                return ','.join(o), f'iesire {s * v:.2f} V'
        return None
    if clasa == 't555':
        if np_ != 8 or '555' not in simb['nume']:
            return None
        if test555(ng, T, f'X1 1 2 3 4 5 6 7 8 M{r["id"]}'):
            return '1,2,3,4,5,6,7,8', 'astabil: frecventa corecta'
        return None
    if clasa == 'opto':
        if np_ not in (4, 5) or not re.search('TRANSISTOR|NPN', descr) or re.search('DARL|TRIAC|DUAL|QUAD|GATE|AC INPUT|AC-', descr):
            return None
        best = None
        for o in (('AKCE', 'AKEC') if np_ == 4 else ('AKCEB', 'AKECB', 'AKBCE', 'AKCBE', 'AKEBC', 'AKBEC')):
            def ic(i):
                d = op([f'I1 0 a DC {i}', 'Vk k 0 0', 'R9 a 0 1G', 'V1 c 0 5', 'Ve e 0 0', 'Rb b 0 1G', instanta('1', r, [c.lower() for c in o])])
                return -_v(d, 'v1#branch')
            a, b = ic(5e-3), ic(0)
            if a > 2e-4 and abs(b) < 1e-5 and (best is None or a > best[0]):
                best = (a, o)
        return (','.join(best[1]), f'raport transfer {best[0] / 5e-3 * 100:.0f} %') if best else None
    if clasa == 'ref':
        if np_ != 3 or not re.search('431', simb['nume']):
            return None
        for o in itertools.permutations('RAK'):
            c = ['V1 x 0 12', 'R1 x k 1k', 'Va a 0 0', 'R2 k r 10k', 'R3 r a 10k', instanta('1', r, [q.lower() for q in o])]
            v = _v(op(c), 'k')
            if 4.7 < v < 5.3:
                return ','.join(o), f'referinta {v / 2:.2f} V'
        return None
    if clasa == 'tir':
        if np_ != 3:
            return None
        for o in ('AGK', 'GAK', 'AKG', 'GKA', 'KGA', 'KAG'):
            def t(g):
                d = ng.ruleaza(['test'] + T + ['V1 x 0 12', 'R1 x a 100', f'V2 y 0 PULSE(0 {g} 100u 1u 1u 200u 1)', 'R2 y g 100', 'Vk k 0 0',
                                              instanta('1', r, [q.lower() for q in o]), '.end'], 'tran 1u 1m')
                return _v(d, 'a')
            if t(0) > 11 and t(5) < 2.5:
                return ','.join(o), 'amorsare si mentinere corecte'
        return None
    return None


def test555(ng, T, inst):
    d = ng.ruleaza(['test'] + T + ['V1 8 0 9', 'Vg 1 0 0', 'Vr 4 0 9', 'Ra 8 7 10k', 'Rb 7 6 47k', 'Rj 6 2 1', 'C1 6 0 10n IC=0', 'C5 5 0 10n', 'RL 3 0 1k', inst, '.end'],
                   'tran 2u 8m 0 2u uic')
    if 'time' not in d or '3' not in d or d['time'][-1] < 7.9e-3:
        return False
    t, v = d['time'], d['3'] > 4
    sus = t[1:][v[1:] & ~v[:-1]]
    sus = sus[sus > 1.5e-3]
    if len(sus) < 3:
        return False
    f = (len(sus) - 1) / (sus[-1] - sus[0])
    return abs(f / (1.44 / (104e3 * 10e-9)) - 1) < 0.12


_NG = None


def _cap(arg, sarite=frozenset()):
    """un grup de simboluri intr-un proces nou -> (rezultate, (rest, model vinovat) sau None)"""
    global _NG
    from .motor import Ng
    if _NG is None:
        _NG = Ng()
    out = []
    for k, (lib, nume) in enumerate(arg):
        s = B.db().execute('select * from simb where lib=? and nume=?', (lib, nume)).fetchone()
        cl = _CLASE[lib]
        for r in candidati(nume, cl):
            if r['id'] in sarite:
                continue
            try:
                x = probeaza(_NG, cl, r, s)
            except (KeyError, ValueError, ZeroDivisionError, IndexError):
                x = None
            if _NG.rau:                                   # ngspice a cerut iesirea: continua in alt proces
                return out, (arg[k:], r['id'])
            if x:
                out.append((lib, nume, cl, str(r['id']), x[0], x[1]))
                break
    return out, None


def _proces(arg, sarite, con):
    con.send(_cap(arg, sarite))
    con.close()
    import os
    os._exit(0)


def testeaza_tot(progres=print, numai=None, paralel=6, timp=25.0):
    """Fiecare grup ruleaza in procesul lui; un model care blocheaza sau doboara ngspice e izolat si sarit."""
    import collections
    import multiprocessing as mp
    import time
    d = B.db()
    L = [(r['lib'], r['nume']) for r in d.execute('select lib,nume from simb') if r['lib'] in _CLASE and _CLASE[r['lib']] not in ('logic', 'punte')]
    L = [a for a in L if (numai is None or a[1] in numai) and candidati(a[1], _CLASE[a[0]])]
    progres('piese cu modele candidate:', len(L))
    rez, ctx = [], mp.get_context('spawn')
    coada = collections.deque((L[i:i + 25], frozenset()) for i in range(0, len(L), 25))
    activ = []
    while coada or activ:
        while coada and len(activ) < paralel:
            g, sar = coada.popleft()
            a, b = ctx.Pipe(False)
            p = ctx.Process(target=_proces, args=(g, sar, b), daemon=True)
            p.start()
            b.close()
            activ.append((p, a, g, sar, time.time()))
        time.sleep(0.02)
        for e in list(activ):
            p, a, g, sar, t0 = e
            r = None
            if a.poll():
                try:
                    r = a.recv()
                except EOFError:
                    r = 'cazut'
            elif time.time() - t0 > timp:
                r = 'blocat'
            if r is None:
                continue
            p.kill()
            activ.remove(e)
            if isinstance(r, str):
                if len(g) == 1:
                    progres(r, g[0])
                else:
                    m = max(1, len(g) // 4)
                    coada.extend((g[i:i + m], sar) for i in range(0, len(g), m))
            else:
                rez += r[0]
                if r[1]:
                    coada.append((r[1][0], sar | {r[1][1]}))
    return rez


def scrie(rez):
    c = sqlite3.connect(B.INDEX)
    c.execute('delete from piesa')
    c.executemany('insert or replace into piesa values(?,?,?,?,?,?)', rez)
    # clase cu model propriu
    for r in c.execute("select lib,nume,descr,pini from simb where lib in ('74xx','4xxx','74xGxx')").fetchall():
        k = fel_poarta(r[2])
        if k:
            c.execute('insert or replace into piesa values(?,?,?,?,?,?)', (r[0], r[1], 'logic', '|'.join(k), '', 'model functional propriu'))
    for r in c.execute("select lib,nume,pini from simb where lib='Diode_Bridge' or (lib='Device' and nume like 'D_Bridge%')").fetchall():
        if {'+', '-'} <= {a.split('=', 1)[-1] for a in r[2].split('|')}:
            c.execute('insert or replace into piesa values(?,?,?,?,?,?)', (r[0], r[1], 'punte', 'PUNTE', '', 'model propriu, 4 diode'))
    for r in c.execute("select lib,nume from simb where lib='Timer' and nume like '%555%' and pini like '%TR%' ").fetchall():
        if not c.execute('select 1 from piesa where lib=? and nume=?', r).fetchone() and '556' not in r[1]:
            c.execute('insert into piesa values(?,?,?,?,?,?)', (*r, 't555', 'T555', '', 'model functional propriu'))
    for r in c.execute("select lib,nume,pini from simb where lib in ('74xx','4xxx')").fetchall():
        k = cheie_logic(r[1])
        if k in SECV:
            num = {a.split('=')[0] for a in r[2].split('|')}
            if set(SECV[k][1].replace('|', ' ').split()) <= num:
                c.execute('insert or replace into piesa values(?,?,?,?,?,?)', (r[0], r[1], 'secv', SECV[k][0], SECV[k][1], 'model functional propriu'))
    for r in c.execute("select lib,nume,descr,pini,chei from simb where lib='Isolator'").fetchall():
        d = (r[2] + ' ' + r[4]).upper()
        if c.execute('select 1 from piesa where lib=? and nume=?', r[:2]).fetchone() or not re.search('TRANSISTOR|OPTOCOUPLER', d):
            continue
        if re.search('DARL|TRIAC|DUAL|QUAD|GATE|AC INPUT|AC-|AC/DC|LOGIC|HIGH.?SPEED|MOSFET|DRIVER|AMPL|DIGITAL|SCHMITT|THYR|LINEAR', d):
            continue
        num = {a.split('=')[0] for a in r[3].split('|')}
        m = re.search(r'CTR\s*>?\s*(\d+)(?:\s*%?\s*-\s*(\d+))?\s*%', d)
        if m and num in ({'1', '2', '3', '4'}, {'1', '2', '3', '4', '5', '6'}):
            a = int(m.group(1)); b = int(m.group(2) or a)
            c.execute('insert into piesa values(?,?,?,?,?,?)', (r[0], r[1], 'opto', f'OPTO{round((a * b) ** 0.5) or 100}', 'A,K,C,E,B', f'model propriu, CTR {a}-{b} %' if b != a else f'model propriu, CTR {a} %'))
    c.commit()
    c.execute('vacuum')
    c.close()


def curata(progres=print):
    """scoate piesele al caror simbol nu se potriveste cu modelul (diode duble, capsule atipice)"""
    from . import model as S
    rau = []
    for q in B.db().execute('select lib,nume from piesa').fetchall():
        s = S.Schema()
        s.adauga('GND', 500, 500)
        try:
            r = s.adauga('IC', 0, 0, lib=q['lib'], nume=q['nume'])
            for p, xy in s.pini(s.piese[r]):
                s.adauga('ETICHETA', *xy, val='P' + p['n'])
            if s.netlist()['fara']:
                raise S.Eroare('fara model')
        except (S.Eroare, IndexError, KeyError):
            rau.append(tuple(q))
    B.db().close()
    B.db.cache_clear()
    c = sqlite3.connect(B.INDEX)
    c.executemany('delete from piesa where lib=? and nume=?', rau)
    c.commit()
    c.close()
    progres('scoase:', len(rau))


if __name__ == '__main__':
    z = testeaza_tot(numai=set(sys.argv[1:]) or None)
    if len(sys.argv) > 1:
        print(*z, sep='\n')
    else:
        B.db().close()
        B.db.cache_clear()
        scrie(z)
        curata()
        import collections
        print(collections.Counter(a[2] for a in z))
