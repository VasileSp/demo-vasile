"""Felurile de goluri si tabelele pentru suruburi cu filet metric normal (pas mare)."""

# M: (pasul, burghiul pentru filet) [mm]
FILETE = {3: (0.5, 2.5), 4: (0.7, 3.3), 5: (0.8, 4.2), 6: (1.0, 5.0), 8: (1.25, 6.8), 10: (1.5, 8.5),
          12: (1.75, 10.2), 14: (2.0, 12.0), 16: (2.0, 14.0), 18: (2.5, 15.5), 20: (2.5, 17.5), 22: (2.5, 19.5)}
# M: gaura de trecere, seria mijlocie ISO 273 [mm]
TRECERE = {3: 3.4, 4: 4.5, 5: 5.5, 6: 6.6, 8: 9.0, 10: 11.0, 12: 13.5, 14: 15.5, 16: 17.5, 18: 20.0, 20: 22.0, 22: 24.0}
# M: (diametrul, adancimea) lamajului pentru cap imbus ISO 4762, capul ingropat [mm]; dupa tabelul din JIS B 1176
LAMAJ = {3: (6.5, 3.3), 4: (8.0, 4.4), 5: (9.5, 5.4), 6: (11.0, 6.5), 8: (14.0, 8.6), 10: (17.5, 10.8),
         12: (20.0, 13.0), 14: (23.0, 15.2), 16: (26.0, 17.5), 18: (29.0, 19.5), 20: (32.0, 21.5), 22: (35.0, 23.5)}

# "simplu": drept sau conic, orice forma; "stanta": portiune dreapta, apoi aceeasi forma largita pe unghi, pana jos;
# "stift": cilindru pana jos; "surub": vezi SURUB
FELURI = {"simplu": "Drept sau conic", "stanta": "Gaura de stanta", "stift": "Gaura de stift",
          "surub": "Gaura de surub"}
NUMAI_CERC = {"stift", "surub"}
SURUB = {"tarod": "Pentru tarod (filet)", "trecere": "De trecere", "lamaj": "De trecere, cu lamaj"}

# meniul Gauri - cod: (textul, felul golului, varianta gaurii de surub)
MENIU = {"simplu": ("Gaura simpla", "simplu", None), "stift": ("Gaura de stift", "stift", None),
         "tarod": ("Gaura de surub, pentru tarod", "surub", "tarod"),
         "trecere": ("Gaura de surub, de trecere", "surub", "trecere"),
         "lamaj": ("Gaura de surub, cu lamaj", "surub", "lamaj"),
         "stanta": ("Gaura de stanta, rotunda", "stanta", None)}


def filet_apropiat(d, surub="tarod"):
    """Filetul cel mai potrivit pentru un cerc desenat cu diametrul d: nominal, burghiu, trecere sau lamaj."""
    def cote(m):
        return {"tarod": (m, FILETE[m][1]), "trecere": (TRECERE[m], m),
                "lamaj": (TRECERE[m], LAMAJ[m][0], m)}[surub]
    return min(FILETE, key=lambda m: min(abs(d - x) + 1e-3 * k for k, x in enumerate(cote(m))))
