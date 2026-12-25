"""Le grand tournoi : toutes les versions sauvegardées de Kregg s'affrontent, à l'instinct (sans réfléchir).

    python ia/tournoi.py                 tous les duels, 1000 parties chacun (reprend là où il s'était arrêté)
    python ia/tournoi.py --tours 10      s'arrête après 10 tours : à chaque tour, chaque version joue un duel
    python ia/tournoi.py --une-sur 10    seulement une version sur dix (et la dernière de chaque dossier, et celle du site)
    python ia/tournoi.py --bilan         ne joue rien : affiche le tableau et le classement des duels déjà joués

Les côtés alternent : les parties vont par deux, mêmes decks et même carte, mais les deux versions échangent leur place.
Ctrl+C l'arrête sans rien perdre. Résultats dans ia/resultats/tournoi : duels.txt, tableau.csv et classement.csv.
Pour repartir de zéro (par exemple si les règles du jeu ont changé), vider ce dossier.
"""

import argparse
import csv
import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from itertools import combinations
from pathlib import Path

ICI = Path(__file__).parent
RESULTATS = ICI / "resultats"
DOSSIER = RESULTATS / "tournoi"
DUELS = DOSSIER / "duels.txt"                 # une ligne par duel : version A, version B, parties, points de A
SITE = ICI.parent / "static" / "ia" / "cerveau.bin"
FILS_PAR_DUEL = 3                             # mesuré : plusieurs duels à la fois sur 3 cœurs chacun, c'est le plus rapide
AFFICHEES = 16                                # versions montrées dans le tableau à l'écran ; tableau.csv les a toutes


def trouver_versions():
    """Toutes les versions qui savent jouer avec les 24 unités : {empreinte: (nom, fichier)}. Les copies ne comptent qu'une fois."""
    dossiers = [RESULTATS / "tous", RESULTATS / "imitation"] + sorted((RESULTATS / "styles").glob("*/")) + sorted((RESULTATS / "essais").glob("*/"))
    versions = {}
    for dossier in dossiers:
        for fichier in sorted(dossier.glob("version-*.bin")):
            octets = fichier.read_bytes()
            numero = f"v{int(fichier.stem[8:])}"
            nom = numero if dossier.name == "tous" else f"{dossier.name} {numero}"
            if SITE.read_bytes().startswith(octets):
                nom += " (site)"
            versions.setdefault(hashlib.sha1(octets).hexdigest()[:12], (nom, fichier))
    return versions


def une_sur(versions, combien):
    """Une version sur « combien » dans chaque dossier, et toujours la dernière et celle du site."""
    par_dossier = {}
    for cle, (_, fichier) in versions.items():
        par_dossier.setdefault(fichier.parent, []).append(cle)
    gardees = {cle for cles in par_dossier.values() for cle in cles[::combien] + cles[-1:]}
    return {cle: v for cle, v in versions.items() if cle in gardees or "(site)" in v[0]}


def calendrier(cles):
    """Les duels, tour par tour, comme dans un championnat : à chaque tour, tout le monde joue une fois.
    Même arrêté en route, le tournoi a donc vu chaque version autant que les autres."""
    cercle = sorted(cles)
    random.Random(1).shuffle(cercle)
    if len(cercle) % 2:
        cercle.append(None)                   # celui qui tombe sur None se repose
    for _ in range(len(cercle) - 1):
        moitie = len(cercle) // 2
        yield [tuple(sorted(p)) for p in zip(cercle[:moitie], reversed(cercle[moitie:])) if None not in p]
        cercle.insert(1, cercle.pop())        # le premier reste, les autres tournent


def lire_duels():
    """{(A, B): (parties, points de A)}. Une égalité vaut un demi-point."""
    if not DUELS.exists():
        return {}
    lignes = [ligne.split() for ligne in DUELS.read_text(encoding="utf-8").splitlines()]
    return {(a, b): (int(n), float(points)) for a, b, n, points in (x for x in lignes if len(x) == 4)}


def duel(arene, regles, versions, a, b, parties, fils):
    """Joue un duel. Rend les points de A."""
    graine = int(hashlib.sha1(f"{a}{b}".encode()).hexdigest()[:7], 16)
    # « ~ » : à l'instinct, en variant ses coups comme pendant l'entraînement.
    commande = [str(arene), str(regles), str(parties), str(graine), f"{versions[a][1]}~", f"{versions[b][1]}~"]
    r = subprocess.run(commande, capture_output=True, text=True, check=True, env={**os.environ, "FILS": str(fils), "META": "0"},
                       creationflags=getattr(subprocess, "NORMAL_PRIORITY_CLASS", 0))     # priorité moyenne
    return json.loads(r.stdout)["gagnes"] * parties


