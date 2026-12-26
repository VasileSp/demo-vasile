"""Felurile de goluri si tabelul filetelor metrice normale (pas mare)."""

# M: (pasul, burghiul pentru filet) [mm]
FILETE = {3: (0.5, 2.5), 4: (0.7, 3.3), 5: (0.8, 4.2), 6: (1.0, 5.0), 8: (1.25, 6.8), 10: (1.5, 8.5),
          12: (1.75, 10.2), 14: (2.0, 12.0), 16: (2.0, 14.0), 18: (2.5, 15.5), 20: (2.5, 17.5), 22: (2.5, 19.5)}

# "simplu": drept sau conic, orice forma; "stanta": portiune dreapta, apoi aceeasi forma largita pe unghi, pana jos;
# "stift": cilindru pana jos; "surub": gaura la diametrul burghiului pentru filetul M
FELURI = {"simplu": "Drept sau conic", "stanta": "Gaura de stanta", "stift": "Gaura de stift",
          "surub": "Gaura de surub (filet)"}
NUMAI_CERC = {"stift", "surub"}


def filet_apropiat(d):
    """Filetul cel mai potrivit pentru un cerc desenat cu diametrul d (nominal sau burghiu)."""
    return min(FILETE, key=lambda m: min(abs(d - m), abs(d - FILETE[m][1])))
