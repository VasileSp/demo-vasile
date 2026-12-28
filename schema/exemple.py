"""Scheme exemplu (coordonate in pasi de 2,54 mm)."""
from . import fire
from .model import Schema

U = 2.54


class _C:
    def __init__(self, titlu):
        self.s = Schema()
        self.s.titlu = titlu

    def p(self, ref, tip, x, y, rot=0, **k):
        lib = nume = None
        if '/' in tip:
            lib, nume = tip.split('/')
            tip = 'IC'
        return self.s.adauga(tip, round(x * U, 3), round(y * U, 3), rot, ref, lib, nume, **k)

    def xy(self, t):
        if isinstance(t, tuple):
            return round(t[0] * U, 3), round(t[1] * U, 3)
        r, n = t.split('.')
        return next(xy for p, xy in self.s.pini(self.s.piese[r]) if p['n'] == n)

    def f(self, *t):
        """leaga pe rand punctele date ('R1.2' sau (x, y))"""
        for a, b in zip(t, t[1:]):
            q = fire.traseu(self.s, self.xy(a), self.xy(b))
            if q:
                self.s.fire.append(q)

    def gnd(self, *t):
        for a in t:
            x, y = self.xy(a)
            self.s.adauga('GND', x, y)


def clipitor():
    c = _C('Clipitor cu NE555')
    c.p('U1', 'Timer/NE555P', 0, 0)
    c.p('P1', 'ALIM', 0, -9, val='+9V')
    c.p('R1', 'R', -9, -5, val='10k')
    c.p('R2', 'R', -9, -1, val='47k')
    c.p('C1', 'CE', -9, 5, val='10u', capsula='ELCO-D5')
    c.p('C2', 'C', -6, 7, val='10n')
    c.p('R3', 'R', 8, -2, 90, val='330')
    c.p('D1', 'LED', 12, 2, 90, val='rosu')
    c.p('OSC1', 'OSCILOSCOP', 17, -7)
    c.f('U1.8', 'P1.1')
    c.f('R1.1', 'P1.1')
    _u555(c)
    c.f('U1.3', 'R3.1')
    c.f('R3.2', 'D1.2')
    c.gnd('U1.1', 'C1.2', 'C2.2', 'D1.1')
    c.f('OSC1.1', 'R3.1')
    c.f('OSC1.2', 'C1.1')
    return c.s


def _u555(c):
    c.f('R1.2', 'R2.1')
    c.f('R2.2', 'C1.1')
    c.f('U1.7', 'R2.1')
    c.f('U1.6', 'C1.1')
    c.f('U1.2', 'U1.6')
    c.f('U1.5', 'C2.1')
    c.f('U1.4', 'R1.1')


def sursa():
    c = _C('Sursa stabilizata 5 V')
    c.p('V1', 'VAC', -14, 0, val='9', frecventa='50')
    c.p('D1', 'Diode/1N4007', -8, -4, 180)
    c.p('D2', 'Diode/1N4007', -8, -1, 180)
    c.p('D3', 'Diode/1N4007', -8, 2, 0)
    c.p('D4', 'Diode/1N4007', -8, 5, 0)
    c.p('C1', 'CE', 0, 1, val='1000u', capsula='ELCO-D12.5')
    c.p('U1', 'Regulator_Linear/LM7805_TO220', 6, -4)
    c.p('C2', 'CE', 11, 1, val='100u')
    c.p('R1', 'R', 15, 1, val='10', putere='5', capsula='R-5W-P25.40')
    c.p('PV1', 'VOLTMETRU', 19, 1)
    c.p('OSC1', 'OSCILOSCOP', 6, -14)
    c.f('V1.1', 'D1.2')
    c.f('V1.2', 'D2.2')
    c.f('D1.2', 'D3.1')
    c.f('D2.2', 'D4.1')
    c.f('D1.1', 'C1.1')
    c.f('D2.1', 'D1.1')
    c.f('D3.2', 'D4.2')
    c.f('D4.2', 'C1.2')
    c.f('C1.1', 'U1.1')
    c.f('U1.3', 'C2.1')
    c.f('C2.1', 'R1.1')
    c.f('R1.1', 'PV1.1')
    c.gnd('U1.2', 'C1.2', 'C2.2', 'R1.2', 'PV1.2')
    c.f('OSC1.1', 'C1.1')
    c.f('OSC1.2', 'U1.3')
    return c.s


