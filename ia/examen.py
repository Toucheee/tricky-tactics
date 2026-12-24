"""L'examen de Kregg : il rejoue les manches de tes matchs contre lui, face à tes vraies équipes.

    python examen.py                         le cerveau du site (resultats/tous/cerveau.bin)
    python examen.py version-0143.bin ...    d'autres cerveaux de resultats/tous
    python examen.py --reflechit ...         en réfléchissant (plus lent), au lieu de l'instinct
    python examen.py --reglages=6,3,1,1,0,1    en réfléchissant avec ces réglages : finalistes, malins, prévoit, logique, marge, polit

Mets les fichiers téléchargés sur « Jouer contre Kregg » dans ia/resultats/mes-matchs/. Avant chaque manche, il
reçoit la situation du vrai match, avec des cartes tirées au hasard, et ne sait pas ce que tu vas poser. La note
est la part des combats gagnés contre l'équipe que tu as vraiment jouée. Elle sert à comparer deux versions :
ce sont quelques manches seulement, donc les matchs entre versions comptent plus.
"""

import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import monde
import moteur
import reflexion
import revue
import tous

MATCHS = Path(__file__).parent / "resultats" / "mes-matchs"
TIRAGES = 60                  # mains de cartes essayées pour chaque manche
REFLEXION = (16, 80, 2)


def mes_matchs():
    """Tous les matchs des fichiers, sans doublon, avec leur numéro."""
    vus = {}
    for fichier in sorted(MATCHS.glob("*.json")):
        for note in json.loads(fichier.read_text(encoding="utf-8")):
            vus[note["date"]] = note
    return [vus[date] for date in sorted(vus)]


def manche(ia, note, numero, carte, reglages, tirages):
    """La part des combats que Kregg gagne à cette manche."""
    hasard = random.Random(1000 + numero)
    ia.nouveau_match(carte, [note["toi"], note["kregg"]])
    moi = [u for u in note["manches"][numero]["equipes"] if u["camp"] == 0]
    points = 0
    for t in range(tirages):
        m = revue.avant_manche(note, numero, monde.STATS, monde.COUTS, carte, hasard.randrange)
        etapes = reflexion.lire_etapes(ia.reflechir(reflexion.situation(m, 1), *reglages, t), m.joueurs[1].deck)
        reflexion.appliquer(m, 1, etapes)
        points += sum(moteur.combattre(monde.STATS, moi + m.equipe(1), carte, 1, premier)["gagnant"] == 1 for premier in (0, 1))
    return points / tirages / 2


def examen(fichier, reglages=(0, 0, 0), tirages=TIRAGES, fils=4, plus=()):
    """Rend [(match, manche, Kregg l'avait gagnée, sa part de combats gagnés)]."""
    poids, regles = np.fromfile(fichier, "<f4"), tous.regles().tolist()
    cartes = monde.stockage.lire_json("cartes.json", {})
    def une(k):
        i, note, n = k
        ia = moteur.Ia(regles, poids)
        ia.regler(*plus)
        r = manche(ia, note, n, cartes[note["carte"]], reglages, tirages)
        return i + 1, n + 1, note["manches"][n]["gagnant"] == 1, r
    questions = [(i, note, n) for i, note in enumerate(mes_matchs()) for n in range(len(note["manches"]))]
    with ThreadPoolExecutor(fils) as equipe:
        return list(equipe.map(une, questions))


if __name__ == "__main__":
    noms = [a for a in sys.argv[1:] if not a.startswith("--")] or ["cerveau.bin"]
    plus = [tuple(map(int, a.split("=")[1].split(","))) for a in sys.argv if a.startswith("--reglages=")]
    reflechit = "--reflechit" in sys.argv or bool(plus)
    for nom in noms:
        r = examen(tous.DOSSIER / nom, REFLEXION if reflechit else (0, 0, 0), 12 if reflechit else TIRAGES, plus=plus[0] if plus else ())
        ratees = [x[3] for x in r if not x[2]]
        print(f"{nom} : {np.mean([x[3] for x in r]):.0%} des combats, et {np.mean(ratees):.0%} sur les {len(ratees)} manches qu'il avait perdues")
        for i in sorted({x[0] for x in r}):
            print(f"   match {i} : " + "  ".join(f"m{x[1]} {'gagnée' if x[2] else 'perdue'} {x[3]:.0%}" for x in r if x[0] == i))
