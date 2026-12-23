"""Ce que Kregg voit et ce qu'il peut faire pendant un match.

Kregg prend une petite décision à la fois : acheter une unité sur une case, améliorer, relancer...
Chaque décision a un numéro. Pour ce premier essai, Kregg et son adversaire ont le même deck.
Il ne voit que ce qu'un joueur voit : jamais les cartes ni les achats en cours de l'adversaire.

Ce fichier tourne aussi dans le navigateur (MicroPython), pour jouer contre Kregg : pas de numpy ici.
"""

from match import tourner

CARTE = "Lineup"
DECK = {"unites": ["Farmer", "Archer", "Haymaker", "Dart Thrower", "Scarecrow", "Garden Gnome"],
        "gears": ["spicy_pepper", "honey_band_aid"]}
DECK["tiers"] = {nom: [1, 2, 3] for nom in DECK["unites"]}
NOMS, GEARS = DECK["unites"], DECK["gears"]
NOMS_GEARS = ["Spicy Pepper", "Honey Band Aid"]
CASES = [(x, y) for y in (4, 5, 6, 7) for x in range(5)]      # mes 20 cases

# Les numéros des décisions, famille par famille.
PRET, RELANCER = 0, 1
ACHETER = 2                       # 6 unités x 20 cases (ou déplacer une unité achetée dans la manche)
AMELIORER = ACHETER + 6 * 20      # 6 unités x 3 améliorations
GEAR = AMELIORER + 6 * 3          # 2 Gears x 6 unités
DEPLACER = GEAR + 2 * 6           # les 2 unités de départ x 20 cases, à la manche 1
JETER = DEPLACER + 2 * 20         # poser puis revendre une carte, pour vider sa place
ACTIONS = JETER + 6

# Dans le jeu, on déplace autant qu'on veut avant le combat les unités arrivées dans la manche.
# Pour que Kregg ne tourne pas en rond : 3 déplacements par manche au plus, et pas de retour sur une
# case que l'unité vient de quitter, tant que Kregg n'a rien fait d'autre (acheter, relancer...).
MAX_DEPLACEMENTS = 12
PREMIER_DEPLACEMENT = 10      # le premier compte pour 10 : il en a donc 3 par manche (voir jeu.rs)


def deplacements(match, camp):
    """Combien d'unités ce joueur a déjà déplacées dans la manche."""
    return getattr(match, "deplacements", {}).get((camp, match.manche), 0)


def quittees(match, camp):
    """Les cases quittées depuis la dernière autre décision : {nom: [cases]}."""
    if not hasattr(match, "quittees"):
        match.quittees = [{}, {}]
    return match.quittees[camp]


def deplacer(match, camp, nom, case):
    u, cases = match.joueurs[camp].unite(nom), quittees(match, camp)
    cases[nom] = cases.get(nom, []) + [(u["x"], u["y"])]
    match.deplacer(camp, nom, *case)
    fait = getattr(match, "deplacements", {})
    fait[(camp, match.manche)] = max(deplacements(match, camp) + 1, PREMIER_DEPLACEMENT)
    match.deplacements = fait


def neuve(match, u):
    """Achetée dans cette manche : elle peut encore changer de case."""
    return u is not None and u["manche"] == match.manche and not u["offerte"]


def permises(match, camp):
    """Pour chaque décision : True si elle est permise maintenant."""
    j = match.joueurs[camp]
    m = [False] * ACTIONS
    m[PRET] = True
    m[RELANCER] = j.relances > 0
    libres = match.cases_libres(camp)
    cases = [c in libres for c in CASES]
    peut_bouger = deplacements(match, camp) < MAX_DEPLACEMENTS
    for i, nom in enumerate(NOMS):
        u = j.unite(nom)
        if nom in j.main and match.couts[nom] <= j.energie:
            if u is None:
                m[ACHETER + i * 20:ACHETER + i * 20 + 20] = cases
                m[JETER + i] = True
            else:
                for tier in match.tiers_possibles(j, nom):
                    m[AMELIORER + i * 3 + tier - 1] = True
        if peut_bouger and u and (neuve(match, u) or (match.manche == 1 and u["offerte"])):
            debut = (DEPLACER if u["offerte"] else ACHETER) + i * 20
            deja = quittees(match, camp).get(nom, [])
            m[debut:debut + 20] = [c in libres and c not in deja for c in CASES]
        if u and not u["gear"]:
            for g, gear in enumerate(GEARS):
                m[GEAR + g * 6 + i] = gear in j.gears
    return m


