"""Programe Arduino in simulare.

Codul C++ al schitei este tradus in Python (tipuri intregi cu depasire ca pe placa reala)
si rulat intr-un fir sincronizat pas cu pas cu timpul simulat de ngspice.
Timpul de executie al instructiunilor este aproximat.
"""
import math
import random
import re
import threading


class EroareCod(Exception):
    def __init__(self, linie, text):
        super().__init__(f'Linia {linie}: {text}')
        self.linie = linie


INTR = {'bool': (1, 0), 'i8': (8, 1), 'u8': (8, 0), 'i16': (16, 1), 'u16': (16, 0), 'i32': (32, 1), 'u32': (32, 0), 'i64': (64, 1), 'u64': (64, 0)}
BIBL = {'Arduino.h', 'Servo.h', 'ESP32Servo.h', 'math.h', 'stdint.h', 'stdlib.h', 'string.h', 'stdio.h', 'avr/pgmspace.h', 'pgmspace.h'}
_TOK = re.compile(r'''(?P<nr>0[xX][0-9a-fA-F]+[uUlL]*|0[bB][01]+[uUlL]*|(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?[fFuUlL]*)|(?P<id>[A-Za-z_]\w*)
|(?P<str>"(?:[^"\\\n]|\\.)*")|(?P<chr>'(?:[^'\\\n]|\\.)+')|(?P<op><<=|>>=|\.\.\.|->|\+\+|--|<<|>>|<=|>=|==|!=|&&|\|\||\+=|-=|\*=|/=|%=|&=|\|=|\^=|::|[-+*/%=<>!&|^~?:;,.(){}\[\]#])''', re.X)
CONST = {'HIGH': 1, 'LOW': 0, 'INPUT': 0, 'OUTPUT': 1, 'INPUT_PULLUP': 2, 'INPUT_PULLDOWN': 3, 'CHANGE': 1, 'FALLING': 2, 'RISING': 3, 'DEC': 10, 'HEX': 16, 'BIN': 2, 'OCT': 8,
         'LSBFIRST': 0, 'MSBFIRST': 1, 'DEFAULT': 1}
FCONST = {'PI': math.pi, 'TWO_PI': 2 * math.pi, 'HALF_PI': math.pi / 2, 'M_PI': math.pi, 'DEG_TO_RAD': math.pi / 180, 'RAD_TO_DEG': 180 / math.pi}
# functii: nume -> (tip rezultat, nr minim, nr maxim argumente)
FUNC = {'pinMode': ('void', 2, 2), 'digitalWrite': ('void', 2, 2), 'digitalRead': ('int', 1, 1), 'analogRead': ('int', 1, 1), 'analogWrite': ('void', 2, 2),
        'analogReference': ('void', 1, 1), 'analogReadResolution': ('void', 1, 1), 'analogWriteResolution': ('void', 1, 1), 'analogReadMilliVolts': ('u32', 1, 1),
        'delay': ('void', 1, 1), 'delayMicroseconds': ('void', 1, 1), 'millis': ('u32', 0, 0), 'micros': ('u32', 0, 0), 'yield': ('void', 0, 0),
        'random': ('i32', 1, 2), 'randomSeed': ('void', 1, 1), 'map': ('i32', 5, 5), 'tone': ('void', 2, 3), 'noTone': ('void', 1, 1), 'pulseIn': ('u32', 2, 3),
        'shiftOut': ('void', 4, 4), 'shiftIn': ('u8', 3, 3), 'attachInterrupt': ('void', 3, 3), 'detachInterrupt': ('void', 1, 1), 'digitalPinToInterrupt': ('int', 1, 1),
        'interrupts': ('void', 0, 0), 'noInterrupts': ('void', 0, 0), 'sei': ('void', 0, 0), 'cli': ('void', 0, 0),
        'sin': ('f', 1, 1), 'cos': ('f', 1, 1), 'tan': ('f', 1, 1), 'atan': ('f', 1, 1), 'atan2': ('f', 2, 2), 'asin': ('f', 1, 1), 'acos': ('f', 1, 1), 'sqrt': ('f', 1, 1), 'exp': ('f', 1, 1),
        'log': ('f', 1, 1), 'log10': ('f', 1, 1), 'pow': ('f', 2, 2), 'fabs': ('f', 1, 1), 'floor': ('f', 1, 1), 'ceil': ('f', 1, 1), 'round': ('i32', 1, 1), 'fmod': ('f', 2, 2),
        'isDigit': ('bool', 1, 1), 'isdigit': ('bool', 1, 1), 'isAlpha': ('bool', 1, 1), 'isalpha': ('bool', 1, 1), 'isSpace': ('bool', 1, 1), 'atoi': ('int', 1, 1), 'atol': ('i32', 1, 1), 'atof': ('f', 1, 1),
        'strlen': ('int', 1, 1), 'strcmp': ('int', 2, 2), 'strcpy': ('void', 2, 2), 'strcat': ('void', 2, 2),
        'ledcSetup': ('u32', 3, 3), 'ledcAttachPin': ('void', 2, 2), 'ledcAttach': ('bool', 3, 3), 'ledcWrite': ('void', 2, 2), 'ledcDetach': ('void', 1, 1), 'dacWrite': ('void', 2, 2), 'bit': ('u32', 1, 1),
        'bitRead': ('int', 2, 2), 'highByte': ('u8', 1, 1), 'lowByte': ('u8', 1, 1)}
FAM = {'ledcSetup': 'esp32', 'ledcAttachPin': 'esp32', 'ledcAttach': 'esp32', 'ledcWrite': 'esp32', 'ledcDetach': 'esp32', 'dacWrite': 'esp32', 'analogReadMilliVolts': 'esp32', 'analogReadResolution': 'esp32'}
STRM = {'length': ('int', 0), 'charAt': ('i8', 1), 'substring': ('str', 1), 'indexOf': ('int', 1), 'lastIndexOf': ('int', 1), 'toInt': ('i32', 0), 'toFloat': ('f', 0), 'equals': ('bool', 1),
        'equalsIgnoreCase': ('bool', 1), 'startsWith': ('bool', 1), 'endsWith': ('bool', 1), 'c_str': ('str', 0), 'isEmpty': ('bool', 0), 'compareTo': ('int', 1)}
STRMOD = {'trim', 'toUpperCase', 'toLowerCase', 'replace', 'concat', 'remove', 'setCharAt', 'reserve'}
SERIAL = {'begin': 'void', 'print': 'int', 'println': 'int', 'printf': 'int', 'write': 'int', 'available': 'int', 'read': 'int', 'peek': 'int', 'parseInt': 'i32', 'parseFloat': 'f', 'readString': 'str',
          'readStringUntil': 'str', 'flush': 'void', 'setTimeout': 'void', 'end': 'void'}
SERVO = {'attach': 'u8', 'write': 'void', 'writeMicroseconds': 'void', 'read': 'int', 'detach': 'void', 'attached': 'bool', 'setPeriodHertz': 'void'}
TIPURI = {'byte': 'u8', 'uint8_t': 'u8', 'int8_t': 'i8', 'uint16_t': 'u16', 'int16_t': 'i16', 'word': 'u16', 'uint32_t': 'u32', 'int32_t': 'i32', 'uint64_t': 'u64', 'int64_t': 'i64',
          'float': 'f', 'double': 'f', 'bool': 'bool', 'boolean': 'bool', 'String': 'str', 'void': 'void', 'Servo': 'Servo'}
MODIF = {'const', 'static', 'volatile', 'unsigned', 'signed', 'long', 'short', 'int', 'char', 'constexpr', 'inline', 'PROGMEM', 'IRAM_ATTR', 'ICACHE_RAM_ATTR', 'register', 'extern', 'size_t', 'auto'}
NESUP = {'struct', 'class', 'template', 'union', 'typedef', 'goto', 'new', 'delete', 'namespace', 'using', 'try', 'throw'}


def _taie(nume):
    b, s = INTR[nume]
    m = (1 << b) - 1
    if nume == 'bool':
        return lambda c: f'(1 if {c} else 0)'
    if s:
        h = 1 << (b - 1)
        return lambda c: f'((({c})+{h}&{m})-{h})'
    return lambda c: f'(({c})&{m})'


TAIE = {k: _taie(k) for k in INTR}


