"""Un match complet de Tricky Tactics : les achats, l'énergie, les cartes, les cœurs.

Le combat lui-même est dans combat.py. Ici, il n'y a que ce qui se passe entre les combats.
Règles vérifiées sur deux vrais matchs filmés le 22/12/2026, sauf celles marquées « supposé ».

Chaque joueur voit le plateau de son côté : ses lignes sont 4 à 7 (4 = devant, 7 = au fond).
"""

import combat

COEURS = 3
ENERGIE = 7            # au départ, dont on retire le coût des deux premières cartes
GAIN = 7               # énergie gagnée à chaque manche
BONUS_DEFAITE = 1      # en plus, si on vient de perdre la manche
RELANCES = 3
GAIN_RELANCES = 2
CARTES = 3             # cartes proposées à la fois
MAX_TIERS = 2          # améliorations au maximum par unité
PLEINES = "HREJX"      # cases où on ne peut rien poser


def tourner(x, y):
    """La même case, vue par le joueur d'en face."""
    return 4 - x, 7 - y


class Joueur:
    """Tout ce qui appartient à un joueur. Les cases sont vues de son côté."""

    def __init__(self, deck, couts):
        # deck : {"unites": 6 noms, "gears": 2 noms, "tiers": {nom: améliorations achetées}}
        self.deck, self.couts = deck, couts
        self.coeurs = COEURS
        self.energie = ENERGIE - sum([couts[nom] for nom in deck["unites"][:2]])
        self.relances = RELANCES
        self.main = [None] * CARTES
        self.gears = list(deck["gears"])      # ceux qui ne sont pas encore posés
        self.unites = []

    def unite(self, nom):
        for u in self.unites:
            if u["nom"] == nom:
                return u
        return None

    def copie(self):
        """Pour essayer des achats sans toucher au vrai joueur."""
        j = Joueur(self.deck, self.couts)
        j.coeurs, j.energie, j.relances = self.coeurs, self.energie, self.relances
        j.main, j.gears = list(self.main), list(self.gears)
        j.unites = []
        for u in self.unites:
            v = dict(u)
            v["tiers"] = list(u["tiers"])
            j.unites.append(v)
        return j