def amplificator():
    c = _C('Amplificator cu BC547')
    c.p('P1', 'ALIM', 0, -10, val='+12V')
    c.p('G1', 'GEN', -14, 4, val='10m', frecventa='1k')
    c.p('C1', 'C', -9, 0, 90, val='10u')
    c.p('R1', 'R', -5, -5, val='47k')
    c.p('R2', 'R', -5, 5, val='10k')
    c.p('Q1', 'Transistor_BJT/BC547', -1, 0)
    c.p('R3', 'R', 0, -5, val='4.7k')
    c.p('R4', 'R', 0, 6, val='1k')
    c.p('C2', 'CE', 4, 6, val='100u')
    c.p('C3', 'C', 5, -3, 90, val='10u')
    c.p('R5', 'R', 9, 1, val='100k')
    c.p('OSC1', 'OSCILOSCOP', 14, -8)
    c.f('G1.1', 'C1.1' if c.xy('C1.1')[0] < c.xy('C1.2')[0] else 'C1.2')
    c.f('C1.2' if c.xy('C1.1')[0] < c.xy('C1.2')[0] else 'C1.1', 'Q1.2')
    c.f('R1.2', 'Q1.2')
    c.f('R2.1', 'R1.2')
    c.f('R3.1', 'P1.1')
    c.f('R1.1', 'R3.1')
    c.f('R3.2', 'Q1.1')
    c.f('Q1.3', 'R4.1')
    c.f('C2.1', 'R4.1')
    st, dr = ('C3.1', 'C3.2') if c.xy('C3.1')[0] < c.xy('C3.2')[0] else ('C3.2', 'C3.1')
    c.f(st, 'Q1.1')
    c.f(dr, 'R5.1')
    c.gnd('G1.2', 'R2.2', 'R4.2', 'C2.2', 'R5.2')
    c.f('OSC1.1', 'G1.1')
    c.f('OSC1.2', 'R5.1')
    return c.s


def filtru():
    c = _C('Filtru trece-jos Sallen-Key cu TL071')
    c.p('G1', 'GEN', -14, 4, val='1', frecventa='1k')
    c.p('R1', 'R', -10, -1, 90, val='10k')
    c.p('R2', 'R', -5, -1, 90, val='10k')
    c.p('C1', 'C', -2, 3, val='10n')
    c.p('C2', 'C', 1, -7, 90, val='22n')
    c.p('U1', 'Amplifier_Operational/TL071', 4, 0)
    c.p('P1', 'ALIM', 3, -4, val='+12V')
    c.p('P2', 'ALIM', 3, 5, 180, val='-12V')
    c.p('R3', 'R', 12, 3, val='10k')
    c.p('OSC1', 'OSCILOSCOP', 16, -8)
    c.f('G1.1', _st(c, 'R1'))
    c.f(_dr(c, 'R1'), _st(c, 'R2'))
    c.f(_dr(c, 'R2'), 'U1.3')
    c.f('C1.1', _dr(c, 'R2'))
    c.f(_st(c, 'C2'), _dr(c, 'R1'))
    c.f('U1.6', 'R3.1')
    c.f(_dr(c, 'C2'), 'U1.6')
    c.f('U1.2', 'U1.6')
    c.f('U1.7', 'P1.1')
    c.f('U1.4', 'P2.1')
    c.gnd('G1.2', 'C1.2', 'R3.2')
    c.f('OSC1.1', 'G1.1')
    c.f('OSC1.2', 'U1.6')
    return c.s


