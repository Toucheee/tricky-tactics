"""Joue les mêmes combats avec combat.py et avec Rust, et montre les différences.

python moteur/comparer.py [nombre de combats] [première graine]
"""

import collections
import json
import multiprocessing
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import combat     # noqa: E402
import moteur     # noqa: E402
import stockage   # noqa: E402

STATS = stockage.charger()["tricksters"]
CARTES = stockage.lire_json("cartes.json", {})


def tirage(graine):
    """Un combat au hasard : carte, de 1 à 7 unités par camp, améliorations, Gears."""
    h = random.Random(graine)
    carte = CARTES[h.choice(sorted(CARTES))]
    equipes = []
    for camp in (0, 1):
        cases = [(x, y) for y in (range(4, 8) if camp == 0 else range(4)) for x in range(5)
                 if carte[y][x] not in combat.BLOQUE_PASSAGE]
        nombre = min(h.randint(1, 7), len(cases))
        for nom, (x, y) in zip(h.sample(sorted(STATS), nombre), h.sample(cases, nombre)):
            equipes.append({"nom": nom, "camp": camp, "x": x, "y": y,
                            "tiers": sorted(h.sample([1, 2, 3], h.randint(0, 3))),
                            "gear": h.choice(moteur.GEARS)})
    return equipes, carte, h.choice((1, -1)), h.randrange(2)


def comparer(graine):
    """None si tout est pareil, sinon les deux résultats."""
    equipes, carte, cote, premier = tirage(graine)
    c = combat.Combat(STATS, equipes, carte, cote, premier, False)
    try:
        gagnant = c.jouer()
    except Exception as erreur:
        return graine, "erreur de combat.py : " + repr(erreur), equipes
    garder = ("camp", "pv", "pv_max", "inflige", "recu", "soigne", "eliminations")
    attendu = {"gagnant": gagnant, "duree": c.t, "evenements": c.ordre,
               "unites": [{cle: u[cle] for cle in garder} for u in c.bilan()]}
    vu = moteur.combattre(STATS, equipes, carte, cote, premier)
    return None if vu == attendu else (graine, attendu, vu, equipes)


if __name__ == "__main__":
    nombre, debut = [int(v) for v in sys.argv[1:]] + [10000, 0][len(sys.argv) - 1:]
    t = time.time()
    with multiprocessing.Pool(10) as groupe:
        faux = [f for f in groupe.imap_unordered(comparer, range(debut, debut + nombre), 50) if f]
    print(f"{nombre - len(faux)} combats identiques sur {nombre} ({time.time() - t:.0f} s)")
    fautifs = collections.Counter(u["nom"] for f in faux for u in f[-1])
    print("Unités les plus présentes dans les écarts :", fautifs.most_common(6))
    for f in sorted(faux, key=lambda f: len(f[-1]))[:3]:
        print(json.dumps(f, ensure_ascii=False)[:1800])
