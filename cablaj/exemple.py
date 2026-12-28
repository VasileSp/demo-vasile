"""Proiecte exemplu: capsule + legaturi, fara schema."""
from .model import Proiect


def _p(titlu, piese, leg, curent=None, **reg):
    p = Proiect()
    p.titlu = titlu
    for i, (ref, cap, val) in enumerate(piese):
        p.adauga(cap, ref, val, 12 + (i % 5) * 25, 12 + (i // 5) * 20)
    p.din_text(leg)
    p.curent = curent or {}
    p.reguli.update(reg)
    return p


def sursa():
    return _p('Sursa stabilizata 5 V / 1 A', [
        ('J1', 'CLEMA-2-P5.08', '9V ~'), ('F1', 'SIGURANTA-5x20', '1.6 A'), ('D1', 'DO-41', '1N4007'), ('D2', 'DO-41', '1N4007'),
        ('D3', 'DO-41', '1N4007'), ('D4', 'DO-41', '1N4007'), ('C1', 'ELCO-D16', '2200u/25V'), ('C2', 'C-CERAMIC-P5', '330n'),
        ('U1', 'TO-220-3', 'L7805'), ('C3', 'C-CERAMIC-P5', '100n'), ('C4', 'ELCO-D8', '100u/16V'), ('R1', 'R-1/4W-P10.16', '330'),
        ('D5', 'LED-5mm', 'verde'), ('J2', 'CLEMA-2-P5.08', '5V')], '''
        AC1: J1.1 F1.1
        AC1F: F1.2 D1.2 D3.1
        AC2: J1.2 D2.2 D4.1
        VIN: D1.1 D2.1 C1.1 C2.1 U1.1
        GND: D3.2 D4.2 C1.2 C2.2 U1.2 C3.2 C4.2 D5.1 J2.2
        +5V: U1.3 C3.1 C4.1 R1.1 J2.1
        LED: R1.2 D5.2''', {'AC1': 1.5, 'AC1F': 1.5, 'AC2': 1.5, 'VIN': 1.0, 'GND': 1.0, '+5V': 1.0}, straturi=1, traseu_max=4.0)


def clipitor():
    return _p('Clipitor NE555', [
        ('U1', 'DIP-8', 'NE555'), ('R1', 'R-1/4W-P10.16', '10k'), ('R2', 'R-1/4W-P10.16', '47k'), ('R3', 'R-1/4W-P10.16', '330'),
        ('C1', 'ELCO-D5', '10u'), ('C2', 'C-CERAMIC-P5', '10n'), ('C3', 'C-CERAMIC-P5', '100n'), ('D1', 'LED-5mm', 'rosu'), ('J1', 'CLEMA-2-P5.08', '9V')], '''
        VCC: J1.1 U1.8 U1.4 R1.1 C3.1
        GND: J1.2 U1.1 C1.2 C2.2 C3.2 D1.1
        DIS: R1.2 U1.7 R2.1
        THR: R2.2 U1.6 U1.2 C1.1
        CV: U1.5 C2.1
        OUT: U1.3 R3.1
        LED: R3.2 D1.2''', straturi=1)


def releu():
    """Placa cu ATmega328 si doua relee - 2 straturi"""
    pc = [('U1', 'DIP-28-ingust', 'ATmega328P'), ('U2', 'TO-220-3', 'L7805'), ('J1', 'CLEMA-2-P5.08', '12V'), ('C1', 'ELCO-D8', '470u'),
          ('C2', 'C-CERAMIC-P5', '100n'), ('C3', 'C-CERAMIC-P5', '100n'), ('Y1', 'CUART-HC49', '16 MHz'), ('C4', 'C-CERAMIC-P2.5', '22p'),
          ('C5', 'C-CERAMIC-P2.5', '22p'), ('R1', 'R-1/4W-P10.16', '10k'), ('J2', 'PINI-2x3', 'ISP'), ('J5', 'PINI-1x6', 'intrari')]
    leg = ['+12V: J1.1 U2.1 C1.1 K1.2 K2.2 D1.1 D2.1', '+5V: U2.3 U1.7 U1.20 U1.21 C2.1 C3.1 R1.1 J2.2 J5.1',
           'X1: U1.9 Y1.1 C4.1', 'X2: U1.10 Y1.2 C5.1', 'RST: U1.1 R1.2 J2.5', 'MISO: U1.18 J2.1', 'SCK: U1.19 J2.3', 'MOSI: U1.17 J2.4',
           'A0: U1.23 J5.3', 'A1: U1.24 J5.4', 'A2: U1.25 J5.5', 'A3: U1.26 J5.6']
    gnd = 'GND: J1.2 U2.2 C1.2 C2.2 C3.2 U1.8 U1.22 C4.2 C5.2 J2.6 J5.2'
    cur = {'+12V': 0.5, '+5V': 0.3, 'GND': 0.5}
    for i in (1, 2):
        pc += [(f'K{i}', 'RELEU-SRD', '12V'), (f'Q{i}', 'TO-92', 'BC547'), (f'D{i}', 'DO-41', '1N4007'), (f'R{i + 1}', 'R-1/4W-P10.16', '1k'),
               (f'J{i + 2}', 'CLEMA-3-P5.08', 'iesire')]
        leg += [f'BOB{i}: K{i}.5 D{i}.2 Q{i}.1', f'B{i}: Q{i}.2 R{i + 1}.2', f'CMD{i}: R{i + 1}.1 U1.{3 + i}', f'COM{i}: K{i}.1 J{i + 2}.2',
                f'CT3_{i}: K{i}.3 J{i + 2}.1', f'CT4_{i}: K{i}.4 J{i + 2}.3']
        gnd += f' Q{i}.3'
        cur |= {f'COM{i}': 5.0, f'CT3_{i}': 5.0, f'CT4_{i}': 5.0}
    return _p('Placa 2 relee cu ATmega328P', pc, '\n'.join(leg + [gnd]), cur, straturi=2, traseu_max=4.0)


def smd():
    return _p('Convertor cu SMD', [
        ('U1', 'SOIC-8', 'MC34063'), ('D1', 'SMA', 'SS14'), ('L1', 'BOBINA-D10', '220u'), ('C1', 'ELCO-D8', '100u'), ('C2', 'ELCO-D8', '220u'),
        ('C3', 'SMD-0805', '470p'), ('R1', 'SMD-1206', '0R33'), ('R2', 'SMD-0805', '3k6'), ('R3', 'SMD-0805', '1k2'), ('R4', 'SMD-0805', '180'),
        ('J1', 'CLEMA-2-P5.08', 'IN'), ('J2', 'CLEMA-2-P5.08', 'OUT')], '''
        VIN: J1.1 C1.1 U1.6 R1.1
        GND: J1.2 C1.2 U1.4 C3.2 D1.2 C2.2 R3.2 J2.2
        IPK: R1.2 U1.7 U1.1 R4.1
        DRV: R4.2 U1.8
        SW: U1.2 D1.1 L1.1
        VOUT: L1.2 C2.1 R2.1 J2.1
        FB: R2.2 R3.1 U1.5
        CT: U1.3 C3.1''', {'VIN': 0.8, 'VOUT': 0.8, 'SW': 0.8}, straturi=1)


EXEMPLE = {'Sursa 5 V / 1 A (1 strat)': sursa, 'Clipitor NE555 (1 strat)': clipitor, 'ATmega328 + 2 relee (2 straturi)': releu,
           'Convertor MC34063 cu SMD (1 strat)': smd}
