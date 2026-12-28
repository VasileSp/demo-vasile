"""Placi cu microcontroler: pini, simbol, capsule, circuitul electric al pinilor."""
from cablaj import capsule as K

A = 'avr'


def _nano():
    st = ['D1/TX', 'D0/RX', 'RST', 'GND'] + [f'D{i}' for i in range(2, 13)]
    dr = ['VIN', 'GND', 'RST', '5V'] + [f'A{i}' for i in range(7, -1, -1)] + ['AREF', '3V3', 'D13']
    return st, dr


_PM_ST = ['D1/TX', 'D0/RX', 'RST', 'GND'] + [f'D{i}' for i in range(2, 10)]
_PM_DR = ['RAW', 'GND', 'RST', 'VCC', 'A3', 'A2', 'A1', 'A0', 'D13', 'D12', 'D11', 'D10']
_E30_ST = 'EN IO36 IO39 IO34 IO35 IO32 IO33 IO25 IO26 IO27 IO14 IO12 IO13 GND VIN'.split()
_E30_DR = 'IO23 IO22 IO1/TX IO3/RX IO21 IO19 IO18 IO5 IO17 IO16 IO4 IO2 IO15 GND 3V3'.split()
_E38_ST = '3V3 EN IO36 IO39 IO34 IO35 IO32 IO33 IO25 IO26 IO27 IO14 IO12 GND IO13 SD2 SD3 CMD 5V'.split()
_E38_DR = 'GND IO23 IO22 IO1/TX IO3/RX IO21 GND IO19 IO18 IO5 IO17 IO16 IO4 IO0 IO2 IO15 SD1 SD0 CLK'.split()
_NM_ST = 'A0 RSV RSV SD3 SD2 SD1 CMD SD0 CLK GND 3V3 EN RST GND VIN'.split()
_NM_DR = 'D0 D1 D2 D3 D4 3V3 GND D5 D6 D7 D8 RX TX GND 3V3'.split()
_D1_ST = 'RST A0 D0 D5 D6 D7 D8 3V3'.split()
_D1_DR = 'TX RX D1 D2 D3 D4 GND 5V'.split()
_UNO_ST = 'NC IOREF RST 3V3 5V GND GND VIN A0 A1 A2 A3 A4 A5'.split()
_UNO_DR = ['D0/RX', 'D1/TX'] + [f'D{i}' for i in range(2, 14)] + ['GND', 'AREF', 'A4', 'A5']

_G8266 = {'D0': 16, 'D1': 5, 'D2': 4, 'D3': 0, 'D4': 2, 'D5': 14, 'D6': 12, 'D7': 13, 'D8': 15, 'RX': 3, 'TX': 1, 'A0': 17}

# nume: (titlu, familie, stanga, dreapta, capsula implicita, LED pe placa (gpio, activ))
PLACI = {
    'NANO': ('Arduino Nano', 'avr', *_nano(), 'ARDUINO-NANO', (13, 1)),
    'PROMINI': ('Arduino Pro Mini 5 V', 'avr', _PM_ST, _PM_DR, 'ARDUINO-PRO-MINI', (13, 1)),
    'UNO': ('Arduino UNO R3', 'avr', _UNO_ST, _UNO_DR, 'Module:Arduino_UNO_R3', (13, 1)),
    'ESP32': ('ESP32 DevKit, 30 pini', 'esp32', _E30_ST, _E30_DR, 'ESP32-30-L25.40', (2, 1)),
    'ESP32_38': ('ESP32 DevKitC, 38 pini', 'esp32', _E38_ST, _E38_DR, 'ESP32-38-L25.40', (2, 1)),
    'NODEMCU': ('NodeMCU ESP8266', 'esp8266', _NM_ST, _NM_DR, 'NODEMCU-L22.86', (2, 0)),
    'D1MINI': ('Wemos D1 mini (ESP8266)', 'esp8266', _D1_ST, _D1_DR, 'D1-MINI', (2, 0)),
}
IN_PLUS = {'PROMINI': ['A4', 'A5', 'A6', 'A7']}        # nu sunt pe randurile de margine


def gpio(tip, nume):
    """numarul din program al pinului, sau None"""
    f, n = PLACI[tip][1], nume.split('/')[0]
    if f == 'avr':
        if n[0] == 'D' and n[1:].isdigit():
            return int(n[1:])
        return 14 + int(n[1:]) if n[0] == 'A' and n[1:].isdigit() else None
    if f == 'esp32':
        return int(n[2:]) if n.startswith('IO') and n[2:].isdigit() else None
    return _G8266.get(n)


def pini(tip):
    """[(numar capsula, nume, latura)] - numerotare ca la DIP; UNO dupa capsula KiCad"""
    st, dr = PLACI[tip][2:4]
    if tip == 'UNO':
        return [(i + 1, n, 0) for i, n in enumerate(st)] + [(i + 15, n, 1) for i, n in enumerate(dr)]
    N = len(st) + len(dr)
    out = [(i + 1, n, 0) for i, n in enumerate(st)] + [(N - i, n, 1) for i, n in enumerate(dr)]
    return out + [(f'P{n}', n, 0) for n in IN_PLUS.get(tip, [])]


