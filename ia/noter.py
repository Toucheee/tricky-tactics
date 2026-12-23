"""Kregg note tes manches, comme un moteur d'échecs : combien de chances de gagner le match tu as laissées passer.

    python noter.py            toutes les manches des matchs rangés dans resultats/mes-matchs

Pour chaque manche, il compare trois plans, avec les cartes que tu avais après ta dernière relance :
ce que tu as joué, tes achats mieux placés, et le meilleur plan qu'il trouve. Il les note tous les trois contre
les mêmes équipes adverses imaginées, sans regarder celle qui t'attendait vraiment. Il juge donc ta décision,
pas le résultat du combat.
"""

import random
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import examen
import monde
import moteur
import reflexion
import revue
import tous

REGLAGES = (32, 240, 200)     # équipes imaginées pour chercher, plans essayés, équipes neuves pour noter


def noter(ia, note, numero, carte, graine, reglages=REGLAGES):
    """Les trois plans de cette manche (voir reflexion.lire_jugement)."""
    ia.nouveau_match(carte, [note["toi"], note["kregg"]], 0)
    m = revue.avant_manche(note, numero, monde.STATS, monde.COUTS, carte, random.Random(graine).randrange)
    debut = revue.rejouer_gestes(m, note["manches"][numero])
    vraie = [u for u in note["manches"][numero]["equipes"] if u["camp"] == 0]
    cle = lambda l: sorted((u["nom"], u["x"], u["y"], tuple(u["tiers"]), u["gear"] or "") for u in l)
    assert cle(vraie) == cle(m.equipe(0)), "les gestes ne redonnent pas l'équipe du combat"
    nombres = reflexion.situation(debut, 0) + reflexion.joueur_en_nombres(m, 0)
    return reflexion.lire_jugement(ia.juger(nombres, *reglages, graine), m.joueurs[0].deck)


def toutes(fichier="cerveau.bin", graines=(1,), fils=4, reglages=REGLAGES):
    """Rend [(match, manche, gagnée par toi, [les plans, pour chaque graine])]."""
    poids, regles = np.fromfile(tous.DOSSIER / fichier, "<f4"), tous.regles().tolist()
    cartes = monde.stockage.lire_json("cartes.json", {})

    def une(k):
        i, note, n = k
        ia = moteur.Ia(regles, poids)
        return i + 1, n + 1, note["manches"][n]["gagnant"] == 0, [noter(ia, note, n, cartes[note["carte"]], g, reglages) for g in graines]
    questions = [(i, note, n) for i, note in enumerate(examen.mes_matchs()) for n in range(len(note["manches"]))]
    with ThreadPoolExecutor(fils) as equipe:
        return list(equipe.map(une, questions))


if __name__ == "__main__":
    for match, manche, gagnee, essais in toutes(graines=(1, 2)):
        print(f"match {match} manche {manche} {'gagnée' if gagnee else 'perdue'} : " + "   ".join(
            f"{p[0]['chances']:.0%}, mieux placé {p[1]['gain']:+.1%} ± {p[1]['hasard']:.1%}, meilleur {p[2]['gain']:+.1%} ± {p[2]['hasard']:.1%}" for p in essais))
