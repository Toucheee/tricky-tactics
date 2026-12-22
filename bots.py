"""Trois bots pour Tricky Tactics. Ils servent à tester les règles et, plus tard, à mesurer Lorelei.

Un bot est une fonction : bot(match, camp). Elle fait tous les achats d'une manche.
Elle ne regarde jamais les cartes ni le deck de l'adversaire : seulement match.vue_adverse(camp).
"""

import combat
from match import MAX_TIERS, PLEINES, tourner


def bot_hasard(match, camp):
    """Achète n'importe quoi, n'importe où, tant qu'il le peut."""
    j, hasard = match.joueurs[camp], match.hasard
    while True:
        while acheter_au_hasard(match, camp, j):
            pass
        if j.relances < 1 or j.energie < 2:
            break
        match.relancer(camp)
    for gear in list(j.gears):
        libres = [u["nom"] for u in j.unites if not u["gear"]]
        if libres:
            match.poser_gear(camp, gear, libres[hasard(len(libres))])


def acheter_au_hasard(match, camp, j):
    """Un achat au hasard parmi ceux qui sont possibles. Rend False s'il n'y en a plus."""
    choix = []
    for place, nom in enumerate(j.main):
        if nom is None or match.couts[nom] > j.energie:
            continue
        if j.unite(nom) is None:
            choix.append((place, None))
        for tier in match.tiers_possibles(j, nom):
            choix.append((place, tier))
    if not choix:
        return False
    place, tier = choix[match.hasard(len(choix))]
    if tier:
        match.ameliorer(camp, place, tier, j)
    else:
        cases = match.cases_libres(camp, j)
        x, y = cases[match.hasard(len(cases))]
        match.acheter(camp, place, x, y, j)
    return True


# --- Le bot qui suit un plan simple -------------------------------------------------------

def est_devant(match, nom):
    return match.stats[nom]["portee"] == 1


def bonne_case(match, camp, j, nom):
    """Les unités de contact au milieu devant, les tireurs dans les coins du fond."""
    def note(case):
        x, y = case
        if est_devant(match, nom):
            return y * 3 + abs(x - 2)
        return (7 - y) * 3 + 2 - abs(x - 2)
    return min(match.cases_libres(camp, j), key=note)