def simbol_placa(tip):
    P = pini(tip)
    gr, pp = [], []
    ns = sum(1 for p in P if p[2] == 0)
    nd = len(P) - ns
    H, W = max(ns, nd), 10.16
    y0 = -round((H - 1) / 2) * 2.54
    k = [0, 0]
    for num, nume, lat in P:
        y = round(y0 + k[lat] * 2.54, 3)
        k[lat] += 1
        s = -1 if lat == 0 else 1
        pp.append(dict(n=str(num), nume=nume, x=round(s * (W + 2.54), 3), y=y, dx=s * W, dy=y, tip='passive', u=1, ascuns=False))
    yj = y0 + (H - 1) * 2.54 + 2.54
    gr = [('L', [(-W, y0 - 2.54), (W, y0 - 2.54), (W, yj), (-W, yj), (-W, y0 - 2.54)], .35, 1)]
    return dict(gr=gr, pini=pp, fara_nr=False, fara_nume=False, cutie=[-W - 2.54, y0 - 2.54, W + 2.54, yj])


# ------------------------------------------------------------------ capsule
def _modul(nume, descr, n, latime, bx, sus, jos, usb_jos=True):
    """modul pe doua randuri; sus / jos = cat depaseste placa primul / ultimul pin"""
    f = K.dip(n, latime, nume=nume, padw=1.9, padh=1.7, gaura=1.0, grup='Placi Arduino / ESP', descr=descr)
    m = n // 2
    y0, y1 = -sus, (m - 1) * 2.54 + jos
    x0, x1 = (latime - bx) / 2, (latime + bx) / 2
    u = [['R', latime / 2 - 4, y1 - 5, latime / 2 + 4, y1 + 1]] if usb_jos else [['R', latime / 2 - 4, y0 - 1, latime / 2 + 4, y0 + 5]]
    return K._fa(nume, 'Placi Arduino / ESP', descr, 'A', f['pads'], [['R', x0, y0, x1, y1], ['C', 2.4, 0, .5]] + u, True)


for _f in [_modul('ARDUINO-NANO', 'Arduino Nano, 2x15 pini, randuri la 15,24 mm; 1 = D1/TX, USB langa D12-D13', 30, 15.24, 18.0, 3.8, 3.8),
           _modul('ARDUINO-PRO-MINI', 'Arduino Pro Mini, 2x12 pini, randuri la 15,24 mm; 1 = TX, 24 = RAW; A4-A7 nu sunt pe margine', 24, 15.24, 18.0, 3.4, 1.7, False),
           _modul('D1-MINI', 'Wemos D1 mini, 2x8 pini, randuri la 22,86 mm; 1 = RST, 16 = TX, USB langa 3V3-5V', 16, 22.86, 25.6, 8.0, 8.4)] + \
          [_modul(f'ESP32-{n}-L{l:.2f}', f'ESP32 DevKit {n} pini, randuri la {l:g} mm - MASOARA placa, difera intre producatori; antena langa pinul 1', n, l, max(28.0, l + 2.5), a, b)
           for n, a, b in ((30, 8.5, 6.5), (38, 4.5, 4.5)) for l in (22.86, 25.4, 27.94)] + \
          [_modul(f'NODEMCU-L{l:.2f}', f'NodeMCU ESP8266, 2x15 pini, randuri la {l:g} mm ({v}) - MASOARA placa; antena langa pinul 1', 30, l, l + 3.1, 6.5, 6.5)
           for l, v in ((22.86, 'V2 Amica'), (27.94, 'V3 LoLin'))]:
    K.CATALOG[_f['nume']] = _f


def numeste(cap, tip):
    """scrie la fiecare pad numele pinului (cheia 'e')"""
    n = {str(a): b for a, b, _ in pini(tip)}
    for q in cap['pads']:
        if n.get(q['n'], 'NC') != 'NC':
            q['e'] = n[q['n']]
    return cap


for _t, _c in (('NANO', 'ARDUINO-NANO'), ('PROMINI', 'ARDUINO-PRO-MINI'), ('D1MINI', 'D1-MINI'), ('ESP32', 'ESP32-30-'), ('ESP32_38', 'ESP32-38-'), ('NODEMCU', 'NODEMCU-')):
    for _k in K.CATALOG:
        if _k.startswith(_c):
            numeste(K.CATALOG[_k], _t)