def jouer(match, camp, action):
    """Fait la décision. Rend True si Kregg est prête pour le combat."""
    j = match.joueurs[camp]
    deplacement = DEPLACER <= action < JETER or (ACHETER <= action < AMELIORER and neuve(
        match, j.unite(NOMS[(action - ACHETER) // 20])))
    if not deplacement:
        quittees(match, camp).clear()
    if action == PRET:
        return True
    if action == RELANCER:
        match.relancer(camp)
    elif action < AMELIORER:
        i, c = divmod(action - ACHETER, 20)
        if neuve(match, j.unite(NOMS[i])):
            deplacer(match, camp, NOMS[i], CASES[c])
        else:
            match.acheter(camp, j.main.index(NOMS[i]), *CASES[c])
    elif action < GEAR:
        i, tier = divmod(action - AMELIORER, 3)
        match.ameliorer(camp, j.main.index(NOMS[i]), tier + 1)
    elif action < DEPLACER:
        g, i = divmod(action - GEAR, 6)
        match.poser_gear(camp, GEARS[g], NOMS[i])
    elif action < JETER:
        i, c = divmod(action - DEPLACER, 20)
        deplacer(match, camp, NOMS[i], CASES[c])
    else:
        nom = NOMS[action - JETER]
        match.acheter(camp, j.main.index(nom), *match.cases_libres(camp)[0])
        match.revendre(camp, nom)
    return False


def phrase(match, camp, action):
    """La décision en français. À demander avant de la jouer."""
    def case(c):
        return "abcde"[CASES[c][0]] + str(CASES[c][1] - 3)      # a1 = devant à gauche, e4 = au fond à droite
    if action == PRET:
        return "Prêt"
    if action == RELANCER:
        return "Relancer les cartes"
    if action < AMELIORER:
        i, c = divmod(action - ACHETER, 20)
        verbe = "Déplacer" if neuve(match, match.joueurs[camp].unite(NOMS[i])) else "Poser"
        return f"{verbe} {NOMS[i]} en {case(c)}"
    if action < GEAR:
        i, tier = divmod(action - AMELIORER, 3)
        return f"Améliorer {NOMS[i]} en T{tier + 1}"
    if action < DEPLACER:
        g, i = divmod(action - GEAR, 6)
        return f"Mettre {NOMS_GEARS[g]} sur {NOMS[i]}"
    if action < JETER:
        i, c = divmod(action - DEPLACER, 20)
        return f"Déplacer {NOMS[i]} en {case(c)}"
    return f"Poser puis revendre {NOMS[action - JETER]}, pour vider sa place"


def _tournee(u):
    u = dict(u)
    u["x"], u["y"] = tourner(u["x"], u["y"])
    return u


def _equipe(o, d, unites, mienne):
    """Écrit une équipe dans la vue : 6 x (20 cases + 3 améliorations + 2 Gears) nombres."""
    for u in unites:
        k = d + NOMS.index(u["nom"]) * 25
        ligne = u["y"] - 4 if mienne else 3 - u["y"]          # 0 = devant, des deux côtés
        o[k + ligne * 5 + u["x"]] = 1
        for tier in u["tiers"]:
            o[k + 19 + tier] = 1
        if u["gear"]:
            o[k + 23 + GEARS.index(u["gear"])] = 1


VUE = 14 + 6 + 2 + 2 + 5 * 2 + 150 + 150


def voir(match, camp):
    """Ce que Kregg voit : une liste de nombres, presque tous entre 0 et 1."""
    j, adverse = match.joueurs[camp], match.vue_adverse(camp)
    o = [0.0] * VUE
    o[min(match.manche, 5) - 1] = 1
    o[5 + max(0, j.coeurs - 1)] = 1
    o[8 + max(0, adverse["coeurs"] - 1)] = 1
    o[11], o[12], o[13] = j.energie / 10, j.relances / 6, adverse["energie"] / 10
    for nom in j.main:
        if nom:
            o[14 + NOMS.index(nom)] += 0.5
    for g, gear in enumerate(GEARS):
        o[20 + g] = gear in j.gears
    for i in (0, 1):
        o[22 + i] = deplacements(match, camp) / MAX_DEPLACEMENTS
    for n, gagnant in enumerate(match.resultats[:5]):
        o[24 + n * 2 + (gagnant != camp)] = 1
    _equipe(o, 34, j.unites, True)
    vus = adverse["equipe"]
    if camp:                                                   # le plateau est tourné pour le camp 1
        vus = [_tournee(u) for u in vus]
    _equipe(o, 184, vus, False)
    return o
