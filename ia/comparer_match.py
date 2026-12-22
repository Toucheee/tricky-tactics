"""Vérifie que Rust (moteur/src/jeu.rs) suit les mêmes règles de match que match.py et vue.py.

python comparer_match.py [nombre de matchs]
"""

import multiprocessing
import random
import sys

import monde
import moteur
import vue

REGLES = moteur.regles(monde.STATS, monde.COUTS, monde.PLATEAU, vue.DECK)


def un_match(graine):
    """Un match de décisions au hasard. Rend le nombre de vues comparées, ou l'endroit du désaccord."""
    h = random.Random(graine)
    m = monde.nouveau_match(h.randrange)
    ordres, attendu = [], []

    def main(camp):
        ordres.extend([1, camp] + [255 if n is None else vue.NOMS.index(n) for n in m.joueurs[camp].main])

    main(0)
    main(1)
    while not m.fini():
        for camp in (0, 1):
            for _ in range(h.randint(1, 25)):
                ok = vue.permises(m, camp)
                ordres.extend([3, camp])
                attendu.append([float(v) for v in vue.voir(m, camp)] + [float(v) for v in ok])
                a = h.choice([i for i, v in enumerate(ok) if v and i != vue.PRET] or [vue.PRET])
                vue.jouer(m, camp, a)
                ordres.extend([0, camp, a])
                if a == vue.RELANCER:
                    main(camp)
            vue.jouer(m, camp, vue.PRET)
            ordres.extend([0, camp, vue.PRET])
        m.combattre()
        ordres.extend([2, m.premier])
        main(0)
        main(1)
    vu = moteur.rejouer(REGLES, ordres, 532 * len(attendu))
    for n, ligne in enumerate(attendu):
        for i, v in enumerate(ligne):
            if abs(v - vu[n * 532 + i]) > 1e-6:
                return f"graine {graine}, vue {n}, nombre {i} : {v} en Python, {vu[n * 532 + i]} en Rust"
    return len(attendu)


if __name__ == "__main__":
    nombre = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    with multiprocessing.Pool(8) as groupe:
        resultats = groupe.map(un_match, range(nombre), 20)
    faux = [r for r in resultats if isinstance(r, str)]
    print(f"{nombre - len(faux)} matchs identiques sur {nombre}, {sum(r for r in resultats if not isinstance(r, str))} vues comparées")
    print("\n".join(faux[:5]))