# ------------------------------------------------------------------ circuit
def circuit(r, tip, nod, folosit, usb, viu, trage=True):
    """linii SPICE pentru placa r. nod[k] = nodul pinului k; folosit[k] = pinul e legat undeva.
    Fiecare pin: o sursa cu tensiunea de iesire si un control c: 1 = iesire (25 ohm), -1 = rezistenta interna, 0 = intrare.
    trage = programul foloseste rezistentele interne. -> (linii, modele, externe, dict pentru rularea programului)"""
    fam, P = PLACI[tip][1], pini(tip)
    avr = fam == 'avr'
    g = f'{r}_g'
    L, ext, io = [], {}, {}
    mod = f'''.model SWO{r} SW(VT=0.5 VH=0.1 RON={25 if avr else 30} ROFF=1e9)
.model SWU{r} SW(VT=0.5 VH=0.1 RON={35000 if avr else 45000} ROFF=1e9)
.model DPR D(IS=1e-12 N=1.0 RS=2)
.model DID D(IS=1e-6 N=0.05)'''
    v5, v3 = f'{r}_v5', f'{r}_v3'
    vin = next((nod[k] for k, p in enumerate(P) if p[1] in ('VIN', 'RAW') and folosit[k]), None)
    are_gnd = False
    for k, (_, n, _) in enumerate(P):
        if not folosit[k]:
            continue
        if n == 'GND':
            L.append(f'R{r}g{k} {nod[k]} {g} 0.01')
            are_gnd = True
        elif n in ('5V', 'VCC') or (n == 'IOREF' and avr) or (n == 'VIN' and not avr):
            L.append(f'R{r}v{k} {nod[k]} {v5} 0.02')
        elif n == '3V3':
            L.append(f'R{r}v{k} {nod[k]} {v3} 0.02')
    L.append(f'R{r}gg {g} 0 1G')
    if usb:
        L += [f'V{r}usb {r}_u {g} 5', f'R{r}usb {r}_u {r}_u2 0.2', f'D{r}usb {r}_u2 {v5} DID']
    if vin and avr:
        L += [f'B{r}reg {r}_r {g} V = min(5.05, max(V({vin},{g})-1.1, 0))', f'R{r}reg {r}_r {r}_r2 0.3', f'D{r}reg {r}_r2 {v5} DID', f'R{r}iq {vin} {g} 3k']
    L += [f'C{r}5 {v5} {g} 10u', f'R{r}l5 {v5} {g} 100k']
    if not avr or any(p[1] == '3V3' and folosit[k] for k, p in enumerate(P)):
        L += [f'B{r}r3 {r}_q {g} V = min(3.3, max(V({v5},{g})-0.25, 0))', f'R{r}r3 {r}_q {r}_q2 0.3', f'D{r}r3 {r}_q2 {v3} DID', f'C{r}3 {v3} {g} 10u', f'R{r}l3 {v3} {g} 100k']
    vcc = v5 if avr else v3
    L.append(f'R{r}icc {vcc} {g} {250 if avr else 47}')

    def sursa(s):
        nume = f'v{r}_{s}'.lower()
        ext[nume] = 0.0
        L.append(f'V{r}_{s} {r}_{s}c {g} ' + ('DC 0 external' if viu else 'DC 0'))
        return f'{r}_{s}c'
    for k, (_, n, _) in enumerate(P):
        q = gpio(tip, n)
        if q is None or not folosit[k]:
            continue
        if q in io:                                   # acelasi pin scos de doua ori (UNO: A4 / A5)
            L.append(f'R{r}x{k} {nod[k]} {io[q]} 0.01')
            continue
        io[q] = nod[k]
        doar_in = (fam == 'esp32' and q in (34, 35, 36, 39)) or (avr and tip in ('NANO', 'PROMINI') and q in (20, 21)) or (fam == 'esp8266' and q == 17)
        L += [f'R{r}_{q}i {nod[k]} {g} 100Meg', f'C{r}_{q}i {nod[k]} {g} 10p']
        if fam == 'esp8266' and q == 17:
            L.append(f'R{r}adc {nod[k]} {g} 320k')
            continue
        L += [f'D{r}_{q}p {nod[k]} {vcc} DPR', f'D{r}_{q}n {g} {nod[k]} DPR']
        if doar_in:
            continue
        d, o = sursa(f'{q}d'), sursa(f'{q}c')
        L.append(f'S{r}_{q}o {d} {nod[k]} {o} {g} SWO{r}')
        if trage:
            L.append(f'S{r}_{q}u {d} {nod[k]} {g} {o} SWU{r}')
    info = dict(ref=r, tip=tip, fam=fam, io={a: b.lower() for a, b in io.items()}, vcc=vcc.lower(), gnd=g.lower(), prag=3.9 if avr else 2.7, are_gnd=are_gnd, led=PLACI[tip][5])
    return L, mod, ext, info


EXEMPLU = {
    'avr': '''// Clipeste ledul de pe placa (pinul 13)
void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.begin(9600);
}

void loop() {
  digitalWrite(LED_BUILTIN, HIGH);
  delay(500);
  digitalWrite(LED_BUILTIN, LOW);
  delay(500);
  Serial.println(millis());
}
'''}
