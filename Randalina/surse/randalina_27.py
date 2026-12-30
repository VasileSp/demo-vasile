# -*- coding: utf-8 -*-
"""Planse randalina cu rola lata de 27 mm, numai intrare radiala, stift O10 la 60 HRC (PDF A3, 4 pagini).
DXF-ul rolei este cel din randalina.py: profilul si alezajul sunt aceleasi, difera doar grosimea placii."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pymupdf as f
from math import *
from calcul import *
BW, CA = 27, .5                                               # latime rola, tesitura axiala (la 30 grade)
F_IN, H_IN, F_AV, ROT, N_ = .05, .08, .01, 5, 200             # avans la intrare pana la H_IN, avans de lucru (pe raza), rotatii pe loc, rot/min
KP, KPM, FC = 1800, 2300, 11000                               # presiune de deformare medie / maxima (MPa), forta de calcul (N)
def latime(h): return min(BW, BW - 2*CA + 2*h/tan(radians(CU)))
def forta(av, h, D0=34.92, k=KP):                             # forta radiala (N) la avansul av si patrunderea h
    Rq = R*D0/2/(R+D0/2); return sqrt(2*av*Rq)*w(h)/(pi*D0/ZP)*latime(h)*k
AICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rot = lambda p, a: (p[0]*cos(a)+p[1]*sin(a), -p[0]*sin(a)+p[1]*cos(a))      # sens orar
ro = lambda v, n=2: f'{v:.{n}f}'.replace('.', ',')

# ---------- profil inchis: varf (arc convex) + flanc + fund (arc concav) + flanc ----------
def profil():
    P = []                                                    # (x, y, bulge) parcurs orar
    bt = -tan((pi - 2*al)/4)                                  # varf: arc orar
    br = tan((pi/2)/4)                                        # fund: arc trigonometric, gol 90 grade
    P2s = rot((-P2[0], P2[1]), de)                            # simetricul lui P2 fata de axa golului
    for i in range(Z):
        a = i*de
        for (p, b) in (((-P1[0], P1[1]), bt), (P1, 0), (P2, br), (P2s, 0)):
            P.append((*rot(p, a), b))
    return P
def arcpts(p, q, b, n=8):
    if not b: return [p]
    c = dist(p, q); s = b*c/2; r = (c*c/4 + s*s)/(2*s); mx, my = (p[0]+q[0])/2, (p[1]+q[1])/2
    nx, ny = -(q[1]-p[1])/c, (q[0]-p[0])/c; ox, oy = mx+nx*(r-s), my+ny*(r-s)
    a0 = atan2(p[1]-oy, p[0]-ox); t = 4*atan(b); R_ = abs(r)
    return [(ox+R_*cos(a0+t*i/n), oy+R_*sin(a0+t*i/n)) for i in range(n)]
PR = profil()
PTS = [q for i, p in enumerate(PR) for q in arcpts(p[:2], PR[(i+1) % len(PR)][:2], p[2])]
D_AL = 10.037                                                 # mijlocul campului alezajului

# ---------- desenare ----------
K = 72/25.4; FN = 'C:/Windows/Fonts/bahnschrift.ttf'; font = f.Font(fontfile=FN); doc = f.open()
GR, SB = .5, .2
class V:                                                      # vedere: origine foaie (mm), scara
    def __init__(s, x, y, k=1): s.x, s.y, s.k = x, y, k
    def __call__(s, p): return f.Point((s.x+p[0]*s.k)*K, (297-s.y-p[1]*s.k)*K)
def foaie(t, sub):
    global pg; pg = doc.new_page(width=420*K, height=297*K); pg.insert_font(fontname='F0', fontfile=FN)
    F = V(0, 0); T(F, 14, 281, t, 6); T(F, 14, 274, sub, 3.6, col=(.3,)*3); pl(F, [(14, 270), (406, 270)], .35)
def pl(v, pts, w=GR, close=False, fill=None, dash=None, col=(0, 0, 0)):
    sh = pg.new_shape(); q = [v(p) for p in pts]
    if close: q.append(q[0])
    sh.draw_polyline(q); sh.finish(width=w*K if w else 0, color=col if w else None, fill=fill, closePath=close, dashes=dash, lineJoin=1); sh.commit()
def ci(v, c, r, w=GR, a0=0, a1=360, **k):
    n = max(12, int(abs(a1-a0)/3)); pl(v, [(c[0]+r*cos(radians(a0+(a1-a0)*i/n)), c[1]+r*sin(radians(a0+(a1-a0)*i/n))) for i in range(n+1)], w, **k)
AX = '[8 2 1.5 2] 0'; IN = '[4 2] 0'
def T(v, x, y, t, sz=3.5, al='l', rot=0, col=(0, 0, 0), bg=False):
    s = sz*K*1.05; L = font.text_length(t, s); k = {'l': 0, 'c': .5, 'r': 1}[al]*L; p = v((x, y))
    p = f.Point(p.x-k, p.y) if not rot else f.Point(p.x, p.y+k)
    if bg:
        r = f.Rect(p.x-1.5, p.y-s*.85, p.x+L+1.5, p.y+s*.2) if not rot else f.Rect(p.x-s*.85, p.y-L-1.5, p.x+s*.2, p.y+1.5)
        pg.draw_rect(r, color=None, fill=(1, 1, 1))
    pg.insert_text(p, t, fontname='F0', fontsize=s, rotate=rot, color=col)
def sag(v, p, a, l=3):                                        # sageata cu varful in p, directia a (rad)
    l /= v.k; b = l/6; q = lambda s: (p[0]-l*cos(a)-s*b*sin(a), p[1]-l*sin(a)+s*b*cos(a))
    pl(v, [p, q(1), q(-1)], 0, True, (0, 0, 0))
def cota(v, p, q, d, t, ax='h', sz=3.5, off=None):            # d = pozitia liniei de cota (coord. vederii)
    e = 1.5/v.k; i = 0 if ax == 'h' else 1
    P = (p[0], d) if i == 0 else (d, p[1]); Q = (q[0], d) if i == 0 else (d, q[1])
    if P[i] > Q[i]: P, Q, p, q = Q, P, q, p
    for a, b in ((p, P), (q, Q)):
        s = 1 if b[1-i] >= a[1-i] else -1; o = [0, 0]; o[1-i] = s*e
        if abs(b[1-i]-a[1-i]) > 1e-6: pl(v, [a, (b[0]+o[0], b[1]+o[1])], SB)
    an = 0 if i == 0 else pi/2; mic = abs(Q[i]-P[i])*v.k < 8; o = [0, 0]; o[i] = 6/v.k
    if mic:
        pl(v, [(P[0]-o[0], P[1]-o[1]), (Q[0]+o[0], Q[1]+o[1])], SB); sag(v, P, an); sag(v, Q, an+pi)
    else: pl(v, [P, Q], SB); sag(v, P, an+pi); sag(v, Q, an)
    m = ((P[0]+Q[0])/2, (P[1]+Q[1])/2) if off is None else ((off, d) if i == 0 else (d, off)); g = 1.2/v.k
    T(v, m[0], m[1]+g, t, sz, 'c') if i == 0 else T(v, m[0]-g, m[1], t, sz, 'c', 90, bg=True)
def ind(v, p, q, t, al='l', sz=3.5, r=None):                  # indicatie cu sageata spre p
    pl(v, [q, p], SB); sag(v, p, atan2(p[1]-q[1], p[0]-q[0])); s = 1 if al == 'l' else -1; L = 3/v.k
    pl(v, [q, (q[0]+s*L, q[1])], SB); T(v, q[0]+s*(L+1/v.k), q[1]-1.2/v.k, t, sz, al)
def has(v, poly, pas=2.5, gol=()):                            # hasura 45 grade, par-impar
    pas /= v.k; E = [(P[i], P[(i+1) % len(P)]) for P in (poly, *gol) for i in range(len(P))]
    u = [y-x for P in (poly, *gol) for x, y in P]; c = floor(min(u)/pas)*pas + pas/2
    while c < max(u):
        X = []
        for (x1, y1), (x2, y2) in E:
            a, b = y1-x1-c, y2-x2-c
            if (a <= 0) != (b <= 0): X.append(x1+(x2-x1)*a/(a-b))
        X.sort()
        for a, b in zip(X[::2], X[1::2]): pl(v, [(a, a+c), (b, b+c)], .13)
        c += pas
def tabel(x, y, cw, rows, h=7, sz=3.4, cap=True):
    F = V(0, 0); W = sum(cw)
    if cap: pl(F, [(x, y), (x+W, y), (x+W, y-h), (x, y-h)], 0, True, (.9, .9, .9))
    for i in range(len(rows)+1): pl(F, [(x, y-i*h), (x+W, y-i*h)], .2)
    xx = x
    for j in range(len(cw)+1):
        pl(F, [(xx, y), (xx, y-h*len(rows))], .2)
        if j < len(cw):
            for i, r in enumerate(rows): T(F, xx+2, y-i*h-h*.68, r[j], sz)
            xx += cw[j]
def note(x, y, tit, L, sz=3.6, p=6):
    F = V(0, 0); T(F, x, y, tit, 4.5); y -= p+1.5
    for l in L: T(F, x, y, l, sz); y -= p

# corp: x=0 fata furcii, creste spre coada; y=0 baza
AXX, AXY, LC, LF, HF, HC, LAT, SL, AS = 9, 25, 140, 40, 38, 25, 47, 27.07, 25
CO, YM = 30, 18.5                                            # latimea cozii, pozitia stiftului M5
def contur_corp():
    r = 5; arc = [(LF+r-r*cos(t), HC+r-r*sin(t)) for t in [i*pi/2/10 for i in range(11)]]
    return [(0, 1), (1, 0), (LC, 0), (LC, HC), *arc[::-1], (LF, HF), (1, HF), (0, HF-1)]
def contur_sus():                                             # capul 47, coada 30, racordari R5
    a, c, r = LAT/2, CO/2, 5; q = [(LF+r-r*cos(t), c+r-r*sin(t)) for t in [i*pi/20 for i in range(11)]]
    m = lambda L: [(x, -y) for x, y in L]
    return [(1, -a), (LF, -a), *m(q), (LC, -c), (LC, c), *q[::-1], (LF, a), (1, a), (0, a-1), (0, SL/2), (AS, SL/2), (AS, -SL/2), (0, -SL/2), (0, 1-a)]
r35 = patr(35.00); r92 = patr(34.92); r84 = patr(34.84)

# ===== 1. ansamblu =====
foaie('RANDALINĂ CU O ROLĂ LATĂ DE 27 - ANSAMBLU', 'Pentru bară Ø35 h11: randalină dreaptă în relief, 74 de dinți, Ø35,28 ± 0,05, lungime 27 mm, dintr-o singură intrare radială. Scara 1:1. Cote în mm.')
v = V(78, 185); xb = AXX-(R+17.46-r92['h'])
T(v, 40, 72, 'VEDERE LATERALĂ, secțiune prin fanta rolei', 4, 'c')
C = contur_corp(); pl(v, C, close=True)
pl(v, [(AS, 0), (AS, HF)]); has(v, [(AS, 0), (LC, 0), (LC, HC), (LF+5, HC), (LF+1.5, HC+1.5), (LF, HC+5), (LF, HF), (AS, HF)], 3)
pl(v, [(AXX+x, AXY+y) for x, y in PTS], .3, True, (1, 1, 1))
ci(v, (AXX, AXY), 5, GR); has(v, [(AXX+5*cos(i*pi/20), AXY+5*sin(i*pi/20)) for i in range(40)], 1.5)
ci(v, (xb, AXY), 17.46, GR)
pl(v, [(xb-21, AXY), (LC+4, AXY)], SB, dash=AX); pl(v, [(AXX, -6), (AXX, 46)], SB, dash=AX); pl(v, [(xb, 4), (xb, 46)], SB, dash=AX)
T(v, xb-1, AXY+4, 'BARA', 3.2, 'c', bg=True); T(v, xb-1, AXY-7, 'Ø35 h11', 3.2, 'c', bg=True)
def poz(v, p, q, n):
    pl(v, [p, q], SB); ci(v, p, .7, 0, close=True, fill=(0, 0, 0)); c = (q[0], q[1]+4); ci(v, c, 4, .3); T(v, c[0], c[1]-1.3, n, 4, 'c')
poz(v, (75, 15), (85, 42), '1'); poz(v, (18, 33), (26, 52), '2'); poz(v, (AXX+2, AXY+2), (44, 52), '3')
cota(v, (xb, 8), (AXX, 0), -12, ro(17.46-r92['h']+R, 1)+' (la final)', off=(xb+AXX)/2, sz=3)
cota(v, (LC, 0), (LC, AXY), LC+9, '25', 'v')
w_ = V(78, 105); T(w_, 90, 28, 'VEDERE DE SUS', 4, 'c')
h2 = LAT/2
pl(w_, contur_sus(), close=True)
pl(w_, [(LF, -h2), (LF, h2)], .3); pl(w_, [(LF+5, -CO/2), (LF+5, CO/2)], SB)
x0, x1 = AXX-R, AXX+R; b = BW/2; cr_ = CA*tan(radians(CU))
RO = [(x0, -b+CA), (x0, b-CA), (x0+cr_, b), (x1-cr_, b), (x1, b-CA), (x1, -b+CA), (x1-cr_, -b), (x0+cr_, -b)]
pl(w_, RO, .4, True, (1, 1, 1)); pl(w_, [(x0+HT, -b+.7), (x0+HT, b-.7)], SB)
for s in (-1, 1): pl(w_, [(AXX+5*s, -22.5), (AXX+5*s, 22.5)], .3, dash=IN)
pl(w_, [(AXX-5, 22.5), (AXX+5, 22.5)], .3, dash=IN); pl(w_, [(AXX-5, -22.5), (AXX+5, -22.5)], .3, dash=IN)
ci(w_, (AXX, YM), 2.5, .4); ci(w_, (AXX, YM), 2.1, SB)
pl(w_, [(-14, 0), (LC+4, 0)], SB, dash=AX); pl(w_, [(AXX, -26), (AXX, 26)], SB, dash=AX)
xs = xb+17.46
pl(w_, [(xb, -27), (xb+17.46, -27), (xb+17.46, 27), (xb, 27)], .4); pl(w_, [(xb, -30), (xb, 30)], SB, dash=AX)
T(w_, xb+7, 0, 'BARA', 3.2, 'c', 90)
poz(w_, (AXX, YM), (30, 28), '4')
tabel(14, 72, [12, 62, 14, 62, 66], [('Poz.', 'Denumire', 'Buc.', 'Material / standard', 'Observații'),
 ('1', 'Corp', '1', 'C45 (sau 42CrMo4)', 'platbandă 50 × 40, L = 145'),
 ('2', 'Rolă Z63, Ø29,71 × 27', '1', '1.2379, 58 HRC', 'electroeroziune cu fir, din DXF'),
 ('3', 'Știft cilindric 10 m6 × 45', '1', 'ISO 8734, călit, 60 HRC', 'neted, fără găuri sau canale'),
 ('4', 'Știft filetat M5 × 6', '1', 'ISO 4026', 'blochează bolțul în corp')])
n_ = H_IN/F_IN + (r92['h']-H_IN)/F_AV + ROT
note(262, 246, 'REGIM DE LUCRU (pornire)', ['Turație: 200 rot/min (circa 22 m/min).', 'Avans radial, pe rază:', '  - primii 0,08 mm: 0,05 mm/rot, ca să se prindă 74 de urme;', '  - apoi 0,01 mm/rot până la adâncime;', f'  - la final {ROT} rotații pe loc.', f'Fără avans longitudinal. Durată: circa {n_/N_*60:.0f} s.', 'Ungere: ulei abundent pe rolă și în fantă, pe bolț.', 'La montaj: pastă MoS2 pe bolț.', 'Axa rolei la înălțimea vârfurilor (25 de la bază).'])
note(262, 178, 'ORDINEA OPERAȚIILOR', ['1. Bara, încă rotundă, prin axul strungului (gaura > 36).', '2. Randalinarea se face înaintea frezării', '    porțiunilor plane de 29,6.', '3. Bacul la 20 mm de randalină, dincolo de cei 177 mm;', '    bacuri moi, bătaie maximă 0,03. Capul corpului', '    depășește rola cu 10 mm: atenție la bacuri.', '4. Se atinge bara, se notează X, apoi se intră radial.', '5. După prima rotație se numără urmele: 74.', '6. Se intră la adâncime și se fac rotațiile pe loc.', '7. Se măsoară Ø la ambele capete ale randalinei.', '8. Se retrage rola radial, cu bara în rotație.'])
note(262, 98, 'POZIȚII Z (de la capătul barei)', ['Centrul rolei: Z = -163,5, fix.', 'Randalina: de la Z = -150 la Z = -177.', f'Capetele ies teșite de la rolă (circa {ro(CA*tan(radians(CU)), 1)} mm).'])
note(262, 66, 'ATENȚIE', [f'Forța radială: circa {ro(forta(F_AV, r92["h"])/1000, 1)} kN, până la {FC/1000:.0f} kN la oțel mai dur.', 'Se verifică în cartea strungului forța admisă pe axa X.', 'Bolțul și alezajul rolei se controlează după primele', '10 piese, apoi zilnic. La urme de gripare se schimbă.'])

# ===== 2. rola =====
foaie('POZ. 2 - ROLĂ DE RANDALINAT, Z = 63', 'Material: 1.2379, tratat la 58 HRC. O bucată. Placă de 27 mm. Dantura și alezajul se taie cu fir, după fișierul Rola_Z63_electroeroziune_1la1.dxf. Cote în mm.')
v = V(82, 178, 4); T(v, 0, 20.4, 'VEDERE FRONTALĂ, scara 4:1', 4, 'c')
pl(v, PTS, .4, True); ci(v, (0, 0), D_AL/2)
pl(v, [(-17, 0), (17, 0)], SB, dash=AX); pl(v, [(0, -17), (0, 17)], SB, dash=AX)
ci(v, (0, R-.3), 1.9, SB); pl(v, [(1.55, R+.8), (5.5, 17.6)], SB); T(v, 5.8, 17.4, 'DETALIUL C', 3.8)
s = V(212, 178, 2); T(s, 0, 40.8, 'SECȚIUNE AXIALĂ, 2:1', 4, 'c')
top = [(-b, D_AL/2), (-b, R-cr_), (-b+CA, R), (b-CA, R), (b, R-cr_), (b, D_AL/2)]
for g in (1, -1):
    pl(s, [(x, g*y) for x, y in top], close=True)
    pl(s, [(-b, g*RF), (b, g*RF)], .25); has(s, [(-b, g*D_AL/2), (-b, g*RF), (b, g*RF), (b, g*D_AL/2)], 3)
pl(s, [(-b-3, 0), (b+3, 0)], SB, dash=AX)
cota(s, (b-CA, R), (b-CA, -R), b+7, 'Ø29,71 ± 0,02', 'v'); cota(s, (-b, D_AL/2), (-b, -D_AL/2), -b-6, 'Ø10 +0,030 / +0,045', 'v')
cota(s, (-b, -R+cr_), (b, -R+cr_), -R-7, '27 -0,02 / -0,05')
ind(s, (b-CA/2, R-cr_/2), (9, 21), '30° × 0,5, ambele fețe', 'r', sz=3.3)
# detaliu dinte 40:1
d = V(335, 214-0, 40); oy = R-.35; loc = lambda p: (p[0], p[1]-oy)
T(d, 0, 1.23, 'DETALIUL C - profilul dintelui, 40:1', 4, 'c')
cl = [loc(p) for p in PTS if abs(p[0]) < 1.55 and p[1] > 10]; cl.sort(key=lambda p: p[0])
pl(d, cl, .6); has(d, cl+[(cl[-1][0], -.62), (cl[0][0], -.62)], 4)
pl(d, [(0, -.62), (0, .55)], SB, dash=AX)
S_ = loc((0, Rs)); 
for g in (-1, 1): pl(d, [S_, (g*tan(al)*-.42, S_[1]+.42)], SB)
ra = .33; ci(d, S_, ra, SB, 90-degrees(al), 90+degrees(al)); T(d, 0, S_[1]+ra+.03, f'{ro(degrees(2*al), 1)}° (dinte)', 3.5, 'c', bg=True)
vR = loc((Rv*sin(de/2), Rv*cos(de/2))); G = lambda g, l: (vR[0]+l*sin(de/2+g*pi/4), vR[1]+l*cos(de/2+g*pi/4))
pl(d, [G(-1, .7), G(-1, 1.25)], SB); pl(d, [G(1, .7), G(1, 1.25)], SB)
ci(d, vR, 1.12, SB, 90-degrees(de/2)-45, 90-degrees(de/2)+45); T(d, vR[0]+.17, vR[1]+1.09, '90° (gol)', 3.5, 'c', bg=True)
ind(d, loc((-.03, R-.012)), (-1.0, .62), 'R0,08', 'r'); 
fnd = loc((RF*sin(-de/2), RF*cos(-de/2))); ind(d, fnd, (-1.15, -.75), 'R0,25', 'r')
cota(d, (0, R-oy), (fnd[0]*-1, fnd[1]), 1.68, ro(HT), 'v')
t2 = loc(rot((0, R), -de)); cota(d, t2, (0, R-oy), -.98, f'pas {ro(pi*DA/Z, 3)} (pe arc, la Ø29,71)')
tabel(262, 146, [84, 58], [('Date dantură', 'Valoare'), ('Număr de dinți', '63'), ('Diametru exterior', 'Ø29,71 ± 0,02'), ('Diametru de fund', f'Ø{ro(DF)} (rezultă)'),
 ('Pas unghiular', f'{ro(360/Z, 4)}°'), ('Abatere maximă a pasului', '0,01 mm'), ('Dinți', 'drepți, paraleli cu axa'), ('Cota la micrometru (Z impar)', f'{ro(R*(1+cos(de/2)))} ± 0,02')])
note(14, 94, 'EXECUȚIE', ['1. Placa se rectifică plan-paralel la 27 -0,02 / -0,05, Ra 0,8. Paralelismul fețelor: 0,01.',
 '2. Gaură de pornire în centru, prin electroeroziune (materialul este deja călit).',
 '3. Alezajul și dantura se taie din aceeași prindere: coaxialitate maximă 0,02 mm.',
 '4. DXF-ul conține conturul nominal al piesei; offsetul firului se dă din mașină.',
 '    Fund R0,25: offsetul primei treceri sub 0,25 (fir Ø0,25 sau mai subțire, nu Ø0,30).',
 '5. Degroșare și cel puțin trei finisări. Dinți drepți pe toți cei 27 mm: abatere maximă 0,01.',
 '6. Teșiturile 30° × 0,5 se rectifică la urmă, pe dorn.', '    Alezajul se lepuiește la Ra 0,4, iar muchiile lui se rotunjesc la R0,5 și se lustruiesc.',
 '7. Dinții nu se polizează: vârful trebuie să rămână la R0,08.'])
note(262, 82, 'DE CE NU O ROLĂ STANDARD CU PASUL 1,5', ['Circumferința barei este 109,5...110,0 mm. Împărțită la 1,5', 'dă 73,0...73,3, deci rola standard imprimă 73 de dinți.', 'Rola de aici are pasul 1,4815 la vârf și dă 73,9...74,2,', 'care se închide pe 74.', 'Z = 63 nu are divizor comun cu 74: uzura se împarte uniform.'])

# ===== 3. corp =====
foaie('POZ. 1 - CORP', 'Material: C45 sau 42CrMo4. O bucată. Toleranțe generale ISO 2768-mK. Muchii rupte 0,5 × 45°. Scara 1:1. Cote în mm.')
v = V(60, 180); T(v, 70, 70, 'VEDERE LATERALĂ', 4, 'c')
pl(v, C, close=True); pl(v, [(LF, 0), (LF, HC+5)], .4); pl(v, [(LF+5, 0), (LF+5, HC)], SB); pl(v, [(AS, 0), (AS, HF)], .3, dash=IN); ci(v, (AXX, AXY), 5)
pl(v, [(-5, AXY), (24, AXY)], SB, dash=AX); pl(v, [(AXX, -4), (AXX, 44)], SB, dash=AX)
for g in (-1, 1): pl(v, [(AXX+2.5*g, HF), (AXX+2.5*g, AXY+sqrt(25-6.25))], .25, dash=IN)
cota(v, (0, 0), (LC, 0), -26, '140'); cota(v, (0, 0), (LF, 0), -18, '40'); cota(v, (0, 0), (AXX, 0), -10, '9')
cota(v, (0, 0), (0, AXY), -10, '25 ± 0,05', 'v'); cota(v, (0, 0), (0, HF), -20, '38', 'v'); cota(v, (LC, 0), (LC, HC), LC+12, '25', 'v')
ind(v, (AXX+5*cos(.5), AXY-5*sin(.5)), (48, 12), 'Ø10 H7, străpuns'); ind(v, (AXX+2.5, HF-1), (30, 52), 'M5, până în alezajul Ø10'); ind(v, (LF+1.5, HC+1.5), (60, 38), 'R5')
w_ = V(60, 98); T(w_, 70, 32, 'VEDERE DE SUS', 4, 'c')
pl(w_, contur_sus(), close=True)
pl(w_, [(LF, -h2), (LF, h2)], .4); pl(w_, [(LF+5, -CO/2), (LF+5, CO/2)], SB)
for g in (-1, 1):
    for a, c in ((SL/2, h2), (-h2, -SL/2)): pl(w_, [(AXX+5*g, a), (AXX+5*g, c)], .3, dash=IN)
ci(w_, (AXX, YM), 2.1, .4); ci(w_, (AXX, YM), 2.5, SB, 0, 270)
pl(w_, [(-4, 0), (LC+4, 0)], SB, dash=AX); pl(w_, [(AXX, -26), (AXX, 26)], SB, dash=AX)
cota(w_, (0, -SL/2), (0, SL/2), -8, '27 +0,05 / +0,10', 'v', off=0, sz=3); cota(w_, (LC, -CO/2), (LC, CO/2), LC+12, '30', 'v')
cota(w_, (1, -h2), (1, h2), -18, '47', 'v'); cota(w_, (0, 1-h2), (AS, -SL/2), -31, '25'); cota(w_, (AXX, YM), (AXX, 0), 33, '18,5 ± 0,1', 'v', off=8, sz=3)
ind(w_, (LF+1.5, CO/2+1.5), (60, 24), 'R5, ambele părți')
note(262, 246, 'CONDIȚII', ['1. Fanta și coada, simetrice față de lățimea 47: 0,05.', '2. Alezajul Ø10 H7: perpendicular pe fețele fantei, 0,01.', '3. Alezajul Ø10 H7: paralel cu baza cozii, 0,01.', '4. Alezajul se dă la cotă dintr-o singură trecere,', '    prin ambii pereți ai furcii.', '5. Fețele fantei: Ra 1,6. Alezajul: Ra 0,8. Restul: Ra 3,2.', '6. Fanta trece prin toată înălțimea de 38.', '7. 42CrMo4 îmbunătățit la 28...32 HRC (recomandat).', '8. Brunare, după ajustare.'])
note(262, 176, 'MONTAJ', ['1. Rola intră în fantă cu joc lateral de 0,07...0,15 mm.', '2. Bolțul 10 m6 se presează ușor în corp, uns.', '3. Rola trebuie să se rotească liber (joc 0,015...0,039).', '4. Știftul M5 se strânge pe bolț, fără să iasă din corp.', '5. Se verifică cu ceasul paralelismul rolei cu axa Z:', '    maximum 0,01 pe lungimea de 27 mm.'])

# ===== 4. calcul =====
foaie('CALCUL ȘI REGLAJ', 'Pătrunderea este calculată din conservarea volumului de material și servește ca punct de pornire. Valoarea finală se corectează pe o probă.')
v = V(105, 205, 40); T(v, 0, 1.18, 'ANGRENAREA ROLEI CU BARA (desfășurată), 40:1', 4, 'c')
p = r92['p']; h = r92['h']; x = r92['x']; Y = lambda t: abs(t)
def dinte(c, lim):                                            # conturul dintelui rolei, varf in jos la -h
    o = []
    for i in range(41):
        y = lim*(i/40)**2; o.append((c+w(y)/2, -h+y))
    return [(2*c-a, y) for a, y in o[::-1]] + o
mat = []
for c in (-p, 0, p): mat += dinte(c, h+x)
mat = [(-1.5*p, x)] + mat + [(1.5*p, x)]
has(v, mat+[(1.5*p, -.75), (-1.5*p, -.75)], 4); pl(v, mat, .6)
for c in (-p, 0, p): pl(v, dinte(c, HT-.03), .35, col=(.75, .1, .1))
for c in (-p/2, p/2): 
    e = w(HT-.03)/2; pl(v, [(c-p/2+e, -h+HT-.03), (c, -h+HT), (c+p/2-e, -h+HT-.03)], .35, col=(.75, .1, .1))
pl(v, [(-1.5*p, 0), (1.5*p, 0)], .25, dash=IN); 
T(v, -1.5*p, .72, 'roșu: rola;  negru: bara;  întrerupt: suprafața inițială a barei', 3.2)
cota(v, (1.5*p, -h), (1.5*p, 0), 1.5*p+.13, ro(h), 'v', off=-h/2); cota(v, (1.5*p, 0), (1.5*p, x), 1.5*p+.32, ro(x), 'v', off=x+.2)
cota(v, (-p, -h), (0, -h), -.95, 'pas '+ro(p, 3))
F = V(0, 0)
T(F, 14, 158, 'REGLAJ ÎN FUNCȚIE DE DIAMETRUL MĂSURAT AL BAREI (țintă Ø35,28)', 4.3)
rows = [('Ø bară', 'Ridicare pe rază', 'Pătrundere pe rază', 'X față de atingere (Ø)', 'Urme la prima rotație', 'Lățimea crestei')]
for D0 in (34.84, 34.88, 34.92, 34.96, 35.00):
    r = patr(D0); rows.append((ro(D0), ro(r['x']), ro(r['h']), '-'+ro(2*r['h']), ro(D0*Z/DA, 1)+' (rezultă 74)', ro(r['crest'])))
tabel(14, 153, [24, 36, 40, 44, 46, 34], rows)
note(14, 98, 'CUM SE FACE REGLAJUL', ['1. Se măsoară bara în zona randalinei și se alege rândul din tabel.', '2. La prima piesă se intră cu 0,10 mm (pe Ø) mai puțin decât în tabel.', '3. Se măsoară peste dinți cu micrometrul: 74 este par, deci', '    creastă pe creastă, citire directă Ø35,23...35,33.', '4. Dacă Ø este mic, se mai intră câte 0,02 pe Ø, în aceleași urme.', '    Ø diferit la capete: se corectează paralelismul rolei cu axa Z.', '5. Se notează X pentru fiecare lot de bare; corecția depinde de oțel.', '6. Dacă apar 73 sau 75 de urme: se retrage rola, se mută pe o zonă', '    curată de probă, se verifică Ø barei și se reia.'])
Fo = forta(F_AV, r92['h']); Ar = Fo/KP; Wb = pi*1000/32; Ib = pi*35**4/64; aa = 20+BW/2
sg = FC*(BW/8+10/4)/Wb; sag_ = Fo*aa**3/(3*210000*Ib); inc = Fo*aa**2/(2*210000*Ib)*BW
print('F', Fo, 'Fmax', forta(F_AV, r92['h'], k=KPM), 'F intrare', forta(F_IN, H_IN), 'F la 0,03', forta(.03, r92['h']), 'sigma', sg, 'sag', sag_, 'incl', inc, 'rotatii', n_, 'L', [latime(q['h']) for q in (r84, r92, r35)])
note(262, 246, 'NUMĂRUL DE DINȚI', ['Raport: Ø rolă / Z = Ø bară mediu / 74', f'Ø rolă = 63 × 34,90 / 74 = {ro(63*34.9/74)} mm', 'Bara Ø35 h11: 34,84...35,00, adică 73,9...74,2 urme.', 'Eroarea maximă este de 0,22 pas, sub limita de 0,5,', 'deci dantura se închide pe 74.', '', 'Pasul pe piesă: π × 35,28 / 74 = 1,498 mm (cerut 1,5).'])
note(262, 192, 'FORȚE (estimare)', ['Presiune de deformare: 1800 MPa, cel mult 2300', '(marca oțelului barei nu apare în desen).', f'Suprafață de contact: {ro(Ar, 1)} mm² la 0,01 mm/rot.', f'Forța radială: circa {ro(Fo/1000, 1)} kN. Calcul de rezistență la {FC/1000:.0f} kN.', f'Bolț Ø10, 60 HRC, încovoiere: {sg:.0f} MPa (curge la circa 2000).', f'Bolț Ø10, forfecare: {FC/(2*pi*25):.0f} MPa.', f'Presiune rolă-bolț: {FC/270:.0f} MPa medie, circa 130 la margini.', f'Bara, la bacul pus la 20 mm: săgeată {ro(sag_, 3)},', f'înclinare {ro(inc, 3)} pe 27 mm, redusă de rotațiile pe loc.', f'La 0,03 mm/rot forța ar fi {forta(.03, r92["h"])/1000:.0f} kN: nu se mărește avansul.'])
note(262, 118, 'ÎNĂLȚIMEA DINTELUI', [f'Dintele rolei: {ro(HT)} mm.', f'Necesar la bara nominală (34,92): {ro(r92["h"]+r92["x"])} mm.', f'Necesar în cazul extrem (bara 34,84, Ø35,33): {ro(patr(34.84, 35.33)["tot"])} mm.', 'Fundul rolei nu atinge crestele, deci Ø35,28 se reglează', 'numai din pătrundere.', 'Randalina nu iese cu vârfuri ascuțite: la o ridicare de', '0,28 pe diametru, crestele rămân late de 0,4...0,6 mm.'])
doc.subset_fonts(); doc.save(os.path.join(AICI, 'Randalina_1_rola_27_planse.pdf'), garbage=4, deflate=True)
if len(sys.argv) > 1:
    for i, q in enumerate(doc): q.get_pixmap(dpi=125).save(f'{sys.argv[1]}/r{i+1}.png')
# verificare: DXF-ul comun se potriveste cu rola din planse
import ezdxf
from ezdxf import path
m = ezdxf.readfile(os.path.join(AICI, 'Rola_Z63_electroeroziune_1la1.dxf')).modelspace(); e = m.query('LWPOLYLINE')[0]
q = [hypot(a.x, a.y) for a in path.make_path(e).flattening(.0005)]
print('DXF inchis', e.closed, 'varfuri', len(e), 'Dmax', 2*max(q), 'Dmin', 2*min(q), 'asteptat', DA, DF, 'alezaj', 2*m.query('CIRCLE')[0].dxf.radius)