def bot_simple(match, camp):
    """Une unité solide devant, améliorée en premier, et des tireurs au fond.

    Le Haymaker attend la manche 3. Les Gears attendent la manche 2, pour ne pas dévoiler le plan.
    """
    j = match.joueurs[camp]
    if match.manche == 1:
        for u in j.unites:
            place = (u["x"], u["y"])
            u["x"], u["y"] = -1, -1              # sa propre case compte comme libre
            u["x"], u["y"] = place if not match.cases_libres(camp, j) else bonne_case(match, camp, j, u["nom"])
    while True:
        while True:
            devant = [u for u in j.unites if est_devant(match, u["nom"])]
            choix = []
            for place, nom in enumerate(j.main):
                if nom is None or match.couts[nom] > j.energie:
                    continue
                solide = est_devant(match, nom)
                if j.unite(nom) is None:
                    if nom == "Haymaker" and match.manche < 3:
                        continue
                    choix.append((3 if solide and len(devant) < 1 + match.manche // 2 else 1, -place, None))
                else:
                    for tier in match.tiers_possibles(j, nom):
                        choix.append((2 if solide else 1.5, -place, tier))
            if not choix:
                break
            _, place, tier = max(choix, key=lambda c: (c[0], c[1], -(c[2] or 0)))
            if tier:
                match.ameliorer(camp, -place, tier)
            else:
                x, y = bonne_case(match, camp, j, j.main[-place])
                match.acheter(camp, -place, x, y)
        if j.relances < 1 or j.energie < 2:
            break
        match.relancer(camp)
    if match.manche >= 2:
        for gear in list(j.gears):
            libres = [u for u in j.unites if not u["gear"]]
            if libres:                            # d'abord sur une unité de devant, la plus améliorée
                u = max(libres, key=lambda v: (est_devant(match, v["nom"]), len(v["tiers"])))
                match.poser_gear(camp, gear, u["nom"])


# --- Le bot qui calcule --------------------------------------------------------------------

def imaginer(match, camp, vue):
    """Une équipe adverse possible : celle qu'on a vue, plus des achats au hasard avec son énergie."""
    equipe = [dict(u, tiers=list(u["tiers"])) for u in vue["equipe"]]
    energie, hasard = vue["energie"], match.hasard
    noms = sorted(match.couts)
    for _ in range(12):
        if energie < 2:
            break
        u = equipe[hasard(len(equipe))] if equipe else None
        if u and hasard(3):                       # deux fois sur trois : une amélioration
            tiers = [n for n in (1, 2, 3) if n not in u["tiers"]]
            if len(u["tiers"]) < MAX_TIERS and match.couts[u["nom"]] <= energie:
                u["tiers"] = sorted(u["tiers"] + [tiers[hasard(len(tiers))]])
                energie -= match.couts[u["nom"]]
        elif len(equipe) < 6:
            nom = noms[hasard(len(noms))]
            x, y = hasard(5), 4 + hasard(4)
            if not camp:                          # l'adversaire est le camp 1 : ses lignes sont 0 à 3
                x, y = tourner(x, y)
            prise = match.carte[y][x] in PLEINES or [v for v in equipe if (v["x"], v["y"]) == (x, y)]
            if match.couts[nom] <= energie and not prise and not [v for v in equipe if v["nom"] == nom]:
                equipe.append({"nom": nom, "camp": 1 - camp, "x": x, "y": y, "tiers": [], "gear": None})
                energie -= match.couts[nom]
    return equipe


def noter(match, camp, j, adverses):
    """Moyenne des combats contre les équipes imaginées : + = bon pour ce camp."""
    total = 0
    for equipe in adverses:
        c = combat.Combat(match.stats, match.equipe(camp, j) + equipe, match.carte, 1, 0, False)
        gagnant = c.jouer()
        if gagnant is not None:
            restes = [u for u in c.unites if u.camp == gagnant]
            part = sum([max(0, u.pv) for u in restes]) / max(1, sum([u.pv_max for u in restes]))
            total += (1 if gagnant == camp else -1) * (1 + part)
    return total / len(adverses)


def essai(match, camp, j):
    """Une façon possible de jouer la manche avec les cartes en main, sur une copie du joueur."""
    j = j.copie()
    for u in j.unites:
        if u["manche"] == match.manche:
            cases = match.cases_libres(camp, j)
            u["x"], u["y"] = cases[match.hasard(len(cases))]
    while acheter_au_hasard(match, camp, j):
        if match.hasard(6) == 0:                  # parfois, il garde de l'énergie
            break
    for gear in list(j.gears):
        libres = [u["nom"] for u in j.unites if not u["gear"]]
        if libres and match.hasard(2):
            match.poser_gear(camp, gear, libres[match.hasard(len(libres))], j)
    return j


def bot_calcul(match, camp, essais=24, adversaires=2):
    """Essaie plusieurs façons de jouer dans le simulateur et garde la meilleure."""
    vue = match.vue_adverse(camp)
    adverses = [imaginer(match, camp, vue) for _ in range(adversaires)]
    while True:
        j = match.joueurs[camp]
        meilleur, note = j, noter(match, camp, j, adverses)
        for _ in range(essais):
            k = essai(match, camp, j)
            n = noter(match, camp, k, adverses)
            if n > note:
                meilleur, note = k, n
        match.joueurs[camp] = meilleur
        if meilleur.relances < 1 or meilleur.energie < 2:
            return
        match.relancer(camp)


def jouer_match(match, bots):
    """Joue un match entier. Rend le camp gagnant (None = égalité)."""
    while not match.fini():
        for camp in (0, 1):
            bots[camp](match, camp)
        match.combattre()
    return match.gagnant()