def _st(c, r):
    return min((f'{r}.1', f'{r}.2'), key=lambda t: c.xy(t)[0])


def _dr(c, r):
    return max((f'{r}.1', f'{r}.2'), key=lambda t: c.xy(t)[0])


def releu():
    c = _C('Releu comandat cu tranzistor')
    c.p('P1', 'ALIM', 2, -9, val='+12V')
    c.p('S1', 'COMUTATOR', -8, 2)
    c.p('R1', 'R', -3, 2, 90, val='4.7k')
    c.p('Q1', 'Transistor_BJT/BC547', 3, 2)
    c.p('K1', 'RELEU', 6, -4)
    c.p('D1', 'Diode/1N4007', 0, -4, 270)
    c.p('H1', 'BEC', 13, 1, val='12', putere='5')
    c.f('S1.1', (-10, -8), 'P1.1')
    c.f('S1.2', _st(c, 'R1'))
    c.f(_dr(c, 'R1'), 'Q1.2')
    c.f('K1.5', 'Q1.1')
    c.f('K1.2', 'P1.1')
    c.f('D1.1' if c.xy('D1.1')[1] < c.xy('D1.2')[1] else 'D1.2', 'P1.1')
    c.f('D1.2' if c.xy('D1.1')[1] < c.xy('D1.2')[1] else 'D1.1', 'Q1.1')
    c.f('K1.3', 'K1.2')
    c.f('K1.1', 'H1.1')
    c.gnd('Q1.3', 'H1.2')
    return c.s


def lumini():
    c = _C('Lumini in miscare: NE555 + CD4017')
    c.p('U1', 'Timer/NE555P', 0, 0)
    c.p('P1', 'ALIM', 0, -9, val='+9V')
    c.p('R1', 'R', -9, -5, val='10k')
    c.p('R2', 'R', -9, -1, val='47k')
    c.p('C1', 'CE', -9, 5, val='1u', capsula='ELCO-D5')
    c.p('C2', 'C', -6, 7, val='10n')
    c.f('U1.8', 'P1.1')
    c.f('R1.1', 'P1.1')
    _u555(c)
    c.gnd('U1.1', 'C1.2', 'C2.2')
    c.p('U2', '4xxx/4017', 13, 0)
    c.f('U1.3', 'U2.14')
    c.f('U2.16', 'P1.1')
    c.gnd('U2.8', 'U2.13')
    q = ['3', '2', '4', '7', '10', '1']
    for i in range(5):
        c.p(f'D{i + 1}', 'LED', 21 + 3 * i, 9, 90, val=('rosu', 'galben', 'verde', 'galben', 'rosu')[i])
        c.f(f'U2.{q[i]}', f'D{i + 1}.2')
    c.p('R3', 'R', 33, 14, val='470')
    for i in range(4):
        c.f(f'D{i + 1}.1', f'D{i + 2}.1')
    c.f('D5.1', 'R3.1')
    c.gnd('R3.2')
    x, y = c.xy('U2.1')
    c.s.adauga('ETICHETA', x, y, val='RESET')
    x, y = c.xy('U2.15')
    c.s.adauga('ETICHETA', x, y, val='RESET')
    return c.s