def jouer(versions, parties, fils, paires):
    """Joue ceux de ces duels qui manquent. Rend le nombre de parties jouées et le temps passé."""
    DOSSIER.mkdir(parents=True, exist_ok=True)
    # Des copies du moteur et des règles : tous les duels du tournoi se jouent ainsi avec le même simulateur.
    arene, regles = DOSSIER / "arene.exe", DOSSIER / "regles.bin"
    if not arene.exists():
        shutil.copy(ICI.parent / "moteur" / "target" / "release" / "arene.exe", arene)
        shutil.copy(RESULTATS / "avance" / "regles.bin", regles)
    faits = {paire for paire, (n, _) in lire_duels().items() if n >= parties}
    a_jouer = [p for p in paires if p not in faits]
    print(f"{len(versions)} versions, {len(a_jouer)} duels de {parties} parties à jouer sur {fils} cœurs", flush=True)
    ensemble, chacun = max(1, round(fils / FILS_PAR_DUEL)), min(fils, FILS_PAR_DUEL)
    debut, joues, dernier = time.time(), 0, time.time()
    suite, en_cours = iter(a_jouer), {}
    with ThreadPoolExecutor(ensemble) as equipe, DUELS.open("a", encoding="utf-8") as fichier:
        try:
            while True:
                while len(en_cours) < ensemble and (p := next(suite, None)):
                    en_cours[equipe.submit(duel, arene, regles, versions, *p, parties, chacun)] = p
                if not en_cours:
                    break
                for fini in wait(en_cours, return_when=FIRST_COMPLETED).done:
                    a, b = en_cours.pop(fini)
                    fichier.write(f"{a} {b} {parties} {fini.result():.1f}\n")
                    fichier.flush()
                    joues += 1
                if time.time() - dernier > 60:
                    dernier = time.time()
                    vitesse = joues * parties / (dernier - debut)
                    print(f"{joues}/{len(a_jouer)} duels | {vitesse:.0f} parties/s | encore {(len(a_jouer) - joues) * parties / vitesse / 60:.0f} min", flush=True)
        except KeyboardInterrupt:
            print("arrêté : relance la même commande pour continuer")
    return joues * parties, time.time() - debut


def classer(duels):
    """Le classement Elo : 200 points de plus = environ 76 % de victoires. Rend {version: (Elo, marge à 95 %)}, moyenne 0."""
    rivaux = {}
    for (a, b), (n, points) in duels.items():
        rivaux.setdefault(a, []).append((b, n, points))
        rivaux.setdefault(b, []).append((a, n, n - points))
    elo, pente = dict.fromkeys(rivaux, 0.0), math.log(10) / 400
    for _ in range(500):                      # on ajuste jusqu'à ce que les Elo expliquent tous les résultats
        pas = {}
        for a, liste in rivaux.items():
            ecart = poids = 0.0
            for b, n, points in liste:
                p = 1 / (1 + 10 ** ((elo[b] - elo[a]) / 400))
                ecart += points - n * p
                poids += n * p * (1 - p)
            pas[a] = 0.7 * max(-100, min(100, ecart / (poids * pente)))
        moyenne = sum(pas.values()) / len(pas)
        for a in elo:
            elo[a] += pas[a] - moyenne
        if max(map(abs, pas.values())) < 0.01:
            break
    marges = {}
    for a, liste in rivaux.items():
        chances = [(n, 1 / (1 + 10 ** ((elo[b] - elo[a]) / 400))) for b, n, _ in liste]
        marges[a] = 1.96 / (pente * math.sqrt(sum(n * p * (1 - p) for n, p in chances)))
    return {a: (elo[a], marges[a]) for a in elo}


def choisir_montrees(versions, elo):
    """Les versions du tableau à l'écran : du premier au dernier du classement, à intervalles réguliers, et celle du site."""
    ordre = sorted(elo, key=lambda c: -elo[c][0])
    combien = min(AFFICHEES, len(ordre))
    choisies = {ordre[round(i * (len(ordre) - 1) / max(1, combien - 1))] for i in range(combien)}
    return [c for c in ordre if c in choisies or "(site)" in versions[c][0]]


