# Randalină cu o rolă, 74 de dinți pe bară Ø35 h11

- `Randalina_1_rola_planse.pdf` - ansamblu, rolă, corp, calcul și reglaj
- `Rola_Z63_electroeroziune_1la1.dxf` - profilul rolei, scara 1:1, pentru electroeroziune cu fir
- `surse/randalina.py` - regenerează planșele și DXF-ul; calculul este în `surse/calcul.py`

Necesită Python cu `pymupdf` și `ezdxf`. Pătrunderea este calculată; se corectează după proba pe strung.

## Varianta cu rolă lată de 27 mm

- `Randalina_1_rola_27_planse.pdf` - toată randalina dintr-o singură intrare radială, știft Ø10 la 60 HRC, avans 0,01 mm/rot
- DXF-ul rolei este același; placa are 27 mm în loc de 10
- `surse/randalina_27.py` - regenerează planșele acestei variante

Forța radială este estimată la 8,7 kN (până la 11 kN). Se verifică forța admisă pe axa X a strungului înainte de probă.

Rola are fundul dintre dinți R0,25 (înainte R0,15): offsetul primei treceri trebuie să fie sub 0,25 mm, deci fir de cel mult Ø0,25.