class Match:
    """hasard(n) doit rendre un nombre entier de 0 à n - 1 (exemple : random.randrange)."""

    def __init__(self, stats, couts, carte, decks, hasard):
        self.stats, self.couts, self.carte, self.hasard = stats, couts, carte, hasard
        self.joueurs = [Joueur(deck, couts) for deck in decks]
        self.manche = 1
        self.resultats = []                   # camp gagnant de chaque manche (None = égalité)
        for camp, j in enumerate(self.joueurs):
            for nom in j.deck["unites"][:2]:  # déjà posées, encore déplaçables à la manche 1
                x, y = self.cases_libres(camp)[0]
                j.unites.append({"nom": nom, "x": x, "y": y, "tiers": [], "gear": None,
                                 "manche": 1, "offerte": True})
            self.remplir(j)
        self.vus = [self.equipe(0), self.equipe(1)]   # ce que l'adversaire a vu en dernier

    def copie(self):
        """Un match identique, pour imaginer la suite sans toucher au vrai."""
        m = Match(self.stats, self.couts, self.carte, [j.deck for j in self.joueurs], self.hasard)
        m.joueurs = [j.copie() for j in self.joueurs]
        m.manche, m.resultats, m.vus = self.manche, list(self.resultats), list(self.vus)
        return m

    # --- Ce qu'on a le droit de faire ---------------------------------------------------

    def terrain(self, camp, x, y):
        if camp:
            x, y = tourner(x, y)
        return self.carte[y][x]

    def cases_libres(self, camp, joueur=None):
        """Les cases où ce joueur peut poser une unité, en partant du fond."""
        j = joueur or self.joueurs[camp]
        prises = [(u["x"], u["y"]) for u in j.unites]
        return [(x, y) for y in (7, 6, 5, 4) for x in (2, 1, 3, 0, 4)
                if self.terrain(camp, x, y) not in PLEINES and (x, y) not in prises]

    def tiers_possibles(self, joueur, nom):
        """Les améliorations encore disponibles pour une unité posée."""
        u = joueur.unite(nom)
        if u is None or len(u["tiers"]) >= MAX_TIERS:
            return []
        return [n for n in joueur.deck["tiers"].get(nom, []) if n not in u["tiers"]]

    def remplir(self, joueur):
        """Les places vides reçoivent une carte au hasard parmi les 6 du deck.

        Filmé : la même carte peut sortir deux fois. Une unité qui a déjà ses 2 améliorations ne sort
        plus : 0 fois sur 45 cartes, dans 4 matchs du 23/12/2026.
        Supposé : les autres cartes ont la même chance.
        """
        finies = [u["nom"] for u in joueur.unites if len(u["tiers"]) >= MAX_TIERS]
        cartes = [nom for nom in joueur.deck["unites"] if nom not in finies] or joueur.deck["unites"]
        for i in range(CARTES):
            if joueur.main[i] is None:
                joueur.main[i] = cartes[self.hasard(len(cartes))]

    def acheter(self, camp, place, x, y, joueur=None):
        """Pose l'unité d'une carte."""
        j = joueur or self.joueurs[camp]
        nom = j.main[place]
        if nom is None or j.unite(nom) or self.couts[nom] > j.energie:
            raise ValueError("achat impossible")
        if (x, y) not in self.cases_libres(camp, j):
            raise ValueError("case impossible")
        j.energie -= self.couts[nom]
        j.main[place] = None
        j.unites.append({"nom": nom, "x": x, "y": y, "tiers": [], "gear": None,
                         "manche": self.manche, "offerte": False})

    def ameliorer(self, camp, place, tier, joueur=None):
        """Utilise une carte déjà posée pour améliorer l'unité, au même prix."""
        j = joueur or self.joueurs[camp]
        nom = j.main[place]
        if nom is None or self.couts[nom] > j.energie or tier not in self.tiers_possibles(j, nom):
            raise ValueError("amélioration impossible")
        j.energie -= self.couts[nom]
        j.main[place] = None
        u = j.unite(nom)
        u["tiers"] = sorted(u["tiers"] + [tier])

    def poser_gear(self, camp, gear, nom, joueur=None):
        """Un Gear ne coûte pas d'énergie. Un seul par unité."""
        j = joueur or self.joueurs[camp]
        u = j.unite(nom)
        if gear not in j.gears or u is None or u["gear"]:
            raise ValueError("Gear impossible")
        j.gears.remove(gear)
        u["gear"] = gear
        u["gear_manche"] = self.manche

    def reprendre_gear(self, camp, nom, joueur=None):
        """On peut reprendre un Gear posé, mais plus une fois que le combat a commencé."""
        j = joueur or self.joueurs[camp]
        u = j.unite(nom)
        if u is None or not u["gear"] or u["gear_manche"] != self.manche:
            raise ValueError("Gear déjà utilisé")
        j.gears.append(u["gear"])
        u["gear"] = None

    def deplacer(self, camp, nom, x, y, joueur=None):
        """Seulement pendant la manche où l'unité est arrivée."""
        j = joueur or self.joueurs[camp]
        u = j.unite(nom)
        if u is None or u["manche"] != self.manche or (x, y) not in self.cases_libres(camp, j):
            raise ValueError("déplacement impossible")
        u["x"], u["y"] = x, y

    def revendre(self, camp, nom, joueur=None):
        """Rend tout le coût d'une unité achetée dans la manche. La carte, elle, est perdue (filmé).

        Les deux unités de départ ne se revendent pas. Supposé : le Gear posé dessus revient.
        """
        j = joueur or self.joueurs[camp]
        u = j.unite(nom)
        if u is None or u["manche"] != self.manche or u["offerte"]:
            raise ValueError("revente impossible")
        j.energie += self.couts[nom] * (1 + len(u["tiers"]))
        if u["gear"]:
            j.gears.append(u["gear"])
        j.unites.remove(u)

    def relancer(self, camp):
        """Change les 3 cartes, sans dépenser d'énergie."""
        j = self.joueurs[camp]
        if j.relances < 1:
            raise ValueError("plus de relance")
        j.relances -= 1
        j.main = [None] * CARTES
        self.remplir(j)

    # --- Le combat ----------------------------------------------------------------------

    def equipe(self, camp, joueur=None):
        """Les unités d'un joueur, telles que combat.py les attend."""
        liste = []
        for u in (joueur or self.joueurs[camp]).unites:
            x, y = tourner(u["x"], u["y"]) if camp else (u["x"], u["y"])
            liste.append({"nom": u["nom"], "camp": camp, "x": x, "y": y,
                          "tiers": list(u["tiers"]), "gear": u["gear"]})
        return liste

    def combattre(self):
        """Joue le combat de la manche, puis prépare la suivante. Rend le camp gagnant."""
        # À égalité parfaite, on ne sait pas qui joue en premier : tiré au sort (supposé).
        self.premier = self.hasard(2)
        c = combat.Combat(self.stats, self.equipe(0) + self.equipe(1), self.carte, 1, self.premier, False)
        self.finir_manche(c.jouer())
        return self.resultats[-1]

    def finir_manche(self, gagnant):
        self.resultats.append(gagnant)
        self.vus = [self.equipe(0), self.equipe(1)]
        for camp, j in enumerate(self.joueurs):
            perdu = gagnant != camp           # supposé : à égalité, les deux perdent un cœur
            j.coeurs -= 1 if perdu else 0
            j.energie += GAIN + (BONUS_DEFAITE if perdu else 0)
            j.relances += GAIN_RELANCES
            self.remplir(j)                   # les cartes qui restent sont gardées (filmé)
        self.manche += 1

    def fini(self):
        return min([j.coeurs for j in self.joueurs]) <= 0

    def gagnant(self):
        """0 ou 1, ou None si les deux joueurs ont perdu leur dernier cœur ensemble."""
        en_vie = [camp for camp in (0, 1) if self.joueurs[camp].coeurs > 0]
        return en_vie[0] if len(en_vie) == 1 else None

    # --- Ce qu'un joueur sait de l'autre ------------------------------------------------

    def vue_adverse(self, camp):
        """Seulement ce que l'écran montre : les cœurs, et l'équipe adverse du dernier combat.

        Son énergie n'est pas affichée, mais elle se calcule : tout ce qu'il a reçu, moins le
        coût de ce qu'il a posé. Les relances et les Gears sont gratuits, et une revente rend tout.
        """
        autre = 1 - camp
        equipe = self.vus[autre]
        recu = ENERGIE + sum([GAIN + (BONUS_DEFAITE if g != autre else 0) for g in self.resultats])
        depense = sum([self.couts[u["nom"]] * (1 + len(u["tiers"])) for u in equipe])
        return {"coeurs": self.joueurs[autre].coeurs, "equipe": equipe, "energie": recu - depense}