class Traducator:
    def __init__(self, src, fam):
        self.fam, self.INT = fam, 'i16' if fam == 'avr' else 'i32'
        self.UINT = 'u' + self.INT[1:]
        self.lex(src)
        self.i = 0
        self.glob, self.fun, self.par = {}, {}, {}
        self.enum = {}
        self.loc = None
        self.out, self.ind, self.nr = [], 0, 0
        self.bucle = []

    # ---- lexic + preprocesor
    def lex(self, src):
        src = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group().count('\n') + ' ', src, flags=re.S)
        src = re.sub(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)+\'|//[^\n]*', lambda m: '' if m.group().startswith('//') else m.group(), src)
        defi = {'ARDUINO': '10800'}
        defi.update({'avr': {'ARDUINO_ARCH_AVR': '1', '__AVR_ATmega328P__': '1', '__AVR__': '1'}, 'esp32': {'ESP32': '1', 'ARDUINO_ARCH_ESP32': '1'}, 'esp8266': {'ESP8266': '1', 'ARDUINO_ARCH_ESP8266': '1'}}[self.fam])
        mac = {k: (None, self._toc(v, 0)) for k, v in defi.items()}
        out, cond = [], []
        linii = src.split('\n')
        n = 0
        while n < len(linii):
            l, ln = linii[n], n + 1
            while l.rstrip().endswith('\\') and n + 1 < len(linii):
                n += 1
                l = l.rstrip()[:-1] + ' ' + linii[n]
            n += 1
            m = re.match(r'\s*#\s*(\w+)\s*(.*)', l)
            if m:
                d, a = m.group(1), m.group(2).strip()
                if d in ('ifdef', 'ifndef'):
                    cond.append((a in mac) == (d == 'ifdef'))
                elif d == 'if':
                    q = re.sub(r'defined\s*\(?\s*(\w+)\s*\)?', lambda x: str(int(x.group(1) in mac)), a)
                    q = re.sub(r'[A-Za-z_]\w*', '0', q).replace('&&', ' and ').replace('||', ' or ').replace('!', ' not ').replace(' not =', '!=')
                    if not re.fullmatch(r'[\d\s()<>=!andort]*', q):
                        raise EroareCod(ln, f'conditia #if nu este inteleasa: {a}')
                    cond.append(bool(eval(q, {'__builtins__': {}})) if q.strip() else False)      # numai cifre, paranteze si comparatii
                elif d == 'else' and cond:
                    cond[-1] = not cond[-1]
                elif d == 'endif' and cond:
                    cond.pop()
                elif not all(cond):
                    pass
                elif d == 'include':
                    b = a.strip('<>" ')
                    if b not in BIBL:
                        raise EroareCod(ln, f'biblioteca {b} nu este simulata (sunt: Servo si functiile de baza Arduino)')
                elif d == 'define':
                    q = re.match(r'(\w+)(\(([^)]*)\))?\s*(.*)', a)
                    if not q:
                        raise EroareCod(ln, '#define gresit')
                    mac[q.group(1)] = ([x.strip() for x in q.group(3).split(',') if x.strip()] if q.group(2) else None, self._toc(q.group(4), ln))
                elif d == 'undef':
                    mac.pop(a, None)
                elif d not in ('pragma',):
                    raise EroareCod(ln, f'directiva #{d} nu este acceptata')
            elif all(cond):
                out += self._toc(l, ln)
        self.t = self._expand(out, mac, 0) + [('eof', '', len(linii))]

    @staticmethod
    def _toc(l, ln):
        out, p = [], 0
        while p < len(l):
            if l[p].isspace():
                p += 1
                continue
            m = _TOK.match(l, p)
            if not m:
                raise EroareCod(ln, f'caracter neasteptat: {l[p]}')
            out.append((m.lastgroup, m.group(), ln))
            p = m.end()
        return out

    def _expand(self, t, mac, ad):
        if ad > 20:
            raise EroareCod(t[0][2] if t else 0, '#define care se refera la el insusi')
        out, i = [], 0
        while i < len(t):
            k, v, ln = t[i]
            if k == 'id' and v in mac:
                par, corp = mac[v]
                if par is None:
                    out += self._expand([(a, b, ln) for a, b, _ in corp], {x: y for x, y in mac.items() if x != v}, ad + 1)
                    i += 1
                    continue
                if i + 1 < len(t) and t[i + 1][1] == '(':
                    arg, d, j = [[]], 0, i + 1
                    while True:
                        if j >= len(t):
                            raise EroareCod(ln, 'lipseste )')
                        q = t[j]
                        if q[1] == '(':
                            d += 1
                        if q[1] == ')':
                            d -= 1
                            if d == 0:
                                break
                        if q[1] == ',' and d == 1:
                            arg.append([])
                        elif not (q[1] == '(' and d == 1 and j == i + 1):
                            arg[-1].append(q)
                        j += 1
                    h = dict(zip(par, arg))
                    c = [z for a in corp for z in (h[a[1]] if a[0] == 'id' and a[1] in h else [(a[0], a[1], ln)])]
                    out += self._expand(c, {x: y for x, y in mac.items() if x != v}, ad + 1)
                    i = j + 1
                    continue
            out.append(t[i])
            i += 1
        return out

    # ---- ajutoare
    @property
    def v(self):
        return self.t[self.i][1] if self.t[self.i][0] not in ('str', 'chr') else None

    @property
    def ln(self):
        return self.t[self.i][2]

    def er(self, x):
        raise EroareCod(self.ln, x)

    def ia(self, x=None):
        k, v, _ = self.t[self.i]
        if x is not None and (v != x or k in ('str', 'chr')):
            self.er(f'se astepta "{x}"' + (f', dar apare "{v}"' if v else ''))
        self.i += 1
        return v

    def daca(self, x):
        if self.v == x:
            self.i += 1
            return True
        return False

    def scrie(self, l):
        self.out.append('    ' * self.ind + l)

    def e_tip(self, d=0):
        k, v, _ = self.t[self.i + d]
        return k == 'id' and (v in TIPURI or v in MODIF or v in self.enum)

    def tip(self):
        f, mod, baza = set(), set(), None
        while self.e_tip():
            v = self.v
            if v in TIPURI or v in self.enum:
                if baza or f:
                    break
                baza = TIPURI.get(v, self.INT)
            elif v in ('unsigned', 'signed', 'short', 'int', 'char', 'size_t', 'auto'):
                f.add(v)
            elif v == 'long':
                f.add('longlong' if 'long' in f else 'long')
            else:
                mod.add(v)
            self.i += 1
        if 'auto' in f:
            self.er('"auto" nu este acceptat; scrie tipul')
        if baza is None:
            u = 'unsigned' in f or 'size_t' in f
            n = 8 if 'char' in f else 64 if 'longlong' in f else 32 if 'long' in f else 16 if 'short' in f else int(self.INT[1:])
            if not f:
                self.er('lipseste tipul')
            baza = ('u' if u else 'i') + str(n)
        while self.e_tip() and self.v in ('const', 'volatile'):
            self.i += 1
        if self.v == '*':
            self.i += 1
            if baza not in ('i8', 'u8', 'str'):
                self.er('pointerii nu sunt acceptati (doar char* pentru texte)')
            baza = 'str'
            self.daca('const')
        elif self.v == '&':
            self.er('referintele (&) nu sunt acceptate; intoarce valoarea cu return')
        return baza, mod

    def conv(self, c, a, b):
        """codul c de tip a -> tip b"""
        if a == b or b == 'void':
            return c
        if b.startswith('a:') or a.startswith('a:'):
            if b == 'str' and a in ('a:i8', 'a:u8'):
                return f'_txt({c})'
            if a == 'a:u8' and b == 'a:i8' or a == 'a:i8' and b == 'a:u8':
                return c
            self.er('un tablou nu poate fi folosit ca valoare aici')
        if a == 'void':
            self.er('functia nu intoarce nicio valoare')
        if b == 'str':
            return f'chr({c}&255)' if a in ('i8',) else f'_sir({c},{a!r})'
        if a in ('str', 'Servo') or b == 'Servo':
            self.er('tipuri nepotrivite (text / numar)')
        if b == 'f':
            return f'float({c})'
        if b == 'bool':
            return f'(1 if {c} else 0)'
        if a == 'f':
            return TAIE[b](f'_int({c})')
        ba, sa = INTR[a]
        bb, sb = INTR[b]
        if a == 'bool' or (bb > ba and (sb or not sa)) or (ba == bb and sa == sb):
            return c
        if re.fullmatch(r'\d+', c) and int(c) < 1 << (bb - sb):
            return c
        return TAIE[b](c)

    def prom(self, t):
        if t in ('bool', 'i8', 'u8', 'i16') or (t == 'u16' and self.INT == 'i32'):
            return self.INT
        return t

    def comun(self, a, b):
        if 'f' in (a, b):
            return 'f'
        a, b = self.prom(a), self.prom(b)
        (ba, sa), (bb, sb) = INTR[a], INTR[b]
        return a if ba > bb else b if bb > ba else ('u' if not (sa and sb) else 'i') + str(ba)

    # ---- expresii -> (cod, tip)
    def expr(self):
        c, t = self.atrib()
        while self.v == ',' and self.virg:
            self.i += 1
            d, t2 = self.atrib()
            c, t = f'({c},{d})[1]', t2
        return c, t
    virg = False

    def atrib(self):
        p0 = self.i
        a = self.tern()
        op = self.v
        if op in ('=', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^=', '<<=', '>>='):
            lv = self.lval
            if lv is None or lv[3] != self.i:
                self.er('in stanga semnului = trebuie sa fie o variabila')
            self.i += 1
            b = self.atrib()
            if op != '=':
                b = self.bin(op[:-1], (a[0], a[1]), b)
            return self.pune(lv, self.conv(b[0], b[1], lv[2])), lv[2]
        return a
    lval = None

    def pune(self, lv, c):
        f, n, t, _ = lv
        if t.startswith('a:') or t == 'Servo':
            self.er('un tablou nu poate fi atribuit intreg')
        if f == 'var':
            return f'({n}:={c})'
        return f'_pune({n[0]},{n[1]},{c})'

    def tern(self):
        c, t = self.sau(0)
        if self.v == '?':
            self.i += 1
            a = self.atrib()
            self.ia(':')
            b = self.atrib()
            r = a[1] if a[1] == b[1] else 'str' if 'str' in (a[1], b[1]) else self.comun(a[1], b[1]) if 'void' not in (a[1], b[1]) else 'void'
            return f'({self.conv(*a, r)} if {self.logic(c, t)} else {self.conv(*b, r)})', r
        return c, t

    def logic(self, c, t):
        if t in ('str', 'void', 'Servo') or t.startswith('a:'):
            self.er('conditia trebuie sa fie un numar')
        return c

    PRI = [('||',), ('&&',), ('|',), ('^',), ('&',), ('==', '!='), ('<', '>', '<=', '>='), ('<<', '>>'), ('+', '-'), ('*', '/', '%')]

    def sau(self, k):
        if k == len(self.PRI):
            return self.unar()
        a = self.sau(k + 1)
        while self.v in self.PRI[k]:
            op = self.ia()
            a = self.bin(op, a, self.sau(k + 1))
        return a

    def bin(self, op, a, b):
        (x, s), (y, t) = a, b
        s, t = ('str' if q in ('a:i8', 'a:u8') else q for q in (s, t))
        if s != a[1]:
            x = f'_txt({x})'
        if t != b[1]:
            y = f'_txt({y})'
        if op in ('||', '&&'):
            return f'(1 if ({self.logic(x, s)}) {"or" if op == "||" else "and"} ({self.logic(y, t)}) else 0)', 'bool'
        if 'str' in (s, t):
            if op == '+':
                return f'({self.conv(x, s, "str")}+{self.conv(y, t, "str")})', 'str'
            if op in ('==', '!=', '<', '>', '<=', '>=') and s == t:
                return f'(1 if {x}{op}{y} else 0)', 'bool'
            self.er(f'operatorul {op} nu merge pe texte')
        if 'void' in (s, t) or s.startswith('a:') or t.startswith('a:') or 'Servo' in (s, t):
            self.er(f'operatorul {op} nu merge pe acest tip')
        if op in ('<<', '>>'):
            if 'f' in (s, t):
                self.er('deplasarea pe biti cere numere intregi')
            r = self.prom(s)
            return (TAIE[r](f'{x}<<({y}&63)') if op == '<<' else f'({self.conv(x, s, r)}>>({y}&63))'), r
        r = self.comun(s, t)
        x, y = self.conv(x, s, r), self.conv(y, t, r)
        if op in ('==', '!=', '<', '>', '<=', '>='):
            return f'(1 if {x}{op}{y} else 0)', 'bool'
        if op in ('&', '|', '^', '%') and r == 'f' and op != '%':
            self.er(f'operatorul {op} cere numere intregi')
        if op == '%':
            if r == 'f':
                self.er('operatorul % cere numere intregi')
            return f'_mod({x},{y})', r
        if op == '/':
            return (f'_fdiv({x},{y})' if r == 'f' else f'_div({x},{y})'), r
        if op in ('&', '|', '^'):
            return f'({x}{op}{y})', r
        if op == '*' and r == 'f':
            return f'({x}*{y})', r
        return (f'({x}{op}{y})' if r == 'f' else TAIE[r](f'{x}{op}{y}')), r

    def unar(self):
        v = self.v
        if v in ('++', '--'):
            self.i += 1
            c, t = self.unar()
            lv = self.lval
            if lv is None or lv[3] != self.i:
                self.er(f'{v} cere o variabila')
            return self.pune(lv, self.conv(*self.bin(v[0], (c, t), ('1', self.INT)), t)), t
        if v in ('-', '+', '!', '~'):
            self.i += 1
            c, t = self.unar()
            if t in ('str', 'void') or t.startswith('a:'):
                self.er(f'operatorul {v} cere un numar')
            if v == '!':
                return f'(0 if {c} else 1)', 'bool'
            r = t if t == 'f' else self.prom(t)
            if v == '~':
                if t == 'f':
                    self.er('~ cere un numar intreg')
                return TAIE[r](f'~{c}'), r
            return (f'(-{c})' if r == 'f' or re.fullmatch(r'\d+', c) else TAIE[r](f'-{c}')) if v == '-' else c, r
        if v == '&':
            self.er('adresele (&variabila) nu sunt acceptate')
        if v == '*':
            self.er('pointerii nu sunt acceptati')
        if v == '(' and self.e_tip(1):
            self.i += 1
            t, _ = self.tip()
            self.ia(')')
            return self.conv(*self.unar(), t), t
        if v == 'sizeof':
            self.i += 1
            self.ia('(')
            if self.e_tip():
                t, _ = self.tip()
                r = str(self.lat(t))
            else:
                c, t = self.postfix()
                r = f'(len({c})*{self.lat(t[2:])})' if t.startswith('a:') else f'(len({c})+1)' if t == 'str' else str(self.lat(t))
            self.ia(')')
            return r, self.UINT
        return self.postfix()

    def lat(self, t):
        return {'f': 4, 'bool': 1, 'str': 2}.get(t) or (max(INTR[t][0] // 8, 1) if t in INTR else 1)

    def args(self):
        self.ia('(')
        a = []
        while self.v != ')':
            a.append(self.atrib())
            if not self.daca(','):
                break
        self.ia(')')
        return a

    def postfix(self):
        k, v, ln = self.t[self.i]
        lv = None
        if v == '(' and k == 'op':
            self.i += 1
            vv, self.virg = self.virg, True
            c, t = self.expr()
            self.virg = vv
            self.ia(')')
            c = f'({c})'
        elif k == 'nr':
            self.i += 1
            c, t = self.numar(v)
        elif k == 'str':
            c = ''
            while self.t[self.i][0] == 'str':
                c += self.scapa(self.t[self.i][1][1:-1])
                self.i += 1
            c, t = repr(c), 'str'
        elif k == 'chr':
            self.i += 1
            q = self.scapa(v[1:-1])
            c, t = str(ord(q[0])), 'i8'
        elif k == 'id':
            c, t, lv = self.nume()
        else:
            self.er(f'expresie gresita langa "{v}"' if v else 'program incomplet')
        while True:
            v = self.v
            if v == '[':
                self.i += 1
                j = self.atrib()
                self.ia(']')
                j = self.conv(*j, 'i32')
                if t.startswith('a:'):
                    lv = ('el', (c, j), t[2:])
                    c, t = f'_ia({c},{j})', t[2:]
                elif t == 'str':
                    c, t, lv = f'_car({c},{j})', 'i8', None
                else:
                    self.er('doar tablourile si textele se indexeaza cu [ ]')
            elif v == '.':
                self.i += 1
                c, t = self.metoda(c, t, lv)
                lv = None
            elif v in ('++', '--'):
                self.i += 1
                if lv is None:
                    self.er(f'{v} cere o variabila')
                n = self.pune((*lv, 0), self.conv(*self.bin(v[0], (c, t), ('1', self.INT)), t))
                c, lv = f'({c},{n})[0]', None
            else:
                break
        self.lval = (*lv, self.i) if lv else None
        return c, t

    @staticmethod
    def scapa(s):
        return re.sub(r'\\(x[0-9a-fA-F]{1,2}|[0-7]{1,3}|.)', lambda m: chr(int(m[1][1:], 16)) if m[1][0] == 'x' and len(m[1]) > 1 else chr(int(m[1], 8)) if m[1][0] in '01234567'
                      else {'n': '\n', 't': '\t', 'r': '\r', 'a': '\a', 'b': '\b'}.get(m[1], m[1]), s)

    def numar(self, v):
        m = re.fullmatch(r'(0[xX][0-9a-fA-F]+|0[bB][01]+|[\d.]+(?:[eE][+-]?\d+)?)([fFuUlL]*)', v)
        n, s = m.group(1), m.group(2).upper()
        if re.search(r'[.eE]', n) and not n[:2] in ('0x', '0X') or 'F' in s:
            return repr(float(n)), 'f'
        x = int(n, 0) if n[:2].lower() in ('0x', '0b') else int(n, 8) if len(n) > 1 and n[0] == '0' and re.fullmatch('[0-7]+', n) else int(n)
        for t in ([self.INT, self.UINT] if n[:2].lower() in ('0x', '0b') else [self.INT]) + ['i32', 'u32', 'i64', 'u64']:
            b, sg = INTR[t]
            if x < 1 << (b - sg) and ('U' not in s or not sg) and ('L' not in s or b >= 32) and ('LL' not in s or b == 64):
                return str(x), t
        self.er('numar prea mare')

    def nume(self):
        v = self.ia()
        if v in NESUP:
            self.er(f'"{v}" nu este acceptat in simulator')
        if self.v == '(':
            return (*self.apel(v), None)
        q = (self.loc or {}).get(v) or self.glob.get(v)
        if q:
            if q[0] in self.glob_n and self.loc is not None:
                self.folg.add(q[0])
            return q[0], q[1], None if q[2] else ('var', q[0], q[1])
        if v in ('true', 'false'):
            return str(int(v == 'true')), 'bool', None
        if v in CONST:
            return str(CONST[v]), self.INT, None
        if v in self.enum_v:
            return str(self.enum_v[v]), self.INT, None
        if v in FCONST:
            return repr(FCONST[v]), 'f', None
        if v == 'LED_BUILTIN':
            return str(13 if self.fam == 'avr' else 2), self.INT, None
        m = re.fullmatch(r'A(\d+)', v)
        if m:
            n = int(m.group(1))
            if self.fam == 'avr' and n < 8:
                return str(14 + n), self.INT, None
            if self.fam == 'esp8266' and n == 0:
                return '17', self.INT, None
            t = {0: 36, 3: 39, 4: 32, 5: 33, 6: 34, 7: 35, 10: 4, 11: 0, 12: 2, 13: 15, 14: 13, 15: 12, 16: 14, 17: 27, 18: 25, 19: 26}
            if self.fam == 'esp32' and n in t:
                return str(t[n]), self.INT, None
        m = re.fullmatch(r'D(\d)', v)
        if m and self.fam == 'esp8266' and int(m.group(1)) < 9:
            return str((16, 5, 4, 0, 2, 14, 12, 13, 15)[int(m.group(1))]), self.INT, None
        m = re.fullmatch(r'B([01]{1,8})', v)
        if m:
            return str(int(m.group(1), 2)), self.INT, None
        if v in ('Serial', 'Serial1', 'Serial2'):
            return 'rt', 'Serial', None
        if v in self.fun:
            return 'f_' + v, 'fn', None
        self.i -= 1
        if re.fullmatch(r'(PORT|DDR|PIN)[BCD]|TCC\w+|OCR\w+|TIMSK\d|WiFi|Wire|SPI|EEPROM|BLE\w*', v):
            self.er(f'{v} nu este simulat')
        self.er(f'nume necunoscut: {v}')
    enum_v = {}

    def apel(self, v):
        p = self.i
        if self.fun.get(v):
            a = self.args()
            r, par = self.fun[v]
            if len(a) > len(par) or any(q[2] is None for q in par[len(a):]):
                self.er(f'{v} cere {len(par)} argumente')
            c = [self.conv(*x, q[1]) for x, q in zip(a, par)] + [q[2] for q in par[len(a):]]
            return f'f_{v}({",".join(c)})', r
        if v in ('min', 'max'):
            a = self.args()
            if len(a) != 2:
                self.er(f'{v} cere 2 argumente')
            t = self.comun(a[0][1], a[1][1])
            return f'{v}({self.conv(*a[0], t)},{self.conv(*a[1], t)})', t
        if v == 'abs':
            a = self.args()
            t = 'f' if a[0][1] == 'f' else self.prom(a[0][1])
            return f'abs({self.conv(*a[0], t)})', t
        if v in ('constrain',):
            a = self.args()
            if len(a) != 3:
                self.er('constrain cere 3 argumente')
            t = 'f' if 'f' in [q[1] for q in a] else self.comun(self.comun(a[0][1], a[1][1]), a[2][1])
            return f'_lim({",".join(self.conv(*q, t) for q in a)})', t
        if v == 'sq':
            a = self.args()
            c, t = self.bin('*', ('_q', a[0][1]), ('_q', a[0][1]))
            return f'(lambda _q:{c})({a[0][0]})', t
        if v == 'F' or v == 'PSTR':
            return self.args()[0]
        if v in ('sprintf', 'snprintf'):
            a = self.args()
            if not a or a[0][1] not in ('a:i8', 'a:u8'):
                self.er(f'{v}: primul argument trebuie sa fie un tablou char')
            k = 1 if v == 'sprintf' else 2
            return f'_sprintf({a[0][0]},{",".join(c for c, _ in a[k:])})', self.INT
        if v in ('bitSet', 'bitClear', 'bitWrite'):
            self.ia('(')
            x = self.tern()
            lv = self.lval
            if lv is None:
                self.er(f'{v} cere o variabila')
            self.ia(',')
            b = self.atrib()
            z = '1' if v == 'bitSet' else '0'
            if v == 'bitWrite':
                self.ia(',')
                z = self.atrib()[0]
            self.ia(')')
            return self.pune(lv, self.conv(f'_bit({x[0]},{b[0]},{z})', 'i64', lv[2])), 'void'
        if v in TIPURI or v in MODIF:                 # conversie de forma int(x)
            t = {'int': self.INT, 'char': 'i8', 'long': 'i32'}.get(v) or TIPURI.get(v)
            a = self.args()
            if t is None or not a:
                self.er('conversie gresita')
            if t == 'str' and len(a) == 2 and a[0][1] == 'f':
                return f'_real({a[0][0]},{a[1][0]})', 'str'
            if t == 'str' and len(a) == 2:
                return f'_baza({a[0][0]},{a[1][0]})', 'str'
            return self.conv(*a[0], t), t
        if v in FUNC:
            if v in FAM and FAM[v] != self.fam:
                self.er(f'{v} exista doar pe {FAM[v].upper()}')
            t, mi, ma = FUNC[v]
            a = self.args()
            if not mi <= len(a) <= ma:
                self.i = p
                self.er(f'{v} cere {mi if mi == ma else f"{mi}-{ma}"} argumente, are {len(a)}')
            c = [f'_txt({x})' if t_ in ('a:i8', 'a:u8') and v not in ('strcpy', 'strcat') else x for x, t_ in a]
            if v == 'attachInterrupt' and a[1][1] != 'fn':
                self.er('attachInterrupt: al doilea argument este numele unei functii')
            t = self.INT if t == 'int' else t
            r = f'rt.{v}({",".join(c)})'
            return r, t
        self.i -= 1
        self.er(f'functie necunoscuta: {v}')

    def metoda(self, c, t, lv):
        m = self.ia()
        a = self.args()
        z = [f'_txt({x})' if q in ('a:i8', 'a:u8') else x for x, q in a]
        if t == 'Serial':
            if m not in SERIAL:
                self.er(f'Serial.{m} nu este simulat')
            if m in ('print', 'println'):
                if len(a) > 2:
                    self.er(f'Serial.{m} cere cel mult 2 argumente')
                s = ''
                if a:
                    if a[0][1] == 'void':
                        self.er('nu se poate afisa ceva de tip void')
                    s = z[0] if a[0][1] in ('str', 'a:i8', 'a:u8') else f'chr({a[0][0]}&255)' if a[0][1] == 'i8' else (f'_real({a[0][0]},{a[1][0]})' if a[0][1] == 'f' else f'_baza({a[0][0]},{a[1][0]})') if len(a) == 2 \
                        else f'_sir({a[0][0]},{a[0][1]!r})'
                return f'rt.scrie({s or repr("")}{"+chr(13)+chr(10)" if m == "println" else ""})', self.INT
            if m == 'printf':
                return f'rt.scrie(_fmt({",".join(z)}))', self.INT
            if m == 'write':
                return f'rt.scrie({z[0]} if isinstance({z[0]},str) else chr({z[0]}&255))', self.INT
            r = SERIAL[m]
            return f'rt.s_{m}({",".join(z)})', self.INT if r == 'int' else r
        if t == 'Servo':
            if m not in SERVO:
                self.er(f'Servo.{m} nu este simulat')
            return f'{c}.{m}({",".join(z)})', self.INT if SERVO[m] == 'int' else SERVO[m]
        if t == 'str':
            if m in STRM:
                r = STRM[m]
                return f'_s_{m}({",".join([c] + z)})', self.INT if r[0] == 'int' else r[0]
            if m in STRMOD:
                if lv is None:
                    self.er(f'.{m}() se aplica unei variabile String')
                if m == 'concat':
                    return self.pune((*lv, 0), f'{c}+{self.conv(*a[0], "str")}'), 'void'
                return self.pune((*lv, 0), f'_s_{m}({",".join([c] + z)})'), 'void'
        self.er(f'metoda .{m}() nu este cunoscuta')

    # ---- instructiuni
    def var_noua(self, n, t, const=False):
        self.nr += 1
        p = f'v_{n}' if self.loc is None else f'v_{n}_{self.nr}'
        if self.loc is None:
            if n in self.glob:
                self.er(f'{n} este declarat de doua ori')
            self.glob[n] = (p, t, const)
            self.glob_n.add(p)
        else:
            self.loc[n] = (p, t, const)
        return p

    def zero(self, t):
        return "''" if t == 'str' else '0.0' if t == 'f' else f'_Servo(rt)' if t == 'Servo' else '0'

    def declara(self, t, mod):
        """dupa tip: a, b = 3, c[5] = {..};"""
        while True:
            if self.t[self.i][0] != 'id':
                self.er('se astepta un nume de variabila')
            n, const = self.v, 'const' in mod or 'constexpr' in mod
            self.i += 1
            dim = []
            while self.daca('['):
                dim.append(None if self.v == ']' else self.atrib()[0])
                self.ia(']')
            stat = 'static' in mod and self.loc is not None
            if t == 'void':
                self.er('o variabila nu poate fi void')
            if len(dim) > 2:
                self.er('tablourile pot avea cel mult 2 dimensiuni')
            if dim:
                el = t if len(dim) == 1 else 'a:' + t
                c = None
                if self.daca('='):
                    c = self.lista(t, dim)
                if c is None:
                    if dim[0] is None:
                        self.er(f'tabloul {n} nu are marimea data')
                    c = f'[{self.zero(t)} for _ in range({dim[0]})]' if len(dim) == 1 else f'[[{self.zero(t)} for _ in range({dim[1]})] for _ in range({dim[0]})]'
                tt = 'a:' + el
            else:
                tt = t
                if self.daca('='):
                    c = self.conv(*self.atrib(), t)
                elif self.v == '(' and t in ('str', 'f') or (self.v == '(' and t in INTR):
                    c = self.conv(*self.args()[0], t)
                else:
                    c = self.zero(t)
            if stat:
                self.nr += 1
                p = f'v_{n}_s{self.nr}'
                self.glob_n.add(p)
                self.stat.append(f'{p} = {c}')
                self.loc[n] = (p, tt, const)
            else:
                p = self.var_noua(n, tt, const)
                self.scrie(f'{p} = {c}')
            if not self.daca(','):
                break
        self.ia(';')

    def lista(self, t, dim):
        if self.t[self.i][0] == 'str':
            c = f'_sirt({self.atrib()[0]},{dim[0]})'
            return c
        self.ia('{')
        e = []
        while self.v != '}':
            e.append(self.lista(t, dim[1:]) if len(dim) > 1 else self.conv(*self.atrib(), t))
            if not self.daca(','):
                break
        self.ia('}')
        z = self.zero(t) if len(dim) == 1 else f'[{self.zero(t)}]*({dim[1]})'
        return f'_umple([{",".join(e)}],{dim[0]},lambda:{z})' if dim[0] is not None else f'[{",".join(e)}]'

    def bloc(self):
        """o instructiune sau { ... }, cu domeniu propriu de nume"""
        vechi = dict(self.loc)
        self.ind += 1
        n = len(self.out)
        if self.daca('{'):
            while self.v != '}':
                if self.t[self.i][0] == 'eof':
                    self.er('lipseste }')
                self.instr()
            self.i += 1
        else:
            self.instr()
        if len(self.out) == n:
            self.scrie('pass')
        self.ind -= 1
        self.loc = vechi

    def cond(self):
        self.ia('(')
        c = self.logic(*self.expr())
        self.ia(')')
        return c

    def instr(self):
        v = self.v
        self.scrie(f'rt.ln={self.ln}') if v not in (';', '}', '{', 'else', 'case', 'default') else None
        if v == ';':
            self.i += 1
        elif v == '{':
            self.scrie('if 1:')
            self.bloc()
        elif v == 'if':
            self.i += 1
            self.scrie(f'if {self.cond()}:')
            self.bloc()
            if self.daca('else'):
                self.scrie('else:')
                self.bloc()
        elif v == 'while':
            self.i += 1
            self.scrie('while 1:')
            self.ind += 1
            self.scrie('T()')
            self.scrie(f'if not ({self.cond()}): break')
            self.ind -= 1
            self.bucle.append(('b', []))
            self.bloc()
            self.bucle.pop()
        elif v == 'do':
            self.i += 1
            self.scrie('while 1:')
            self.ind += 1
            self.scrie('T()')
            self.ind -= 1
            # conditia se citeste inainte, pentru continue
            p = self.i
            d = 0
            j = self.i
            if self.v != '{':
                self.er('do cere { }')
            while True:
                d += {'{': 1, '}': -1}.get(self.t[j][1], 0) if self.t[j][0] == 'op' else 0
                j += 1
                if d == 0:
                    break
                if self.t[j][0] == 'eof':
                    self.er('lipseste }')
            self.i = j
            self.ia('while')
            c = self.cond()
            self.ia(';')
            q, self.i = self.i, p
            pas = [f'if not ({c}): break']
            self.bucle.append(('b', pas))
            self.bloc()
            self.bucle.pop()
            self.ind += 1
            self.scrie(pas[0])
            self.ind -= 1
            self.i = q
        elif v == 'for':
            self.i += 1
            self.ia('(')
            vechi = dict(self.loc)
            if self.v == ';':
                self.i += 1
            elif self.e_tip():
                self.declara(*self.tip())
            else:
                self.virg = True
                self.scrie(self.expr()[0])
                self.virg = False
                self.ia(';')
            c = '1' if self.v == ';' else self.logic(*self.expr())
            self.ia(';')
            self.virg = True
            pas = [] if self.v == ')' else [self.expr()[0]]
            self.virg = False
            self.ia(')')
            self.scrie('while 1:')
            self.ind += 1
            self.scrie('T()')
            self.scrie(f'if not ({c}): break')
            self.ind -= 1
            self.bucle.append(('b', pas))
            self.bloc()
            self.bucle.pop()
            self.ind += 1
            for a in pas:
                self.scrie(a)
            self.ind -= 1
            self.loc = vechi
        elif v == 'switch':
            self.sw()
        elif v == 'break':
            self.i += 1
            self.ia(';')
            if not self.bucle:
                self.er('break in afara unei bucle')
            self.scrie('break')
        elif v == 'continue':
            self.i += 1
            self.ia(';')
            q = next((b for b in reversed(self.bucle) if b[0] == 'b'), None)
            if q is None:
                self.er('continue in afara unei bucle')
            if self.bucle[-1][0] == 's':
                self.scrie(f'{self.bucle[-1][1]}=1; break')
            else:
                for a in q[1]:
                    self.scrie(a)
                self.scrie('continue')
        elif v == 'return':
            self.i += 1
            if self.v == ';':
                if self.ret != 'void':
                    self.er('functia trebuie sa intoarca o valoare')
                self.scrie('return')
            else:
                if self.ret == 'void':
                    self.er('o functie void nu intoarce valori')
                self.scrie(f'return {self.conv(*self.expr(), self.ret)}')
            self.ia(';')
        elif v in NESUP:
            self.er(f'"{v}" nu este acceptat in simulator')
        elif v == 'enum':
            self.enumera()
        elif self.e_tip() and self.t[self.i + 1][1] != '(':
            self.declara(*self.tip())
        else:
            self.virg = True
            self.scrie(self.expr()[0])
            self.virg = False
            self.ia(';')

    def sw(self):
        self.i += 1
        self.nr += 1
        k, s, z = f'_k{self.nr}', f'_s{self.nr}', f'_c{self.nr}'
        self.scrie(f'{s} = {self.cond()}')
        self.ia('{')
        p, caz, impl, n, d = self.i, [], None, 0, 1
        while d:                                       # intai aduna etichetele
            t = self.t[self.i]
            if t[0] == 'eof':
                self.er('lipseste }')
            if t[0] == 'op':
                d += {'{': 1, '}': -1}.get(t[1], 0)
            if d == 1 and t[1] in ('case', 'default') and t[0] == 'id':
                self.i += 1
                if t[1] == 'case':
                    caz.append(f'({self.tern()[0]},{n})')
                else:
                    impl = n
                self.ia(':')
                n += 1
                continue
            self.i += 1
        self.i = p
        self.scrie(f'{z} = 0; {k} = dict([{",".join(caz[::-1])}]).get({s},{n + 1 if impl is None else impl})')
        self.scrie('while 1:')
        self.bucle.append(('s', z))
        vechi = dict(self.loc)
        self.ind += 1
        n = 0
        while self.v != '}':
            if self.v not in ('case', 'default'):
                self.er('in switch se astepta case')
            while self.v in ('case', 'default'):
                if self.ia() == 'case':
                    self.tern()
                self.ia(':')
                n += 1
            self.scrie(f'if {k} <= {n - 1}:')
            self.ind += 1
            self.scrie('pass')
            while self.v not in ('case', 'default', '}'):
                if self.t[self.i][0] == 'eof':
                    self.er('lipseste }')
                self.instr()
            self.ind -= 1
        self.i += 1
        self.scrie('break')
        self.ind -= 1
        self.loc = vechi
        self.bucle.pop()
        q = next((b for b in reversed(self.bucle) if b[0] == 'b'), None)
        if q:
            if self.bucle[-1][0] == 's':
                self.scrie(f'if {z}: {self.bucle[-1][1]}=1; break')
            else:
                self.scrie(f'if {z}:')
                self.ind += 1
                for a in q[1]:
                    self.scrie(a)
                self.scrie('continue')
                self.ind -= 1

    def enumera(self):
        self.ia('enum')
        self.daca('class')
        if self.t[self.i][0] == 'id':
            self.enum[self.ia()] = 1
        self.ia('{')
        n = 0
        while self.v != '}':
            a = self.ia()
            if self.daca('='):
                c = self.tern()[0]
                if not re.fullmatch(r'[-\d()&+ ]+', c):
                    self.er('valoarea din enum trebuie sa fie un numar')
                n = eval(c, {'__builtins__': {}})
            self.enum_v[a] = n
            n += 1
            if not self.daca(','):
                break
        self.ia('}')
        self.ia(';')

    def program(self):
        """-> cod Python"""
        self.enum_v, self.glob_n, self.stat, self.folg = {}, set(), [], set()
        # antetele functiilor, ca sa poata fi folosite inainte de definire
        d, i = 0, 0
        T = self.t
        antet = []
        while T[i][0] != 'eof':
            if T[i][0] == 'op' and T[i][1] in '{}':
                d += 1 if T[i][1] == '{' else -1
            elif d == 0 and T[i][0] == 'id' and T[i + 1][1] == '(' and i and (T[i - 1][0] == 'id' or T[i - 1][1] == '*') and T[i][1] not in TIPURI and T[i][1] not in MODIF:
                j, e = i + 1, 0
                while T[j][0] != 'eof':
                    e += {'(': 1, ')': -1}.get(T[j][1], 0) if T[j][0] == 'op' else 0
                    j += 1
                    if e == 0:
                        break
                if T[j][1] in ('{', ';'):
                    antet.append((i, j))
            i += 1
        par = {}
        for i, j in antet:
            s = i
            while s > 0 and not (T[s - 1][0] == 'op' and T[s - 1][1] in ';}'):
                s -= 1
            self.i = s
            if T[s][1] in NESUP:
                self.er(f'"{T[s][1]}" nu este acceptat in simulator')
            r, _ = self.tip()
            n = self.ia()
            self.ia('(')
            L = []
            if self.v == 'void' and T[self.i + 1][1] == ')':
                self.i += 1
            while self.v != ')':
                t, _ = self.tip()
                a = self.ia() if T[self.i][0] == 'id' else f'_{len(L)}'
                if self.daca('['):
                    if self.v != ']':
                        self.atrib()
                    self.ia(']')
                    t = 'a:' + t
                L.append((a, t, self.conv(*self.atrib(), t) if self.daca('=') else None))
                if not self.daca(','):
                    break
            self.ia(')')
            if n in self.fun and T[j][1] == '{' and n in par:
                self.er(f'functia {n} este definita de doua ori')
            if n not in self.fun or T[j][1] == '{':
                self.fun[n] = (r, L)
            if T[j][1] == '{':
                par[n] = 1
        for n in ('setup', 'loop'):
            if n not in par:
                raise EroareCod(1, f'lipseste functia {n}()')
        self.i = 0
        incep = {self._start(T, i): (T[i][1], j) for i, j in antet}
        fn = []
        while T[self.i][0] != 'eof':
            if self.i in incep:
                n, j = incep[self.i]
                if T[j][1] == ';':
                    self.i = j + 1
                    continue
                self.i = j + 1
                r, L = self.fun[n]
                self.loc, self.ret, self.folg = {}, r, set()
                o, self.out, self.ind = self.out, [], 1
                p = [self.var_noua(a, t) for a, t, _ in L]
                while self.v != '}':
                    if T[self.i][0] == 'eof':
                        self.er(f'lipseste }} la functia {n}')
                    self.instr()
                self.i += 1
                corp, self.out, self.ind, self.loc = self.out, o, 0, None
                h = [f'def f_{n}({",".join(p)}):', '    T()'] + ([f'    global {",".join(sorted(self.folg))}'] if self.folg else [])
                if self.folg:
                    h[1], h[2] = h[2], h[1]
                fn += h + corp + ([f'    return {self.zero(r)}'] if r != 'void' else [])
            elif self.v == 'enum':
                self.enumera()
            elif self.v == ';':
                self.i += 1
            elif self.v in NESUP:
                self.er(f'"{self.v}" nu este acceptat in simulator')
            elif self.e_tip():
                self.declara(*self.tip())
            else:
                self.er(f'text neasteptat in afara functiilor: {self.v}')
        return '\n'.join(fn + self.stat + self.out) + '\n'

    @staticmethod
    def _start(T, i):
        while i > 0 and not (T[i - 1][0] == 'op' and T[i - 1][1] in ';}'):
            i -= 1
        return i


def traduce(src, fam):
    c = Traducator(src, fam).program()
    try:
        compile(c, 'schita', 'exec')
    except SyntaxError as e:
        raise EroareCod(1, f'programul nu a putut fi pregatit pentru simulare ({e.msg})') from None
    return c


# ------------------------------------------------------------------ rulare
class Oprit(BaseException):
    pass


class EroareRulare(Exception):
    pass


def _int(x):
    return int(x) if math.isfinite(x) else 0


def _div(a, b):
    if b == 0:
        raise EroareRulare('impartire la zero')
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def _mod(a, b):
    if b == 0:
        raise EroareRulare('impartire la zero (%)')
    return a - b * _div(a, b)


def _fdiv(a, b):
    if b == 0:
        return math.nan if a == 0 or a != a else math.copysign(math.inf, a)
    return a / b


def _pune(a, i, v):
    if not 0 <= i < len(a):
        raise EroareRulare(f'indice {i} in afara tabloului de {len(a)} elemente')
    a[i] = v
    return v


def _ia(a, i):
    if not 0 <= i < len(a):
        raise EroareRulare(f'indice {i} in afara tabloului de {len(a)} elemente')
    return a[i]


def _car(s, i):
    return ord(s[i]) if 0 <= i < len(s) else 0


def _real(x, n=2):
    return 'nan' if x != x else ('inf' if x > 0 else '-inf') if math.isinf(x) else f'{x:.{max(0, min(int(n), 20))}f}'


def _sir(x, t):
    return _real(x) if t == 'f' else str(int(x))


def _baza(x, b):
    x = int(x)
    if b == 10 or b < 2:
        return str(x)
    x &= 0xFFFFFFFF
    d = ''
    while True:
        d = '0123456789ABCDEF'[x % b] + d
        x //= b
        if not x:
            return d


def _txt(a):
    if isinstance(a, str):
        return a
    s = ''
    for c in a:
        if c == 0:
            break
        s += chr(c & 255)
    return s


def _sirt(s, n):
    a = [ord(c) for c in s] + [0]
    if n is not None:
        a = (a + [0] * n)[:n]
    return a


def _umple(l, n, z):
    if len(l) > n:
        raise EroareRulare('prea multe valori in lista')
    return l + [z() for _ in range(n - len(l))]


def _lim(x, a, b):
    return a if x < a else b if x > b else x


def _bit(x, b, v):
    return x | (1 << b) if v else x & ~(1 << b)


def _fmt(f, *a):
    a = list(a)

    def r(m):
        if m.group(0) == '%%':
            return '%'
        if not a:
            raise EroareRulare('printf: lipsesc argumente')
        x, c = a.pop(0), m.group(3)
        if c == 'c':
            return chr(int(x) & 255)
        if c == 's':
            return ('%' + m.group(1) + 's') % _txt(x)
        if c in 'fgeFGE':
            return ('%' + m.group(1) + c) % float(x)
        x = int(x)
        if c in 'uxX' and x < 0:
            x &= 0xFFFFFFFF
        return ('%' + m.group(1) + {'u': 'd', 'i': 'd'}.get(c, c)) % x
    return re.sub(r'%([-+ 0#]*\d*(?:\.\d+)?)(hh|h|ll|l|z)?([diuxXcsfgeFGEo%])', r, f)


def _sprintf(b, f, *a):
    s = _fmt(f, *a)
    for i, c in enumerate(s[:len(b) - 1] + '\0'):
        b[i] = ord(c)
    if len(s) >= len(b):
        raise EroareRulare(f'sprintf: textul are {len(s)} caractere si nu incape in tabloul de {len(b)}')
    return len(s)


def _nr(s, real=False):
    m = re.match(r'\s*[+-]?\d*\.?\d+' if real else r'\s*[+-]?\d+', s)
    return (float if real else int)(m.group()) if m else (0.0 if real else 0)


_S = dict(length=len, charAt=_car, substring=lambda s, a, b=None: s[max(a, 0):b], indexOf=lambda s, x, d=0: s.find(x if isinstance(x, str) else chr(x), d), lastIndexOf=lambda s, x: s.rfind(x if isinstance(x, str) else chr(x)),
          toInt=lambda s: _nr(s), toFloat=lambda s: _nr(s, True), equals=lambda s, x: int(s == x), equalsIgnoreCase=lambda s, x: int(s.lower() == x.lower()), startsWith=lambda s, x: int(s.startswith(x)),
          endsWith=lambda s, x: int(s.endswith(x)), c_str=lambda s: s, isEmpty=lambda s: int(not s), compareTo=lambda s, x: (s > x) - (s < x), trim=lambda s: s.strip(), toUpperCase=lambda s: s.upper(),
          toLowerCase=lambda s: s.lower(), replace=lambda s, a, b: s.replace(a if isinstance(a, str) else chr(a), b if isinstance(b, str) else chr(b)), remove=lambda s, a, n=None: s[:a] + ('' if n is None else s[a + n:]),
          setCharAt=lambda s, i, c: s[:i] + chr(c) + s[i + 1:] if 0 <= i < len(s) else s, reserve=lambda s, n: s)


class _Servo:
    def __init__(self, rt):
        self.rt, self.p, self.u, self.a, self.b = rt, None, 1500, 544, 2400

    def attach(self, p, a=544, b=2400):
        self.p, self.a, self.b = p, a, b
        self.rt.mod(p, 1)
        self._u()
        return 1

    def _u(self):
        if self.p is not None:
            self.rt.iese(self.p, ('p', 50.0, self.u / 20000, self.rt.t * 1e-6))

    def writeMicroseconds(self, u):
        self.u = _lim(u, self.a, self.b)
        self._u()

    def write(self, g):
        self.writeMicroseconds(g if g >= 200 else self.a + (self.b - self.a) * _lim(g, 0, 180) / 180)

    def read(self):
        return round((self.u - self.a) / (self.b - self.a) * 180)

    def detach(self):
        if self.p is not None:
            self.rt.iese(self.p, ('d', 0))
        self.p = None

    def attached(self):
        return int(self.p is not None)

    def setPeriodHertz(self, f):
        pass


class Rulare:
    """Un program pe o placa.

    Timpi in us: t = al programului, tc = al circuitului, t >= tc. Programul poate citi pinii cu cel mult
    `tol` inaintea circuitului; inainte sa schimbe un pin asteapta ca circuitul sa ajunga exact la t."""

    def __init__(self, cod_py, info, ext, scrie, tol=2e-4):
        self.info, self.ext, self.emite, self.tol = info, ext, scrie, tol * 1e6
        self.fam, self.r = info['fam'], info['ref'].lower()
        self.cod = compile(cod_py, 'schita', 'exec')
        self.sa, self.sb = threading.Semaphore(0), threading.Semaphore(0)
        self.moare = self.caz = self.schimb = False
        self.v, self.vcc = {q: 0.0 for q in info['io']}, 0.0
        self.panta = dict(self.v)                        # V/us in ultimul pas
        self.tc = 0.0
        self.treaz = 0.0                                 # pana atunci programul nu are nevoie de circuit
        self.reset(0.0)
        self.fir = threading.Thread(target=self._fir, daemon=True)
        self.fir.start()

    def reset(self, t):
        self.modp, self.nivel, self.intr, self.pend, self.canal, self.rx = {}, {}, {}, [], {}, []
        self.ln, self.t0, self.t, self.tsch, self.panda, self.rezr, self.adc_bit = 0, t, t, t, None, 8, 12 if self.fam == 'esp32' else 10
        self.nb = 0
        self.baud, self.tx = 0, 0.0
        self.ton = {}
        self.brut({(q, s): 0.0 for q in self.info['io'] for s in 'dc'})

    def brut(self, d):
        for (q, s), v in d.items():
            k = f'v{self.r}_{q}{s}'
            if k in self.ext:
                self.ext[k] = v
                self.schimb = True

    def pune(self, d):
        """schimba pini la momentul exact al programului"""
        d = {a: v for a, v in d.items() if f'v{self.r}_{a[0]}{a[1]}' in self.ext and self.ext[f'v{self.r}_{a[0]}{a[1]}'] != v}
        if d:
            self.astept(self.t)
            self.brut(d)
            self.tsch = self.t

    vv = 0.0

    # ---- firul programului
    def _fir(self):
        cost, intre = 1.0, 0.0 if self.fam == 'avr' else 3.0      # aproximari: o iteratie; trecerea dintre doua loop()

        def T():
            self.t += cost
            if self.t - self.tc > self.tol or self.pend:
                self.astept(self.t)
        g = {k: v for k, v in globals().items() if k.startswith('_') and callable(v)}
        g.update({'_s_' + k: v for k, v in _S.items()})
        g.update(rt=self, T=T, __name__='schita')
        self.sa.acquire()
        while not self.moare:
            try:
                g2 = dict(g)
                self.stare = 'ruleaza'
                exec(self.cod, g2)                      # cod generat de Traducator, nu text liber
                g2['f_setup']()
                f = g2['f_loop']
                while True:
                    f()
                    self.t += intre
                    T()
            except Oprit as e:
                if e.args:                              # caderea alimentarii: ia-o de la capat
                    self.reset(self.tc)
                    continue
                break
            except (EroareRulare, ArithmeticError, TypeError, ValueError, RecursionError, IndexError) as e:
                self.emite(('eroare', self.info['ref'], self.ln, str(e) if isinstance(e, EroareRulare) else f'eroare la rulare: {e}'))
                self.stare = 'blocat'
                while not self.moare:
                    self.treaz = math.inf
                    self.sb.release()
                    self.sa.acquire()
        self.sb.release()

    def astept(self, z):
        """lasa circuitul sa ajunga la timpul z; intreruperile se servesc pe drum"""
        while self.tc < z - 2e-3 or self.pend:
            if self.pend and not self.nb:
                f = self.pend.pop(0)
                self.nb, t = 1, self.t
                self.t = max(self.tc, min(self.t, self.tc + self.tol))
                f()
                self.nb, self.t = 0, max(t, self.t)
                continue
            if self.tc >= z - 2e-3:
                break
            self.treaz = z
            self.sb.release()
            self.sa.acquire()
            if self.moare:
                raise Oprit
            if self.caz:
                self.caz = False
                raise Oprit('alimentare')
            if self.panda and self.panda[1] is not None:
                break

    def sinc(self):
        if self.t - self.tc > self.tol or self.pend:
            self.astept(self.t)

    # ---- apelat de simulare la fiecare pas calculat (t in secunde)
    def pas(self, t, volti):
        i = self.info
        g = volti[i['gnd']]
        vcc = volti[i['vcc']] - g
        bun = vcc > i['prag']
        t0, self.tc = self.tc, t * 1e6
        for q, n in i['io'].items():
            x, y = volti[n] - g, self.v[q]
            self.v[q] = x
            self.panta[q] = abs(x - y) / max(self.tc - t0, 1e-3)
            if (x > vcc / 2) != (y > vcc / 2):
                if q in self.intr:
                    f, m = self.intr[q]
                    if (m == 1 or (m == 3) == (x > y)) and len(self.pend) < 8:
                        self.pend.append(f)
                if self.panda and self.panda[0] == q:
                    self.panda[1] = t0 + (self.tc - t0) * min(max((vcc / 2 - y) / (x - y), 0), 1)
                    self.treaz = 0
        era, self.vcc = self.vcc > i['prag'], vcc
        if not bun:
            if era:
                self.caz = True
                self.pend, self.nivel, self.modp = [], {}, {}
                self.brut({(q, 'c'): 0.0 for q in i['io']})
            self.treaz = math.inf
            return
        if not era:
            if not self.caz:
                self.t0 = self.t = self.tsch = self.tc
            self.treaz = 0
        elif abs(vcc - self.vv) > .01:                 # alimentarea s-a miscat: iesirile o urmeaza
            self.vv = vcc
            self.brut({(q, 'd'): self._volti(self.nivel[q]) for q, m in self.modp.items() if m == 1 and q in self.nivel})
            self.brut({(q, 'd'): vcc for q, m in self.modp.items() if m == 2})
        if self.tc >= self.treaz - 2e-3 or (self.pend and not self.nb):
            self.sa.release()
            self.sb.acquire()

    def urmator(self, t):
        """(timpul la care circuitul trebuie sa se opreasca, in s; s-a schimbat ceva chiar acum?)"""
        z, s = self.treaz * 1e-6, self.schimb
        self.schimb = False
        for n in list(self.nivel.values()):
            if n[0] == 'p' and n[3] is not None:
                f, d, t0 = n[1:]
                x = (t - t0) * f + 1e-9
                k = math.floor(x)
                x -= k
                s = s or x < 3e-9 or d <= x < d + 3e-9
                z = min(z, t0 + (k + (d if x < d - 2e-9 else 1 + (0 if x < 1 - 2e-9 else d))) / f)
        return z, s

    def led(self):
        q, activ = self.info['led']
        n = self.nivel.get(q)
        if self.vcc <= self.info['prag'] or self.modp.get(q, 0) != 1:
            return 0.0
        x = 0.0 if n is None else float(n[2] if n[0] == 'p' else n[1])
        return round(x if activ else 1 - x, 2)

    def opreste(self):
        self.moare = True
        self.sa.release()

    # ---- pini
    def mod(self, p, m):
        if self.modp.get(p) == m:
            return
        self.modp[p] = m
        n = self.nivel.get(p)
        self.pune({(p, 'c'): 1.0 if m == 1 else -1.0 if m > 1 else 0.0,
                   (p, 'd'): self.vcc if m == 2 else 0.0 if m == 3 or n is None else self._volti(n)})

    def _volti(self, n):
        if n[0] != 'p' or n[3] is None:
            return float(n[2] if n[0] == 'p' else n[1]) * self.vcc
        f, d, t0 = n[1:]
        return lambda t: self.vcc if ((t - t0) * f - 1e-9) % 1.0 < d else 0.0     # muchia se vede in primul pas de dupa ea

    def iese(self, p, n):
        """n: ('d', 0/1) | ('v', parte din VCC) | ('p', frecventa, umplere, t0)"""
        if self.nivel.get(p) == n:
            return
        if n[0] == 'p':
            f, d, t0 = n[1:]
            if d <= 0 or d >= 1 or f > 6000:          # peste 6 kHz: valoarea medie
                n = ('p', f, min(max(d, 0.0), 1.0), None)
        m = self.modp.get(p, 0)
        if m == 1:
            self.pune({(p, 'd'): self._volti(n)})
        self.nivel[p] = n
        if m != 1 and self.fam == 'avr' and n[0] == 'd':       # pe AVR, scrierea pe o intrare porneste rezistenta interna
            self.pune({(p, 'c'): -1.0 if n[1] else 0.0, (p, 'd'): self.vcc})

    def pinMode(self, p, m):
        self.t += 3
        self.mod(p, m)

    def digitalWrite(self, p, v):
        self.t += 4 if self.fam == 'avr' else .3
        self.iese(p, ('d', 1 if v else 0))
        self.sinc()

    def _nivel(self, p):
        x = self.v.get(p)
        if x is None:                                  # pin nelegat in schema
            n = self.nivel.get(p)
            return n[1] if self.modp.get(p) == 1 and n and n[0] == 'd' else 1 if self.modp.get(p) == 2 else 0
        return 1 if x > self.vcc * .5 else 0

    def digitalRead(self, p):
        self.t += 4 if self.fam == 'avr' else .3
        self._citit(p)
        return self._nivel(p)

    def _citit(self, p):
        """dupa o schimbare de pin, circuitul are nevoie de 2 us calculate ca sa raspunda"""
        d = self.t - self.tc
        if self.tc < self.tsch + 2 or d > self.tol or self.pend or (d > 20 and d * self.panta.get(p, 0) > .005):
            self.t = max(self.t, self.tsch + 2)
            self.astept(self.t)

    def _adc(self, p):
        if self.fam == 'avr' and p < 14:
            p += 14
        self.t += 112 if self.fam == 'avr' else 60
        self._citit(p)
        return max(self.v.get(p, 0.0), 0.0)

    def analogRead(self, p):
        ref = self.vcc if self.fam == 'avr' else 3.3
        n = (1 << self.adc_bit)
        return int(min(self._adc(p) / ref * n, n - 1))

    def analogReadMilliVolts(self, p):
        return int(min(self._adc(p), 3.3) * 1000)

    def analogReadResolution(self, n):
        self.adc_bit = _lim(n, 9, 12)

    def analogWriteResolution(self, n):
        self.rezr = _lim(n, 1, 16)

    def analogReference(self, m):
        if m != 1:
            raise EroareRulare('analogReference: este simulata doar referinta DEFAULT')

    def analogWrite(self, p, v):
        self.t += 8
        if self.fam == 'avr':
            self.mod(p, 1)
            if p in (3, 5, 6, 9, 10, 11):
                self.iese(p, ('p', 976.6 if p in (5, 6) else 490.2, _lim(v, 0, 255) / 255, 0.0))
            else:
                self.iese(p, ('d', 1 if v > 127 else 0))
        else:
            self.mod(p, 1)
            self.iese(p, ('p', 1000.0, _lim(v, 0, (1 << self.rezr) - 1) / ((1 << self.rezr) - 1), 0.0))

    def ledcSetup(self, c, f, b):
        self.canal[c] = [float(f), b, self.canal.get(c, [0, 0, None])[2]]
        return int(f)

    def ledcAttachPin(self, p, c):
        if c not in self.canal:
            raise EroareRulare('ledcAttachPin inainte de ledcSetup')
        self.canal[c][2] = p
        self.mod(p, 1)

    def ledcAttach(self, p, f, b):
        self.canal[p] = [float(f), b, p]
        self.mod(p, 1)
        return 1

    def ledcWrite(self, c, v):
        if c not in self.canal or self.canal[c][2] is None:
            raise EroareRulare('ledcWrite pe un canal neconfigurat')
        f, b, p = self.canal[c]
        self.iese(p, ('p', f, v / (1 << b), 0.0))

    def ledcDetach(self, p):
        self.canal.pop(p, None)
        self.mod(p, 0)

    def dacWrite(self, p, v):
        if p not in (25, 26):
            raise EroareRulare('dacWrite merge doar pe pinii 25 si 26')
        self.mod(p, 1)
        self.iese(p, ('v', _lim(v, 0, 255) / 255))

    def tone(self, p, f, d=0):
        self.mod(p, 1)
        self.iese(p, ('p', float(max(f, 1)), .5, self.t * 1e-6))
        self.ton[p] = self.t + d * 1000 if d else math.inf

    def noTone(self, p):
        self.ton.pop(p, None)
        self.iese(p, ('d', 0))

    # ---- timp
    def pana(self, z):
        while self.t < z:
            for p, x in list(self.ton.items()):
                if x <= self.t:
                    self.noTone(p)
            self.t = min(z, min(self.ton.values())) if self.ton else z
            self.sinc()

    def delay(self, ms):
        self.pana(self.t + max(ms, 0) * 1000)

    def delayMicroseconds(self, us):
        self.pana(self.t + max(us, 0))

    def millis(self):
        self.t += 2 if self.fam == 'avr' else 1
        self.sinc()
        return int((self.t - self.t0) / 1000) & 0xFFFFFFFF

    def micros(self):
        self.t += 3 if self.fam == 'avr' else 1
        self.sinc()
        x = int(self.t - self.t0)
        return (x // 4 * 4 if self.fam == 'avr' else x) & 0xFFFFFFFF

    def _nimic(self, *a):
        self.t += 1
    def noInterrupts(self):
        self.nb = 1

    def interrupts(self):
        self.nb = 0
    sei, cli = interrupts, noInterrupts

    def digitalPinToInterrupt(self, p):
        return p if self.fam != 'avr' else {2: 0, 3: 1}.get(p, -1)

    def attachInterrupt(self, n, f, m):
        p = n if self.fam != 'avr' else {0: 2, 1: 3}.get(n)
        if p is None:
            raise EroareRulare('intreruperi externe sunt doar pe pinii 2 si 3')
        self.intr[p] = (f, m)

    def detachInterrupt(self, n):
        self.intr.pop(n if self.fam != 'avr' else {0: 2, 1: 3}.get(n), None)

    def pulseIn(self, p, v, tmax=1000000):
        if p not in self.v:
            self.t += tmax
            self.sinc()
            return 0
        z = self.t + tmax

        def cat(x):                                    # asteapta cat timp pinul sta pe nivelul x
            self._citit(p)
            while (self._nivel(p) == 1) == x:
                self.panda = [p, None]
                self.astept(z)
                q, self.panda = self.panda[1], None
                self.t = max(self.tc, z if q is None else q)
                if q is None:
                    return None
                return q
            return self.t
        if cat(bool(v)) is None:
            return 0
        a = cat(not v)
        b = None if a is None else cat(bool(v))
        return 0 if b is None else int(round(b - a))

    def shiftOut(self, d, c, o, v):
        for i in range(8):
            self.digitalWrite(d, (v >> (i if o == 0 else 7 - i)) & 1)
            self.digitalWrite(c, 1)
            self.digitalWrite(c, 0)

    def shiftIn(self, d, c, o):
        v = 0
        for i in range(8):
            self.digitalWrite(c, 1)
            v |= self.digitalRead(d) << (i if o == 0 else 7 - i)
            self.digitalWrite(c, 0)
        return v

    # ---- matematica
    def random(self, a, b=None):
        a, b = (0, a) if b is None else (a, b)
        return a if b <= a else random.randrange(a, b)

    def randomSeed(self, s):
        random.seed(s)

    def map(self, x, a, b, c, d):
        x, a, b, c, d = map(int, (x, a, b, c, d))
        return _div((x - a) * (d - c), b - a) + c

    def __getattr__(self, n):                          # sin, cos, log ...
        if n in ('sin', 'cos', 'tan', 'atan', 'atan2', 'asin', 'acos', 'sqrt', 'exp', 'log', 'log10', 'pow', 'fmod'):
            f = getattr(math, n)

            def g(*a):
                try:
                    return f(*a)
                except (ValueError, OverflowError):
                    return math.nan
            return g
        raise AttributeError(n)

    fabs = staticmethod(abs)
    floor = staticmethod(lambda x: float(math.floor(x)))
    ceil = staticmethod(lambda x: float(math.ceil(x)))
    round = staticmethod(lambda x: int(math.floor(x + .5)) if x >= 0 else -int(math.floor(-x + .5)))
    isDigit = isdigit = staticmethod(lambda c: int(48 <= c <= 57))
    isAlpha = isalpha = staticmethod(lambda c: int(chr(c & 255).isalpha()))
    isSpace = staticmethod(lambda c: int(c in (32, 9, 10, 11, 12, 13)))
    atoi = atol = staticmethod(lambda s: _nr(s))
    atof = staticmethod(lambda s: _nr(s, True))
    strlen = staticmethod(len)
    strcmp = staticmethod(lambda a, b: (a > b) - (a < b))
    bit = staticmethod(lambda n: 1 << n)
    bitRead = staticmethod(lambda x, n: x >> n & 1)
    highByte = staticmethod(lambda x: x >> 8 & 255)
    lowByte = staticmethod(lambda x: x & 255)

    @staticmethod
    def strcpy(d, s):
        s = _txt(s)
        if len(s) >= len(d):
            raise EroareRulare('strcpy: textul nu incape in tablou')
        for i, c in enumerate(s + '\0'):
            d[i] = ord(c)

    @classmethod
    def strcat(cls, d, s):
        cls.strcpy(d, _txt(d) + _txt(s))

    # ---- seriala
    def scrie(self, s):
        if not self.baud:
            if self.baud == 0:
                self.baud = None
                self.emite(('serial', self.info['ref'], '[simulator] Lipseste Serial.begin(...); nu se transmite nimic.\n'))
            return 0
        self.t += 5 * len(s)
        c = 1e7 / self.baud                            # 10 biti / caracter; tamponul are 64 de caractere
        self.tx = max(self.tx, self.t) + c * len(s)
        self.emite(('serial', self.info['ref'], s))
        self.pana(self.tx - 64 * c)
        self.sinc()
        return len(s)

    def s_begin(self, b, *a):
        self.t += 10
        if not 50 <= b <= 5e6:
            raise EroareRulare('Serial.begin: viteza trebuie sa fie intre 50 si 5000000')
        self.baud = b

    def s_flush(self):
        self.pana(self.tx)

    def s_end(self):
        self.pana(self.tx)
        self.baud = 0

    def s_setTimeout(self, *a):
        self.t += 1

    def s_available(self):
        self.t += 1
        return len(self.rx)

    def s_read(self):
        self.t += 1
        return ord(self.rx.pop(0)) & 255 if self.rx else -1

    def s_peek(self):
        return ord(self.rx[0]) & 255 if self.rx else -1

    def _numar(self, real):
        while self.rx and not (self.rx[0].isdigit() or self.rx[0] in '-'):
            self.rx.pop(0)
        s = ''
        while self.rx and (self.rx[0].isdigit() or (self.rx[0] == '-' and not s) or (real and self.rx[0] == '.')):
            s += self.rx.pop(0)
        self.t += 1000
        return _nr(s, real)

    def s_parseInt(self):
        return self._numar(False)

    def s_parseFloat(self):
        return self._numar(True)

    def s_readString(self):
        s = ''.join(self.rx)
        self.rx.clear()
        return s

    def s_readStringUntil(self, c):
        c = c if isinstance(c, str) else chr(c)
        s = ''
        while self.rx:
            q = self.rx.pop(0)
            if q == c:
                break
            s += q
        return s


setattr(Rulare, 'yield', Rulare._nimic)