def bilan(versions, montrees):
    """Affiche le classement et le tableau des victoires, et range les tableaux complets dans des fichiers."""
    duels = {p: d for p, d in lire_duels().items() if p[0] in versions and p[1] in versions}
    if not duels:
        print("aucun duel joué")
        return
    notes = classer(duels)
    site = next((c for c in notes if "(site)" in versions[c][0]), None)
    zero = notes[site][0] if site else 0.0     # le Kregg du site sert de repère : 0
    ordre = sorted(notes, key=lambda c: -notes[c][0])
    nom = {c: versions[c][0] for c in ordre}
    part = {}                                  # la part de victoires de chacun contre chacun
    total = {c: [0, 0.0] for c in ordre}
    for (a, b), (n, points) in duels.items():
        for x, y, v in ((a, b, points), (b, a, n - points)):
            part[x, y] = v / n
            total[x][0] += n
            total[x][1] += v

    print(f"\nCLASSEMENT ELO ({'le Kregg du site = 0' if site else 'moyenne = 0'})\n{'':>4} {'version':<40}{'Elo':>6}{'marge':>7}{'victoires':>12}{'parties':>10}{'part':>8}")
    lignes = [(i, nom[c], round(notes[c][0] - zero), round(notes[c][1], 1), total[c][1], total[c][0], total[c][1] / total[c][0]) for i, c in enumerate(ordre, 1)]
    for i, n, elo, marge, gagnes, joues, p in lignes:
        print(f"{i:>4} {n:<40}{elo:>+6}{'±' + str(round(marge)):>7}{gagnes:>12.0f}{joues:>10}{p:>8.1%}")
    with (DOSSIER / "classement.csv").open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f, delimiter=";").writerows([("rang", "version", "elo", "marge", "victoires", "parties", "part")] + lignes)

    with (DOSSIER / "tableau.csv").open("w", encoding="utf-8-sig", newline="") as f:
        lignes = [[nom[a]] + [f"{part[a, b]:.3f}" if (a, b) in part else "" for b in ordre] for a in ordre]
        csv.writer(f, delimiter=";").writerows([["victoires de la ligne contre la colonne"] + [nom[c] for c in ordre]] + lignes)

    montrees = [c for c in ordre if c in montrees]
    combien = len(montrees)
    print(f"\nTABLEAU DES VICTOIRES (% gagnés par la ligne contre la colonne ; {combien} versions sur {len(ordre)}, toutes dans tableau.csv)")
    print(" " * 45 + "".join(f"{i:>5}" for i in range(1, combien + 1)))
    for i, a in enumerate(montrees, 1):
        print(f"{i:>4} {nom[a]:<40}" + "".join("    =" if a == b else f"{part[a, b] * 100:>5.0f}" if (a, b) in part else "    ." for b in montrees))
    print(f"\n{len(duels)} duels joués sur {len(versions) * (len(versions) - 1) // 2}. « . » : duel pas encore joué. Une égalité compte une demi-victoire.")


if __name__ == "__main__":
    lecteur = argparse.ArgumentParser(description="Toutes les versions de Kregg s'affrontent.")
    lecteur.add_argument("--parties", type=int, default=1000, help="parties par duel (un nombre pair, pour alterner les côtés)")
    lecteur.add_argument("--fils", type=int, default=max(1, (os.cpu_count() or 2) - 1), help="cœurs utilisés")
    lecteur.add_argument("--tours", type=int, default=0, help="s'arrête après ce nombre de tours (0 : tous)")
    lecteur.add_argument("--une-sur", type=int, default=1, help="ne garde qu'une version sur N")
    lecteur.add_argument("--bilan", action="store_true", help="affiche les résultats sans jouer")
    choix = lecteur.parse_args()
    toutes = une_sur(trouver_versions(), max(1, choix.une_sur))
    parties, taille = [0, 0.0], choix.parties + choix.parties % 2

    def lancer(paires):
        for i, v in enumerate(jouer(toutes, taille, choix.fils, paires)):
            parties[i] += v

    if not choix.bilan:
        lancer([p for i, tour in enumerate(calendrier(toutes)) if not choix.tours or i < choix.tours for p in tour])
    connus = {p: d for p, d in lire_duels().items() if p[0] in toutes and p[1] in toutes}
    montrees = choisir_montrees(toutes, classer(connus)) if connus else []
    if not choix.bilan:                        # le tableau à l'écran est toujours complet
        lancer([tuple(sorted(p)) for p in combinations(montrees, 2)])
    bilan(toutes, montrees)
    if parties[0]:
        print(f"VITESSE : {parties[0] / parties[1]:.0f} parties simulées par seconde ({parties[0]} parties en {parties[1]:.0f} s, {choix.fils} cœurs, sans réflexion)")