COD_NANO = '''// Butonul aprinde ledul verde, potentiometrul regleaza ledul rosu
const int BUTON = 2;
const int VERDE = 4;
const int ROSU = 9;
unsigned long ultima = 0;

void setup() {
  pinMode(BUTON, INPUT_PULLUP);
  pinMode(VERDE, OUTPUT);
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.begin(9600);
  Serial.println("Pornit");
}

void loop() {
  bool apasat = digitalRead(BUTON) == LOW;
  digitalWrite(VERDE, apasat);
  int x = analogRead(A0);
  analogWrite(ROSU, map(x, 0, 1023, 0, 255));
  if (millis() - ultima >= 500) {
    ultima = millis();
    digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN));
    Serial.print("potentiometru ");
    Serial.println(x);
  }
}
'''
COD_ESP = '''// La fiecare apasare releul isi schimba starea
const int BUTON = 4;
const int RELEU = 16;
bool pornit = false;
int inainte = HIGH;

void setup() {
  Serial.begin(115200);
  pinMode(BUTON, INPUT_PULLUP);
  pinMode(RELEU, OUTPUT);
}

void loop() {
  int acum = digitalRead(BUTON);
  if (inainte == HIGH && acum == LOW) {
    pornit = !pornit;
    digitalWrite(RELEU, pornit);
    Serial.println(pornit ? "releu cuplat" : "releu decuplat");
    delay(30);              // contactele butonului
  }
  inainte = acum;
}
'''


def nano():
    c = _C('Arduino Nano: buton, led, potentiometru')
    c.p('A1', 'NANO', 0, 0, cod=COD_NANO)
    c.p('S1', 'BUTON', -13, -3)
    c.p('R1', 'R', -9, -1, 90, val='330')
    c.p('D1', 'LED', -13, 1, 90, val='verde')
    c.p('R2', 'R', -9, 4, 90, val='330')
    c.p('D2', 'LED', -13, 6, 90, val='rosu')
    c.p('RV1', 'POT', 10, 4, 180, og=True, val='10k', pozitie='30')
    c.p('OSC1', 'OSCILOSCOP', 0, -13)
    c.f(_dr(c, 'S1'), 'A1.5')
    c.f(_dr(c, 'R1'), 'A1.7')
    c.f(_st(c, 'R1'), 'D1.2')
    c.f(_dr(c, 'R2'), 'A1.12')
    c.f(_st(c, 'R2'), 'D2.2')
    c.f('RV1.2', 'A1.19')
    c.f('RV1.3', 'A1.27')
    c.f('A1.29', (8, -6))
    c.gnd(_st(c, 'S1'), 'D1.1', 'D2.1', 'RV1.1', (8, -6))
    c.f('OSC1.1', 'A1.12')
    return c.s


def esp32():
    c = _C('ESP32: releu comandat cu buton')
    c.p('A1', 'ESP32', 0, 0, cod=COD_ESP)
    c.p('S1', 'BUTON', 10, 3)
    c.p('R1', 'R', 9, 1, 90, val='1k')
    c.p('Q1', 'Transistor_BJT/BC547', 17, 1)
    c.p('K1', 'RELEU', 20, -5, val='5', rezistenta='70')
    c.p('D1', 'Diode/1N4007', 14, -5, 270)
    c.p('P1', 'ALIM', 26, -12, val='+12V')
    c.p('H1', 'BEC', 28, 1, val='12', putere='5')
    c.f('A1.20', _st(c, 'S1'))
    c.f('A1.21', _st(c, 'R1'))
    c.f(_dr(c, 'R1'), 'Q1.2')
    c.f('K1.5', 'Q1.1')
    c.f('A1.17', (8, 6))
    c.f('A1.15', (-7, 7), (-7, -11), (18, -11), 'K1.2')
    su, jo = sorted(('D1.1', 'D1.2'), key=lambda t: c.xy(t)[1])
    c.f(su, 'K1.2')
    c.f(jo, 'Q1.1')
    c.f('K1.3', 'P1.1')
    c.f('K1.1', 'H1.1')
    c.gnd(_dr(c, 'S1'), 'Q1.3', 'H1.2', (8, 6))
    return c.s


EXEMPLE = {'Clipitor NE555': clipitor, 'Sursa stabilizata 5 V': sursa, 'Amplificator cu BC547': amplificator, 'Filtru activ cu TL071': filtru,
           'Releu cu tranzistor': releu, 'Lumini 555 + 4017': lumini, 'Arduino Nano cu buton, led si potentiometru': nano, 'ESP32 cu releu': esp32}
